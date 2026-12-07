"""Faithfulness judge: an LLM checks each answer sentence against the sources it was given."""
import litellm
from pydantic import BaseModel, Field, ValidationError

from app.core.config import get_settings
from app.evaluation.generation_metrics import answer_sentences
from app.llm.client import LLMClient, LLMResponse, Message
from app.rag.citations import CITATION
from app.rag.prompts import format_sources
from app.rag.vector_store import SearchResult

JUDGE_PROMPT = """You are a strict fact-checker for a study assistant. You receive numbered sources and the numbered sentences of an answer written from them.

For every answer sentence, decide:
- supported: true only if every factual claim in the sentence is stated in, or directly implied by, the sources. A claim that is true in the real world but absent from the sources is NOT supported.
- citation_correct: if the sentence cites sources with [n], true if at least one cited source supports it. null if the sentence cites nothing.

Write the reason before the verdicts. Judge every sentence, in order, exactly once."""

JUDGE_ATTEMPTS = 2    # the second attempt shows the judge its rejected reply and what was wrong with it
JSON_REJECTED = "json_validate_failed"   # Groq's error code when the reply didn't match the enforced schema

class SentenceVerdict(BaseModel):
    """The judge's verdict on one answer sentence. Field order matters: the reason comes before the verdicts."""

    sentence: int = Field(description="Number of the answer sentence, e.g. 1 for S1")
    reason: str = Field(description="One short sentence: which source supports the claims, or what is missing")
    supported: bool = Field(description="True only if every claim in the sentence is in the sources")
    citation_correct: bool | None = Field(
        description="If the sentence cites sources: does a cited source support it? Null if it cites none"
    )


class JudgeVerdicts(BaseModel):
    """The judge's full reply: one verdict per answer sentence."""

    verdicts: list[SentenceVerdict]


class FaithfulnessResult(BaseModel):
    """How well one answer is grounded in its sources."""

    sentences: list[str]
    verdicts: list[SentenceVerdict]
    faithfulness: float
    citation_precision: float | None
    judge: LLMResponse | None = None


class JudgeError(Exception):
    """The judge's reply could not be used to score the answer."""


def judge_client() -> LLMClient:
    """An LLM client configured as the judge: its own model, reasoning effort and budget, temperature 0."""
    settings = get_settings()
    return LLMClient(
        model=settings.judge_model,
        reasoning_effort=settings.judge_reasoning_effort,
        temperature=0.0,
        max_tokens=settings.judge_max_tokens,
    )


def build_judge_messages(sentences: list[str], sources: list[SearchResult]) -> list[Message]:
    """The same numbered sources the answer was written from, then the answer's sentences labelled S1, S2..."""
    numbered = "\n".join(f"[S{number}] {sentence}" for number, sentence in enumerate(sentences, start=1))
    user = f"<sources>\n{format_sources(sources)}\n</sources>\n\n<answer>\n{numbered}\n</answer>"
    return [
        {"role": "system", "content": JUDGE_PROMPT},
        {"role": "user", "content": user},
    ]


def score_verdicts(sentences: list[str], verdicts: list[SentenceVerdict]) -> FaithfulnessResult:
    """Check there is exactly one verdict per sentence, then compute faithfulness and citation precision."""
    by_number = {verdict.sentence: verdict for verdict in verdicts}
    if len(verdicts) != len(sentences) or sorted(by_number) != list(range(1, len(sentences) + 1)):
        raise JudgeError(
            f"Expected one verdict for each of sentences 1-{len(sentences)}, got {[v.sentence for v in verdicts]}"
        )
    ordered = []
    for number, sentence in enumerate(sentences, start=1):
        verdict = by_number[number]
        cites = bool(CITATION.search(sentence))
        citation_correct = bool(verdict.citation_correct) if cites else None
        ordered.append(verdict.model_copy(update={"citation_correct": citation_correct}))

    citing = [verdict for verdict in ordered if verdict.citation_correct is not None]
    return FaithfulnessResult(
        sentences=sentences,
        verdicts=ordered,
        faithfulness=sum(verdict.supported for verdict in ordered) / len(ordered),
        citation_precision=sum(v.citation_correct for v in citing) / len(citing) if citing else None,
    )


def judge_faithfulness(answer_text: str, sources: list[SearchResult], llm: LLMClient) -> FaithfulnessResult | None:
    """Ask the judge for a verdict on every sentence, with one corrective retry; None if there is nothing to judge."""
    sentences = answer_sentences(answer_text)
    if not sentences:
        return None
    messages = build_judge_messages(sentences, sources)
    for attempt in range(1, JUDGE_ATTEMPTS + 1):
        try:
            response = llm.complete(messages, response_format=JudgeVerdicts)
        except litellm.BadRequestError as error:
            if JSON_REJECTED not in str(error):
                raise
            problem = "the provider rejected the reply as invalid JSON (often a reply cut off by the token limit)"
            continue
        
        try:
            verdicts = JudgeVerdicts.model_validate_json(response.text).verdicts
            return score_verdicts(sentences, verdicts).model_copy(update={"judge": response})
        except ValidationError as error:
            problem = f"the reply does not match the verdict schema: {error}"
        except JudgeError as error:
            problem = str(error)
        if attempt < JUDGE_ATTEMPTS:
            messages = messages + [
                {"role": "assistant", "content": response.text},
                {"role": "user", "content": f"That reply could not be used: {problem}\n"
                                            f"Return exactly one verdict for each sentence S1-S{len(sentences)}, "
                                            f"as JSON matching the schema."},
            ]
    raise JudgeError(f"The judge's reply was unusable after {JUDGE_ATTEMPTS} attempts; {problem}")