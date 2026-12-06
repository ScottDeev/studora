"""Answer a question from retrieved sources: retrieve, check relevance, prompt, generate, check citations."""
import asyncio
from collections.abc import AsyncIterator
from typing import Literal

from pydantic import BaseModel

from app.llm.client import LLMClient, LLMResponse, Message
from app.rag.citations import cited_numbers
from app.rag.history import recent_history, search_query_for
from app.core.config import get_settings
from app.llm.client import LLMClient, LLMResponse
from app.rag.citations import cited_numbers
from app.rag.prompts import GENERAL_KNOWLEDGE, NOT_FOUND, build_messages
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
    """The model's reply exactly as written, annotated with its checked citations, abstention and general knowledge."""
    ...
    abstain_reason: AbstainReason | None = None
    general_knowledge: bool = False          # the reply has a labelled general-knowledge part
    search_query: str | None = None          # what retrieval searched for: the message, or its standalone rewrite
    invalid_citations: list[int] = []
    top_score: float | None
    sources: list[SearchResult]
    llm: LLMResponse | None = None


def is_abstention(text: str) -> bool:
    """True if the reply contains the abstention sentence, ignoring case and curly apostrophes."""
    return NOT_FOUND.lower() in text.replace(CURLY_APOSTROPHE, "'").lower()

def split_general_knowledge(text: str) -> tuple[str, str]:
    """Split a reply at the general-knowledge label: (the part from the sources, the labelled part or "")."""
    start = text.lower().find(GENERAL_KNOWLEDGE.lower())
    return (text, "") if start == -1 else (text[:start].rstrip(), text[start:])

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



def relevant_sources(retrieved: list[SearchResult], min_score: float) -> list[SearchResult]:
    """The retrieved sources if the best one clears the floor, otherwise none: weak matches are never shown to the model."""
    top_score = best_score(retrieved)
    return retrieved if top_score is not None and top_score >= min_score else []


def build_answer(response: LLMResponse, sources: list[SearchResult], top_score: float | None, search_query: str) -> Answer:
    """The model's reply as written, annotated: citations checked against the sources it was shown, abstention, labels."""
    citations, invalid = check_citations(response.text, sources)
    abstained = is_abstention(response.text)
    reason = ("not_in_sources" if sources else "low_relevance") if abstained else None
    return Answer(
        text=response.text,
        citations=citations,
        invalid_citations=invalid,
        abstained=abstained,
        abstain_reason=reason,
        general_knowledge=bool(split_general_knowledge(response.text)[1]),
        top_score=top_score,
        search_query=search_query,
        sources=sources,
        llm=response,
    )

def answer_question(
    question: str,
    retrieve: Retriever,
    llm: LLMClient,
    k: int | None = None,
    min_score: float | None = None,
    history: list[Message] | None = None,
    rewriter: LLMClient | None = None,
) -> Answer:
    """Search (with a standalone rewrite of a follow-up), keep relevant sources, and let the model reply in context."""
    history = history or []
    k, min_score = retrieval_limits(k, min_score)
    search_query = search_query_for(question, history, rewriter or llm)
    retrieved = retrieve(search_query, k)
    sources = relevant_sources(retrieved, min_score)
    response = llm.complete(build_messages(question, sources, recent_history(history)))
    return build_answer(response, sources, best_score(retrieved), search_query)


async def stream_answer(
    question: str,
    retrieve: Retriever,
    llm: LLMClient,
    k: int | None = None,
    min_score: float | None = None,
    history: list[Message] | None = None,
    rewriter: LLMClient | None = None,
) -> AsyncIterator[str | Answer]:
    """Like answer_question, but yields the model's text exactly as it arrives, then the annotated Answer."""
    history = history or []
    k, min_score = retrieval_limits(k, min_score)
    search_query = await asyncio.to_thread(search_query_for, question, history, rewriter or llm)
    retrieved = await asyncio.to_thread(retrieve, search_query, k)     # blocking work stays off the event loop
    sources = relevant_sources(retrieved, min_score)
    async for part in llm.stream(build_messages(question, sources, recent_history(history))):
        if isinstance(part, LLMResponse):
            yield build_answer(part, sources, best_score(retrieved), search_query)
        else:
            yield part