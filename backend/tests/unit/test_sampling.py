import random

import pytest

from app.learning.sampling import spread_sample
from app.rag.vector_store import Passage


def course(*lengths: int) -> list[Passage]:
    """Documents d0, d1, ... with the given numbers of passages, in reading order."""
    return [
        Passage(text=f"d{d}-{i}", document_id=f"d{d}", document_name=f"d{d}.pdf", page_start=i + 1, page_end=i + 1,
                chunk_index=i)
        for d, length in enumerate(lengths)
        for i in range(length)
    ]


def test_takes_one_passage_from_each_equal_stretch_of_the_course():
    passages = course(100)
    picked = spread_sample(passages, 10, random.Random(1))
    positions = [passages.index(p) for p in picked]
    assert [position // 10 for position in positions] == list(range(10))   # one per tenth, in order


def test_longer_documents_get_more_picks():
    picked = spread_sample(course(80, 20), 10, random.Random(2))
    assert [p.document_id for p in picked] == ["d0"] * 8 + ["d1"] * 2


def test_each_run_can_pick_differently():
    passages = course(100)
    runs = {tuple(p.text for p in spread_sample(passages, 10, random.Random(seed))) for seed in range(5)}
    assert len(runs) > 1


def test_a_small_course_is_used_whole():
    passages = course(3)
    assert spread_sample(passages, 10) == passages
    assert spread_sample([], 10) == []


def test_count_must_be_positive():
    with pytest.raises(ValueError):
        spread_sample(course(5), 0)