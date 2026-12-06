import pytest

from app.rag.citations import cited_numbers


def test_numbers_come_in_order_of_first_appearance_without_repeats():
    assert cited_numbers("Both organelles [1, 2]. Mitochondria again [1]. Also [3].") == [1, 2, 3]


def test_wide_brackets_count_as_citations():
    assert cited_numbers("They are called cristae\u30101\u3011\uff3b2\uff3d.") == [1, 2]


@pytest.mark.parametrize("text", ["[a]", "[ 1]", "[]", "[1,]", "items[i]"])
def test_things_that_only_look_like_citations(text):
    assert cited_numbers(text) == []