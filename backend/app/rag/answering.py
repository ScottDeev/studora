"""Answer a question from retrieved sources: retrieve, check relevance, prompt, generate, check citations."""
import asyncio
from collections.abc import AsyncIterator
from typing import Literal

from pydantic import BaseModel

from app.core.config import get_settings
from app.llm.client import LLMClient, LLMResponse
from app.rag.citations import cited_numbers
from app.rag.prompts import NOT_FOUND, build_messages
from app.rag.vector_store import Retriever, SearchResult

CURLY_APOSTROPHE = "\u2019"

AbstainReason = Literal["low_relevance", "not_in_sources"]


class Citation(BaseModel):
    """A source the answer cites, resolved from its [number] to a real document and pages."""

    number: int
    document_id: str
    document_name: str
    page_start: int
    page_end: int
    chunk_index: int


class Answer(BaseModel):
    """The model's reply exactly as written, annotated with its checked citations and whether it abstained."""

    text: str
    citations: list[Citation] = []
    abstained: bool = False
    abstain_reason: AbstainReason | None = None
    invalid_citations: list[int] = []
    top_score: float | None
    sources: list[SearchResult]
    llm: LLMResponse | None = None


def is_abstention(text: str) -> bool:
    """True if the reply contains the abstention sentence, ignoring case and curly apostrophes."""
    return NOT_FOUND.lower() in text.replace(CURLY_APOSTROPHE, "'").lower()


def check_citations(text: str, sources: list[SearchResult]) -> tuple[list[Citation], list[int]]:
    """Resolve each cited number to its source, and list the numbers that point to no source. The text is not changed."""
    numbers = cited_numbers(text)
    citations = [
        Citation(number=number, **sources[number - 1].model_dump(exclude={"text", "score"}))
        for number in numbers
        if 1 <= number <= len(sources)
    ]
    invalid = [number for number in numbers if not 1 <= number <= len(sources)]
    return citations, invalid


def retrieval_limits(k: int | None, min_score: float | None) -> tuple[int, float]:
    """How many chunks to retrieve and the relevance floor: the arguments if given, otherwise the settings."""
    settings = get_settings()
    return k or settings.retrieval_top_k, settings.min_relevance_score if min_score is None else min_score


def best_score(sources: list[SearchResult]) -> float | None:
    """The top result's score, or None when nothing was retrieved."""
    return sources[0].score if sources else None


def low_relevance_answer(sources: list[SearchResult], min_score: float) -> Answer | None:
    """Studora's own abstention when nothing retrieved is relevant enough; None when it's worth asking the model."""
    top_score = best_score(sources)
    if top_score is None or top_score < min_score:
        return Answer(
            text=NOT_FOUND, abstained=True, abstain_reason="low_relevance", top_score=top_score, sources=sources
        )
    return None


def grounded_answer(response: LLMResponse, sources: list[SearchResult]) -> Answer:
    """The model's reply as written, annotated: did it abstain, which citations resolve, which point nowhere."""
    citations, invalid = check_citations(response.text, sources)
    abstained = is_abstention(response.text)
    return Answer(
        text=response.text,
        citations=citations,
        invalid_citations=invalid,
        abstained=abstained,
        abstain_reason="not_in_sources" if abstained else None,
        top_score=best_score(sources),
        sources=sources,
        llm=response,
    )


def answer_question(
    question: str,
    retrieve: Retriever,
    llm: LLMClient,
    k: int | None = None,
    min_score: float | None = None,
) -> Answer:
    """Retrieve, abstain early if nothing is relevant, otherwise generate an answer and check its citations."""
    k, min_score = retrieval_limits(k, min_score)
    sources = retrieve(question, k)
    if (abstention := low_relevance_answer(sources, min_score)) is not None:
        return abstention
    return grounded_answer(llm.complete(build_messages(question, sources)), sources)


async def stream_answer(
    question: str,
    retrieve: Retriever,
    llm: LLMClient,
    k: int | None = None,
    min_score: float | None = None,
) -> AsyncIterator[str | Answer]:
    """Like answer_question, but yields the model's text exactly as it arrives, then the annotated Answer."""
    k, min_score = retrieval_limits(k, min_score)
    sources = await asyncio.to_thread(retrieve, question, k)     # embedding and search block: keep them off the event loop
    if (abstention := low_relevance_answer(sources, min_score)) is not None:
        yield abstention.text
        yield abstention
        return
    async for part in llm.stream(build_messages(question, sources)):
        yield grounded_answer(part, sources) if isinstance(part, LLMResponse) else part