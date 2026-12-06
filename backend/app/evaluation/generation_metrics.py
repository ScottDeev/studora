"""Generation metrics that need no LLM: abstention outcomes, citation coverage and cost."""
import re
from typing import Literal
from app.rag.citations import CITATION

SENTENCE_OR_LINE = re.compile(r"(?<=[.!?])\s+|\n+")

AbstentionOutcome = Literal["correct_abstention", "missed_abstention", "false_abstention", "answered"]


def answer_sentences(text: str) -> list[str]:
    """Split an answer into sentences and list items, keeping trailing citations with their sentence."""
    sentences = []
    for part in SENTENCE_OR_LINE.split(text):
        part = part.strip()
        if not part or part.endswith(":"):
            continue
        only_citations = CITATION.sub("", part).strip(" .") == ""
        if only_citations and sentences:
            sentences[-1] += " " + part
        else:
            sentences.append(part)
    return sentences


def citation_coverage(text: str) -> float | None:
    """Share of answer sentences that cite at least one source; None for an empty answer."""
    sentences = answer_sentences(text)
    if not sentences:
        return None
    return sum(1 for sentence in sentences if CITATION.search(sentence)) / len(sentences)


def abstention_outcome(should_abstain: bool, abstained: bool) -> AbstentionOutcome:
    """Classify one answer by what it should have done and what it did."""
    if should_abstain:
        return "correct_abstention" if abstained else "missed_abstention"
    return "false_abstention" if abstained else "answered"


def estimate_cost(
    prompt_tokens: int | None,
    completion_tokens: int | None,
    input_price_per_million: float | None,
    output_price_per_million: float | None,
) -> float | None:
    """Cost in USD from token counts and published prices; None if any number is unknown."""
    values = (prompt_tokens, completion_tokens, input_price_per_million, output_price_per_million)
    if any(value is None for value in values):
        return None
    return (prompt_tokens * input_price_per_million + completion_tokens * output_price_per_million) / 1_000_000