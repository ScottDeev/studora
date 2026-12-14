"""Chat with your course materials, streamed as Server-Sent Events: token, then sources, then done (or error)."""
import asyncio
import logging
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.sse import EventSourceResponse, ServerSentEvent
from pydantic import StringConstraints

from app.api.rate_limits import ModelRateLimited
from app.api.allowances import Allowance, AllowanceDep
from app.api.dependencies import ConversationRepositoryDep, CourseRepositoryDep, DocumentSearchDep, LLMDep
from app.api.schemas import ApiModel, RequestModel, ResourceId, Source
from app.core.auth import CurrentUser, CurrentUserDep
from app.rag.answering import AbstainReason, Answer, stream_answer
from app.repositories.conversations import AnswerDetails, Conversation, ConversationRepository
from app.llm.client import Message

logger = logging.getLogger(__name__)
router = APIRouter(tags=["chat"])

MAX_MESSAGE_CHARS = 2000      # a long question costs tokens on every call; this is plenty for a study question
TITLE_CHARS = 60


class ChatRequest(RequestModel):
    message: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_MESSAGE_CHARS)]
    course_id: ResourceId | None = None
    conversation_id: ResourceId | None = None


class Token(ApiModel):
    content: str


class Sources(ApiModel):
    sources: list[Source]


class Done(ApiModel):
    conversation_id: str
    abstained: bool
    abstain_reason: AbstainReason | None
    general_knowledge: bool
    invalid_citations: list[int]


class StreamError(ApiModel):
    message: str


def check_chat_access(
    request: ChatRequest, user: CurrentUserDep, courses: CourseRepositoryDep, conversations: ConversationRepositoryDep
) -> Conversation | None:
    """Before streaming starts, check the course and conversation are the caller's. None means a new conversation.

    This runs as a dependency because once an SSE stream has begun, it's too late to answer with a 404.
    """
    if request.course_id is not None and courses.get(user.id, request.course_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Course not found")
    if request.conversation_id is None:
        return None
    conversation = conversations.get(user.id, request.conversation_id)
    if conversation is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Conversation not found")
    if request.course_id is not None and request.course_id != conversation.course_id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="This conversation belongs to a different course")
    return conversation


def title_from(message: str) -> str:
    """A conversation's title: its first message, cut to fit a sidebar."""
    first_line = message.splitlines()[0]
    return first_line if len(first_line) <= TITLE_CHARS else first_line[:TITLE_CHARS - 1].rstrip() + "…"


def save_exchange(
    conversations: ConversationRepository,
    user: CurrentUser,
    conversation: Conversation | None,
    course_id: str | None,
    question: str,
    answer: Answer,
) -> str:
    """Store the question and the completed answer, creating the conversation if it's new; returns its id."""
    if conversation is None:
        conversation = conversations.create(user.id, course_id, title_from(question))
    details = AnswerDetails(
        model_used=answer.llm.model if answer.llm else "none",
        model_tier=user.tier,
        source_references=answer.citations,
        abstained=answer.abstained,
        general_knowledge=answer.general_knowledge,
        invalid_citations=answer.invalid_citations,
        search_query=answer.search_query,
    )
    conversations.add_message(user.id, conversation.id, "user", question)
    conversations.add_message(user.id, conversation.id, "assistant", answer.text, details)
    return conversation.id

def take_question(
    conversation: Annotated[Conversation | None, Depends(check_chat_access)], allowance: AllowanceDep
) -> Allowance:
    """Count the question against today's allowance, once access is confirmed (a 404 costs nothing).

    A dependency for the same reason as check_chat_access: a 429 must be sent before the stream starts.
    """
    allowance.take("chat")
    return allowance


def load_history(
    conversations: ConversationRepository, user: CurrentUser, conversation: Conversation | None
) -> list[Message]:
    """The conversation's earlier messages as chat messages (role and text), or none for a new conversation."""
    if conversation is None:
        return []
    return [{"role": message.role, "content": message.content}
            for message in conversations.messages(user.id, conversation.id)]

def final_events(answer: Answer, conversation_id: str) -> list[ServerSentEvent]:
    """The events that close a successful stream: the cited sources, then done with the answer's checks."""
    sources = [Source.model_validate(citation.model_dump()) for citation in answer.citations]
    done = Done(
        conversation_id=conversation_id,
        abstained=answer.abstained,
        abstain_reason=answer.abstain_reason,
        general_knowledge=answer.general_knowledge,
        invalid_citations=answer.invalid_citations,
    )
    return [ServerSentEvent(event="sources", data=Sources(sources=sources)), ServerSentEvent(event="done", data=done)]


@router.post("/chat/stream", response_class=EventSourceResponse, dependencies=[ModelRateLimited])
async def chat_stream(
    request: ChatRequest,
    user: CurrentUserDep,
    conversation: Annotated[Conversation | None, Depends(check_chat_access)],
    conversations: ConversationRepositoryDep,
    search: DocumentSearchDep,
    llm: LLMDep,
    allowance: Annotated[Allowance, Depends(take_question)],
) -> AsyncIterator[ServerSentEvent]:
    """Answer from the caller's own documents, sending the model's text as it's written, and save the exchange."""
    course_id = conversation.course_id if conversation else request.course_id
    retrieve = search.retriever(owner_id=user.id, course_id=course_id)
    try:
        history = await asyncio.to_thread(load_history, conversations, user, conversation)
        async for part in stream_answer(request.message, retrieve, llm, history=history):
            if isinstance(part, Answer):
                conversation_id = await asyncio.to_thread(
                    save_exchange, conversations, user, conversation, course_id, request.message, part
                )
                for event in final_events(part, conversation_id):
                    yield event
                if part.llm:
                    logger.info("chat user=%s prompt=%s completion=%s first_token=%.2fs total=%.2fs",
                                user.id, part.llm.prompt_tokens, part.llm.completion_tokens,
                                part.llm.first_token_seconds or 0, part.llm.latency_seconds)
            else:
                yield ServerSentEvent(event="token", data=Token(content=part))
    except Exception:
        logger.exception("chat stream failed for user=%s", user.id)
        allowance.give_back("chat")         # our failure: the question doesn't count
        yield ServerSentEvent(event="error", data=StreamError(message="Generation failed"))