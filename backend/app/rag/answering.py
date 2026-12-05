"""Answer a question from retrieved sources: retrieve, check relevance, prompt, generate, resolve citations."""
import re
from typing import Literal

from pydantic import BaseModel

from app.core.config import get_settings
from app.llm.client import LLMClient, LLMResponse
from app.rag.prompts import NOT_FOUND, build_messages
from app.rag.vector_store import Retriever, SearchResult

CITATION_GROUP = re.compile(r"\[(\d+(?:\s*,\s*\d+)*)\]")   # [2], [1, 3]
CURLY_APOSTROPHE = "\u2019"
WIDE_BRACKETS = str.maketrans({"\u3010": "[", "\u3011": "]", "\uff3b": "[", "\uff3d": "]"})   # 【】 and ［］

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
    """A grounded answer with verified citations, or an abstention with its reason."""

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


def resolve_citations(text: str, sources: list[SearchResult]) -> tuple[str, list[Citation], list[int]]:
    """Normalise bracket styles, keep citations that point to a real source, remove the rest, resolve the kept ones."""
    text = text.translate(WIDE_BRACKETS)
    cited: list[int] = []
    invalid: list[int] = []

    def keep_valid(match: re.Match) -> str:
        kept = []
        for number in (int(part) for part in match.group(1).split(",")):
            if 1 <= number <= len(sources):
                kept.append(number)
                if number not in cited:
                    cited.append(number)
            else:
                invalid.append(number)
        return "".join(f"[{number}]" for number in kept)

    cleaned = CITATION_GROUP.sub(keep_valid, text)
    citations = [
        Citation(number=number, **sources[number - 1].model_dump(exclude={"text", "score"}))
        for number in cited
    ]
    return cleaned, citations, invalid


def answer_question(
    question: str,
    retrieve: Retriever,
    llm: LLMClient,
    k: int | None = None,
    min_score: float | None = None,
) -> Answer:
    """Retrieve, abstain early if nothing is relevant, otherwise generate a grounded answer and verify its citations."""
    settings = get_settings()
    k = k or settings.retrieval_top_k
    min_score = settings.min_relevance_score if min_score is None else min_score

    sources = retrieve(question, k)
    top_score = sources[0].score if sources else None
    if top_score is None or top_score < min_score:
        return Answer(
            text=NOT_FOUND, abstained=True, abstain_reason="low_relevance", top_score=top_score, sources=sources
        )

    response = llm.complete(build_messages(question, sources))
    if is_abstention(response.text):
        return Answer(
            text=NOT_FOUND, abstained=True, abstain_reason="not_in_sources",
            top_score=top_score, sources=sources, llm=response,
        )

    text, citations, invalid = resolve_citations(response.text, sources)
    return Answer(
        text=text, citations=citations, invalid_citations=invalid,
        top_score=top_score, sources=sources, llm=response,
    )