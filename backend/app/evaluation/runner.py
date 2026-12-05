"""Score every question in a dataset against a retriever, and summarise the results."""
from collections.abc import Callable
from statistics import mean

from pydantic import BaseModel, computed_field

from app.evaluation.dataset import EvalQuestion
from app.evaluation.evidence import matched_snippets
from app.evaluation.metrics import RetrievalScores, score_question
from app.rag.chunking import Chunk
from app.rag.vector_store import SearchResult

KS = (1, 3, 5, 10)

Retriever = Callable[[str, int], list[SearchResult]]


class QuestionResult(BaseModel):
    """What retrieval returned for one question, and how it scored at each K."""

    id: str
    category: str
    should_abstain: bool
    top_score: float | None
    retrieved_chunks: list[int]
    scores: dict[int, RetrievalScores]


class ScoreGap(BaseModel):
    """Whether a similarity threshold could separate answerable from unanswerable questions."""

    lowest_answerable: float
    highest_unanswerable: float

    @computed_field
    @property
    def separable(self) -> bool:
        return self.highest_unanswerable < self.lowest_answerable


def evaluate_question(
    question: EvalQuestion, retrieve: Retriever, chunks: list[Chunk], ks: tuple[int, ...] = KS
) -> QuestionResult:
    """Retrieve once at the largest K, then score the ranking at every K."""
    results = retrieve(question.question, max(ks))
    scores = {}
    if not question.should_abstain:
        matches = [matched_snippets(result.text, question.evidence) for result in results]
        total_relevant = sum(1 for chunk in chunks if matched_snippets(chunk.text, question.evidence))
        scores = {k: score_question(matches, len(question.evidence), total_relevant, k) for k in ks}
    return QuestionResult(
        id=question.id,
        category=question.category,
        should_abstain=question.should_abstain,
        top_score=results[0].score if results else None,
        retrieved_chunks=[result.chunk_index for result in results],
        scores=scores,
    )


def average_scores(scores: list[RetrievalScores]) -> RetrievalScores:
    """Average each metric across questions."""
    return RetrievalScores(
        **{name: mean(getattr(score, name) for score in scores) for name in RetrievalScores.model_fields}
    )


def summarize(results: list[QuestionResult], ks: tuple[int, ...] = KS) -> dict[str, dict[int, RetrievalScores]]:
    """Average every metric at every K, over all answerable questions and per category."""
    answerable = [result for result in results if not result.should_abstain]
    if not answerable:
        return {}
    groups = {"overall": answerable}
    for result in answerable:
        groups.setdefault(result.category, []).append(result)
    return {
        name: {k: average_scores([result.scores[k] for result in group]) for k in ks}
        for name, group in groups.items()
    }


def score_gap(results: list[QuestionResult]) -> ScoreGap | None:
    """Compare top scores of answerable and unanswerable questions; None if either group is empty."""
    answerable = [r.top_score for r in results if not r.should_abstain and r.top_score is not None]
    unanswerable = [r.top_score for r in results if r.should_abstain and r.top_score is not None]
    if not answerable or not unanswerable:
        return None
    return ScoreGap(lowest_answerable=min(answerable), highest_unanswerable=max(unanswerable))