import math

import pytest

from app.evaluation.metrics import (
    evidence_recall_at_k,
    ndcg_at_k,
    precision_at_k,
    reciprocal_rank,
    score_question,
)


def test_recall_counts_distinct_snippets_within_k():
    matches = [{0}, set(), {0, 1}]
    assert evidence_recall_at_k(matches, evidence_count=3, k=2) == pytest.approx(1 / 3)  # only snippet 0
    assert evidence_recall_at_k(matches, evidence_count=3, k=3) == pytest.approx(2 / 3)  # snippets 0 and 1


def test_recall_rejects_questions_without_evidence():
    with pytest.raises(ValueError):
        evidence_recall_at_k([set()], evidence_count=0, k=1)


def test_precision_counts_missing_results_as_misses():
    assert precision_at_k([True, False, True], k=2) == 0.5
    assert precision_at_k([True, False, True], k=5) == 0.4  # 2 relevant out of 5 slots


def test_reciprocal_rank_uses_first_relevant_result():
    assert reciprocal_rank([False, False, True], k=5) == pytest.approx(1 / 3)
    assert reciprocal_rank([False, False, True], k=2) == 0.0  # the hit is outside k
    assert reciprocal_rank([], k=5) == 0.0


def test_ndcg_is_one_for_a_perfect_ranking():
    assert ndcg_at_k([True, True, False], total_relevant=2, k=3) == pytest.approx(1.0)


def test_ndcg_discounts_a_hit_at_rank_two():
    # DCG = 1 / log2(3); the ideal puts the single relevant chunk at rank 1, so ideal = 1
    assert ndcg_at_k([False, True], total_relevant=1, k=2) == pytest.approx(1 / math.log2(3))


def test_ndcg_ideal_is_capped_at_k():
    # 5 relevant chunks exist, but only 2 fit in the top 2, so filling both slots is perfect
    assert ndcg_at_k([True, True], total_relevant=5, k=2) == pytest.approx(1.0)


def test_k_must_be_positive():
    with pytest.raises(ValueError):
        precision_at_k([True], k=0)


def test_score_question_combines_all_metrics():
    scores = score_question([set(), {0}, {1}], evidence_count=2, total_relevant=2, k=3)
    assert scores.recall == 1.0
    assert scores.precision == pytest.approx(2 / 3)
    assert scores.reciprocal_rank == 0.5
    # DCG = 1/log2(3) + 1/log2(4); ideal = 1/log2(2) + 1/log2(3)
    expected = (1 / math.log2(3) + 1 / math.log2(4)) / (1 + 1 / math.log2(3))
    assert scores.ndcg == pytest.approx(expected)