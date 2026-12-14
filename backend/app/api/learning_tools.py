"""Learning tools made from the caller's own course materials: quizzes, flashcards and outlines, of a whole course or a topic."""
import logging
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from typing import Annotated

import litellm
from fastapi import APIRouter, HTTPException, Query, status
from pydantic import Field, StringConstraints

from app.api.rate_limits import ModelRateLimited
from app.api.allowances import AllowanceDep
from app.api.dependencies import (
    CourseRepositoryDep,
    DocumentRepositoryDep,
    DocumentSearchDep,
    LearningLLMDep,
    OutlineRepositoryDep,
    VectorStoreDep,
)
from app.api.schemas import ID_PATTERN, ApiModel, RequestModel, ResourceId, Source
from app.core.auth import CurrentUserDep
from app.learning.flashcards import generate_deck
from app.learning.generation import GenerationError
from app.learning.outline import generate_outline
from app.learning.quiz import generate_quiz
from app.learning.sampling import spread_sample
from app.llm.client import LLMResponse
from app.rag.answering import Citation, relevant_sources, retrieval_limits
from app.rag.search import DocumentSearch
from app.rag.vector_store import Passage, VectorStore
from app.repositories.courses import CourseRepository
from app.repositories.outlines import SavedOutline, new_outline

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/learning-tools", tags=["learning tools"])

MAX_QUESTIONS = 10
MAX_CARDS = 20            # cards are short, so a deck can be bigger than a quiz for the same tokens
PASSAGES_PER_SET = 10     # spread across the course: about 4,500 tokens, which leaves room in a free-tier rate limit
TOPIC_PASSAGES = 8        # the best matches for a topic
MAX_TOPIC_CHARS = 200

Topic = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_TOPIC_CHARS)]


class StudyRequest(RequestModel):
    """What every learning tool is asked: which course, and optionally which topic in it."""

    course_id: ResourceId
    topic: Topic | None = None


class QuizRequest(StudyRequest):
    count: Annotated[int, Field(ge=1, le=MAX_QUESTIONS)] = 5


class FlashcardsRequest(StudyRequest):
    count: Annotated[int, Field(ge=1, le=MAX_CARDS)] = 10


class QuizQuestionOut(ApiModel):
    question: str
    options: list[str]
    correct_option: int
    explanation: str
    sources: list[Source]


class QuizOut(ApiModel):
    topic: str | None
    questions: list[QuizQuestionOut]


class FlashcardOut(ApiModel):
    front: str
    back: str
    sources: list[Source]


class DeckOut(ApiModel):
    topic: str | None
    cards: list[FlashcardOut]

class ConceptOut(ApiModel):
    term: str
    meaning: str


class SubtopicOut(ApiModel):
    title: str
    concepts: list[ConceptOut]
    sources: list[Source]


class TopicOut(ApiModel):
    title: str
    subtopics: list[SubtopicOut]


class OutlineOut(ApiModel):
    """A saved outline. documentIds are the course's ready documents when it was made: if they've changed since,
    the outline is out of date."""

    id: str
    topic: str | None
    topics: list[TopicOut]
    document_ids: list[str]
    created_at: datetime

def choose_passages(
    request: StudyRequest, owner_id: str, courses: CourseRepository, store: VectorStore, search: DocumentSearch
) -> list[Passage]:
    """The passages to write from: the best matches for the topic, or a spread across the whole course.

    Checks the course is the caller's before reading anything, and explains when there's nothing to use.
    """
    if courses.get(owner_id, request.course_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Course not found")
    if request.topic:
        k, min_score = retrieval_limits(TOPIC_PASSAGES, None)
        retrieve = search.retriever(owner_id=owner_id, course_id=request.course_id)
        passages = relevant_sources(retrieve(request.topic, k), min_score)
        if not passages:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT,
                                detail="Nothing in this course's documents matches that topic. Try different words.")
        return passages
    passages = spread_sample(store.passages(owner_id, request.course_id), PASSAGES_PER_SET)
    if not passages:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT,
                            detail="This course has no ready documents yet. Add a PDF first.")
    return passages


@contextmanager
def model_errors() -> Iterator[None]:
    """Turn generation failures into answers the frontend can show: 502 if nothing passed the checks, 429 if busy."""
    try:
        yield
    except GenerationError as error:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, detail=str(error)) from error
    except litellm.RateLimitError as error:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS,
                            detail="The model is busy right now. Try again in a minute.") from error


def log_usage(tool: str, owner_id: str, request: StudyRequest, asked: int | None, kept: int,
              calls: list[LLMResponse]) -> None:
    """One line per generation, for usage and cost. An outline has no count asked for: asked=None."""
    logger.info("%s user=%s course=%s asked=%s kept=%d calls=%d prompt=%s completion=%s",
                tool, owner_id, request.course_id, asked, kept, len(calls),
                sum(r.prompt_tokens or 0 for r in calls), sum(r.completion_tokens or 0 for r in calls))


def sources_out(citations: list[Citation]) -> list[Source]:
    return [Source.model_validate(citation.model_dump()) for citation in citations]


# Plain defs, not async: generation blocks (the model call, and its rate-limit back-off), so FastAPI runs
# these in a worker thread and other requests carry on.

@router.post("/quiz", response_model=QuizOut, dependencies=[ModelRateLimited])
def create_quiz(
    request: QuizRequest,
    user: CurrentUserDep,
    courses: CourseRepositoryDep,
    store: VectorStoreDep,
    search: DocumentSearchDep,
    llm: LearningLLMDep,
    allowance: AllowanceDep,
) -> QuizOut:
    """Multiple-choice questions from one of the caller's courses: across all of it, or on a topic."""
    passages = choose_passages(request, user.id, courses, store, search)
    with allowance.spend("study"), model_errors():
        quiz = generate_quiz(passages, llm, request.count, request.topic)
    log_usage("quiz", user.id, request, request.count, len(quiz.questions), quiz.llm)
    return QuizOut(
        topic=request.topic,
        questions=[
            QuizQuestionOut(
                question=q.question,
                options=q.options,
                correct_option=q.correct_option,
                explanation=q.explanation,
                sources=sources_out(q.sources),
            )
            for q in quiz.questions
        ],
    )


@router.post("/flashcards", response_model=DeckOut, dependencies=[ModelRateLimited])
def create_flashcards(
    request: FlashcardsRequest,
    user: CurrentUserDep,
    courses: CourseRepositoryDep,
    store: VectorStoreDep,
    search: DocumentSearchDep,
    llm: LearningLLMDep,
    allowance: AllowanceDep,
) -> DeckOut:
    """Flashcards from one of the caller's courses: across all of it, or on a topic."""
    passages = choose_passages(request, user.id, courses, store, search)
    with allowance.spend("study"), model_errors():
        deck = generate_deck(passages, llm, request.count, request.topic)
    log_usage("flashcards", user.id, request, request.count, len(deck.cards), deck.llm)
    return DeckOut(
        topic=request.topic,
        cards=[FlashcardOut(front=c.front, back=c.back, sources=sources_out(c.sources)) for c in deck.cards],
    )

def outline_out(outline: SavedOutline) -> OutlineOut:
    return OutlineOut(
        id=outline.id,
        topic=outline.topic,
        document_ids=outline.document_ids,
        created_at=outline.created_at,
        topics=[
            TopicOut(
                title=t.title,
                subtopics=[
                    SubtopicOut(
                        title=s.title,
                        concepts=[ConceptOut(term=c.term, meaning=c.meaning) for c in s.concepts],
                        sources=sources_out(s.sources),
                    )
                    for s in t.subtopics
                ],
            )
            for t in outline.topics
        ],
    )


@router.post("/outline", response_model=OutlineOut, dependencies=[ModelRateLimited])
def create_outline(
    request: StudyRequest,
    user: CurrentUserDep,
    courses: CourseRepositoryDep,
    documents: DocumentRepositoryDep,
    outlines: OutlineRepositoryDep,
    store: VectorStoreDep,
    search: DocumentSearchDep,
    llm: LearningLLMDep,
    allowance: AllowanceDep,
) -> OutlineOut:
    """Outline one of the caller's courses, or a topic in it, and save it in place of the last one for that topic."""
    passages = choose_passages(request, user.id, courses, store, search)
    with allowance.spend("study"), model_errors():
        outline = generate_outline(passages, llm, request.topic)
    log_usage("outline", user.id, request, None, len(outline.topics), outline.llm)
    ready = [d.id for d in documents.for_owner(user.id, request.course_id) if d.processing_status == "completed"]
    saved = outlines.save(new_outline(user.id, request.course_id, request.topic, outline.topics, ready))
    return outline_out(saved)


@router.get("/outlines", response_model=list[OutlineOut])
def list_outlines(
    user: CurrentUserDep,
    courses: CourseRepositoryDep,
    outlines: OutlineRepositoryDep,
    course_id: Annotated[str, Query(alias="courseId", pattern=ID_PATTERN)],
) -> list[OutlineOut]:
    """The outlines saved for one of the caller's courses, newest first."""
    if courses.get(user.id, course_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Course not found")
    return [outline_out(outline) for outline in outlines.for_course(user.id, course_id)]


@router.delete("/outlines/{outline_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_outline(outline_id: ResourceId, user: CurrentUserDep, outlines: OutlineRepositoryDep) -> None:
    """Delete one of the caller's saved outlines."""
    if not outlines.delete(user.id, outline_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Outline not found")
