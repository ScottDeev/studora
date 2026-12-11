"""Learning tools made from the caller's own course materials. Quizzes first; flashcards and outlines follow."""
import logging
from typing import Annotated

import litellm
from fastapi import APIRouter, HTTPException, status
from pydantic import Field, StringConstraints

from app.api.dependencies import CourseRepositoryDep, DocumentSearchDep, LearningLLMDep, VectorStoreDep
from app.api.schemas import ApiModel, RequestModel, ResourceId, Source
from app.core.auth import CurrentUserDep
from app.learning.generation import GenerationError
from app.learning.quiz import generate_quiz
from app.learning.sampling import spread_sample
from app.rag.answering import relevant_sources, retrieval_limits

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/learning-tools", tags=["learning tools"])

MAX_QUESTIONS = 10
PASSAGES_PER_QUIZ = 10    # spread across the course: about 4,500 tokens, which leaves room in a free-tier rate limit
TOPIC_PASSAGES = 8        # the best matches for a topic
MAX_TOPIC_CHARS = 200


class QuizRequest(RequestModel):
    course_id: ResourceId
    topic: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_TOPIC_CHARS)] | None = None
    count: Annotated[int, Field(ge=1, le=MAX_QUESTIONS)] = 5


class QuizQuestionOut(ApiModel):
    question: str
    options: list[str]
    correct_option: int
    explanation: str
    sources: list[Source]


class QuizOut(ApiModel):
    topic: str | None
    questions: list[QuizQuestionOut]


@router.post("/quiz", response_model=QuizOut)
def create_quiz(
    request: QuizRequest,
    user: CurrentUserDep,
    courses: CourseRepositoryDep,
    store: VectorStoreDep,
    search: DocumentSearchDep,
    llm: LearningLLMDep,
) -> QuizOut:
    """Multiple-choice questions from one of the caller's courses: across all of it, or on a topic.

    A plain def, not async: generation blocks (the model call, and its rate-limit back-off), so FastAPI
    runs it in a worker thread and other requests carry on.
    """
    if courses.get(user.id, request.course_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Course not found")

    if request.topic:
        k, min_score = retrieval_limits(TOPIC_PASSAGES, None)
        retrieve = search.retriever(owner_id=user.id, course_id=request.course_id)
        passages = relevant_sources(retrieve(request.topic, k), min_score)
        if not passages:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT,
                                detail="Nothing in this course's documents matches that topic. Try different words.")
    else:
        passages = spread_sample(store.passages(user.id, request.course_id), PASSAGES_PER_QUIZ)
        if not passages:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT,
                                detail="This course has no ready documents yet. Add a PDF first.")

    try:
        quiz = generate_quiz(passages, llm, request.count, request.topic)
    except GenerationError as error:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, detail=str(error)) from error
    except litellm.RateLimitError as error:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS,
                            detail="The model is busy right now. Try again in a minute.") from error

    logger.info("quiz user=%s course=%s asked=%d kept=%d calls=%d prompt=%s completion=%s",
                user.id, request.course_id, request.count, len(quiz.questions), len(quiz.llm),
                sum(r.prompt_tokens or 0 for r in quiz.llm), sum(r.completion_tokens or 0 for r in quiz.llm))
    return QuizOut(
        topic=request.topic,
        questions=[
            QuizQuestionOut(
                question=q.question,
                options=q.options,
                correct_option=q.correct_option,
                explanation=q.explanation,
                sources=[Source.model_validate(citation.model_dump()) for citation in q.sources],
            )
            for q in quiz.questions
        ],
    )