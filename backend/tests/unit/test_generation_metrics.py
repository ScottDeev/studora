import pytest

from app.evaluation.generation_metrics import (
    abstention_outcome,
    answer_sentences,
    citation_coverage,
    estimate_cost,
)


def test_trailing_citation_stays_with_its_sentence():
    text = "Mitochondria make ATP. They power muscle cells. [1]"
    assert answer_sentences(text) == ["Mitochondria make ATP.", "They power muscle cells. [1]"]


def test_coverage_counts_sentences_with_a_citation():
    assert citation_coverage("Cells are small [1]. They divide. Membranes fold [2].") == pytest.approx(2 / 3)


def test_list_items_count_and_introductions_are_skipped():
    text = "The steps are:\n- The membrane folds in [1]\n- A vesicle forms"
    assert answer_sentences(text) == ["- The membrane folds in [1]", "- A vesicle forms"]
    assert citation_coverage(text) == 0.5


def test_empty_answer_has_no_coverage():
    assert citation_coverage("") is None


@pytest.mark.parametrize(
    ("should_abstain", "abstained", "expected"),
    [
        (True, True, "correct_abstention"),
        (True, False, "missed_abstention"),
        (False, True, "false_abstention"),
        (False, False, "answered"),
    ],
)
def test_abstention_outcomes(should_abstain, abstained, expected):
    assert abstention_outcome(should_abstain, abstained) == expected


def test_cost_from_tokens_and_prices():
    # 2,381 x $0.10/M + 94 x $0.50/M = $0.0002381 + $0.0000470
    assert estimate_cost(2381, 94, 0.10, 0.50) == pytest.approx(0.0002851)


def test_cost_is_unknown_without_prices():
    assert estimate_cost(2381, 94, None, 0.50) is None

def test_coverage_counts_grouped_and_wide_bracket_citations():
    assert citation_coverage("Cells divide [1, 2]. Cristae fold\u30103\u3011. No source here.") == pytest.approx(2 / 3)