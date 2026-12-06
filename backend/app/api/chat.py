"""Chat with your course materials, streamed as Server-Sent Events: token, then sources, then done (or error)."""
import logging
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import APIRouter
from fastapi.sse import EventSourceResponse, ServerSentEvent
from pydantic import StringConstraints

from app.api.dependencies import DocumentSearchDep, LLMDep
from app.api.schemas import ApiModel, RequestModel, ResourceId
from app.core.auth import CurrentUserDep
from app.rag.answering import AbstainReason, Answer, stream_answer

logger = logging.getLogger(__name__)
router = APIRouter(tags=["chat"])

MAX_MESSAGE_CHARS = 2000      # a long question costs tokens on every call; this is plenty for a study question


class ChatRequest(RequestModel):
    message: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_MESSAGE_CHARS)]
    course_id: ResourceId | None = None
    conversation_id: ResourceId | None = None


class Token(ApiModel):
    content: str


class Source(ApiModel):
    number: int
    document_id: str
    document_name: str
    page_start: int
    page_end: int


class Sources(ApiModel):
    sources: list[Source]


class Done(ApiModel):
    conversation_id: str | None
    abstained: bool
    general_knowledge: bool
    abstain_reason: AbstainReason | None
    invalid_citations: list[int]


class StreamError(ApiModel):
    message: str


def final_events(answer: Answer, conversation_id: str | None) -> list[ServerSentEvent]:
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


@router.post("/chat/stream", response_class=EventSourceResponse)
async def chat_stream(
    request: ChatRequest, user: CurrentUserDep, search: DocumentSearchDep, llm: LLMDep
) -> AsyncIterator[ServerSentEvent]:
    """Answer from the caller's own documents, sending the model's text as it's written."""
    retrieve = search.retriever(owner_id=user.id, course_id=request.course_id)
    try:
        async for part in stream_answer(request.message, retrieve, llm):
            if isinstance(part, Answer):
                for event in final_events(part, request.conversation_id):
                    yield event
                if part.llm:
                    logger.info("chat user=%s prompt=%s completion=%s first_token=%.2fs total=%.2fs",
                                user.id, part.llm.prompt_tokens, part.llm.completion_tokens,
                                part.llm.first_token_seconds or 0, part.llm.latency_seconds)
            else:
                yield ServerSentEvent(event="token", data=Token(content=part))
    except Exception:
        logger.exception("chat stream failed for user=%s", user.id)
        yield ServerSentEvent(event="error", data=StreamError(message="Generation failed"))