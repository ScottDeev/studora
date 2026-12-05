"""Retrieval metrics for one question's ranked results."""
import math

from pydantic import BaseModel


class RetrievalScores(BaseModel):
    """All retrieval metrics for one question at one K."""

    recall: float
    precision: float
    reciprocal_rank: float
    ndcg: float


def check_k(k: int) -> None:
    """Reject a K that would make every metric meaningless."""
    if k < 1:
        raise ValueError(f"k must be at least 1, got {k}")


def evidence_recall_at_k(matches: list[set[int]], evidence_count: int, k: int) -> float:
    """Share of the question's evidence snippets found anywhere in the top k results."""
    check_k(k)
    if evidence_count < 1:
        raise ValueError("Recall needs at least one evidence snippet; leave unanswerable questions out")
    found = set().union(*matches[:k])
    return len(found) / evidence_count


def precision_at_k(relevant: list[bool], k: int) -> float:
    """Share of the k result slots filled by a relevant chunk; missing results count as misses."""
    check_k(k)
    return sum(relevant[:k]) / k


def reciprocal_rank(relevant: list[bool], k: int) -> float:
    """1 / rank of the first relevant result in the top k, or 0 if there is none."""
    check_k(k)
    for rank, is_relevant in enumerate(relevant[:k], start=1):
        if is_relevant:
            return 1 / rank
    return 0.0


def ndcg_at_k(relevant: list[bool], total_relevant: int, k: int) -> float:
    """Discounted gain of the top k results, divided by the gain of a perfect ranking."""
    check_k(k)
    if total_relevant < 1:
        raise ValueError("nDCG needs at least one relevant chunk in the index")
    dcg = sum(1 / math.log2(rank + 1) for rank, is_relevant in enumerate(relevant[:k], start=1) if is_relevant)
    ideal = sum(1 / math.log2(rank + 1) for rank in range(1, min(k, total_relevant) + 1))
    return dcg / ideal


def score_question(matches: list[set[int]], evidence_count: int, total_relevant: int, k: int) -> RetrievalScores:
    """Compute every metric for one question from the snippets each ranked result contains."""
    relevant = [bool(found) for found in matches]
    return RetrievalScores(
        recall=evidence_recall_at_k(matches, evidence_count, k),
        precision=precision_at_k(relevant, k),
        reciprocal_rank=reciprocal_rank(relevant, k),
        ndcg=ndcg_at_k(relevant, total_relevant, k),
    )