"""Score generated answers: abstention outcome, citations, faithfulness, tokens and cost."""
from collections import Counter
from collections.abc import Callable
from statistics import mean
from typing import get_args

from pydantic import BaseModel

from app.evaluation.dataset import EvalQuestion
from app.evaluation.generation_metrics import (
    AbstentionOutcome,
    abstention_outcome,
    citation_coverage,
    estimate_cost,
)
from app.evaluation.judge import FaithfulnessResult, JudgeError, judge_faithfulness
from app.llm.client import LLMClient
from app.rag.answering import AbstainReason, Answer, split_general_knowledge


class GenerationResult(BaseModel):
    """Everything measured about one question's generated answer."""

    id: str
    category: str
    outcome: AbstentionOutcome
    abstain_reason: AbstainReason | None
    top_score: float | None
    answer: str
    general_knowledge: bool = False          # older result files predate this field
    citation_count: int
    invalid_citations: list[int]
    citation_coverage: float | None
    faithfulness: FaithfulnessResult | None
    judge_error: str | None
    prompt_tokens: int
    completion_tokens: int
    reasoning_tokens: int
    llm_latency_seconds: float
    cost_usd: float | None


class GenerationSummary(BaseModel):
    """Totals and averages across a whole run; per-category values include an 'overall' entry."""

    outcomes: dict[str, int]
    abstention_layers: dict[str, int]
    faithfulness: dict[str, float]
    citation_coverage: dict[str, float]
    citation_precision: dict[str, float]
    invalid_citations: int
    judge_errors: int
    prompt_tokens: int
    completion_tokens: int
    reasoning_tokens: int
    mean_llm_latency_seconds: float | None
    total_cost_usd: float | None


def evaluate_answer(
    question: EvalQuestion,
    answer: Answer,
    judge: LLMClient,
    input_price: float | None,
    output_price: float | None,
) -> GenerationResult:
    """Classify the outcome, judge the source-based part if the model answered, and cost the call.

    A labelled general-knowledge part isn't claimed to come from the sources, so it isn't judged against them.
    """
    coverage = faithfulness = judge_error = None
    from_sources, _ = split_general_knowledge(answer.text)
    if not answer.abstained and from_sources:
        coverage = citation_coverage(from_sources)
        try:
            faithfulness = judge_faithfulness(from_sources, answer.sources, judge)
        except JudgeError as error:
            judge_error = str(error)

    llm = answer.llm
    if llm is None:                        # no model call recorded: nothing spent
        tokens, latency, cost = (0, 0, 0), 0.0, 0.0
    else:
        tokens = (llm.prompt_tokens or 0, llm.completion_tokens or 0, llm.reasoning_tokens or 0)
        latency = llm.latency_seconds
        cost = estimate_cost(llm.prompt_tokens, llm.completion_tokens, input_price, output_price)

    return GenerationResult(
        id=question.id,
        category=question.category,
        outcome=abstention_outcome(question.should_abstain, answer.abstained),
        abstain_reason=answer.abstain_reason,
        top_score=answer.top_score,
        answer=answer.text,
        general_knowledge=answer.general_knowledge,
        citation_count=len(answer.citations),
        invalid_citations=answer.invalid_citations,
        citation_coverage=coverage,
        faithfulness=faithfulness,
        judge_error=judge_error,
        prompt_tokens=tokens[0],
        completion_tokens=tokens[1],
        reasoning_tokens=tokens[2],
        llm_latency_seconds=latency,
        cost_usd=cost,
    )


def mean_by_category(
    results: list[GenerationResult], value: Callable[[GenerationResult], float | None]
) -> dict[str, float]:
    """Average a value overall and per category, skipping results where it is None."""
    groups: dict[str, list[float]] = {}
    for result in results:
        number = value(result)
        if number is None:
            continue
        groups.setdefault("overall", []).append(number)
        groups.setdefault(result.category, []).append(number)
    return {name: mean(numbers) for name, numbers in groups.items()}


def summarize_generation(results: list[GenerationResult]) -> GenerationSummary:
    """Count outcomes and abstention layers; average quality metrics; total tokens and cost."""
    outcomes = Counter(result.outcome for result in results)
    costs = [result.cost_usd for result in results]
    latencies = [result.llm_latency_seconds for result in results if result.llm_latency_seconds > 0]
    return GenerationSummary(
        outcomes={outcome: outcomes.get(outcome, 0) for outcome in get_args(AbstentionOutcome)},
        abstention_layers=dict(Counter(r.abstain_reason for r in results if r.abstain_reason)),
        faithfulness=mean_by_category(results, lambda r: r.faithfulness.faithfulness if r.faithfulness else None),
        citation_coverage=mean_by_category(results, lambda r: r.citation_coverage),
        citation_precision=mean_by_category(
            results, lambda r: r.faithfulness.citation_precision if r.faithfulness else None
        ),
        invalid_citations=sum(len(result.invalid_citations) for result in results),
        judge_errors=sum(1 for result in results if result.judge_error),
        prompt_tokens=sum(result.prompt_tokens for result in results),
        completion_tokens=sum(result.completion_tokens for result in results),
        reasoning_tokens=sum(result.reasoning_tokens for result in results),
        mean_llm_latency_seconds=mean(latencies) if latencies else None,
        total_cost_usd=None if any(cost is None for cost in costs) else sum(costs),
    )