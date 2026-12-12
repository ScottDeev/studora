from datetime import date
from concurrent.futures import ThreadPoolExecutor

import pytest

from app.repositories.usage_counters import FirestoreUsageCounterRepository, InMemoryUsageCounterRepository

TODAY, TOMORROW = date(2026, 12, 12), date(2026, 12, 13)


@pytest.fixture(params=["memory", pytest.param("firestore", marks=pytest.mark.integration)])
def counters(request):
    """Every test runs against both implementations: they must behave the same."""
    if request.param == "memory":
        return InMemoryUsageCounterRepository()
    return FirestoreUsageCounterRepository(request.getfixturevalue("firestore_client"))


def test_takes_up_to_the_limit_then_refuses_without_counting(counters):
    assert [counters.take("alice", TODAY, "chat", 2) for _ in range(3)] == [True, True, False]
    assert counters.counts("alice", TODAY) == {"chat": 2, "study": 0, "upload": 0}


def test_each_user_action_and_day_counts_separately(counters):
    counters.take("alice", TODAY, "chat", 1)
    assert counters.take("alice", TODAY, "study", 1)
    assert counters.take("bob", TODAY, "chat", 1)
    assert counters.take("alice", TOMORROW, "chat", 1)
    assert counters.counts("carol", TODAY) == {"chat": 0, "study": 0, "upload": 0}


def test_giving_back_frees_one_up(counters):
    counters.take("alice", TODAY, "study", 1)
    counters.give_back("alice", TODAY, "study")
    assert counters.take("alice", TODAY, "study", 1)


def test_requests_at_the_same_moment_never_take_more_than_the_limit(counters):
    """A burst from one user (several tabs, a double click): the last allowance goes to exactly one of them."""
    with ThreadPoolExecutor(max_workers=4) as pool:
        taken = list(pool.map(lambda _: counters.take("alice", TODAY, "chat", 5), range(8)))
    assert taken.count(True) == 5
    assert counters.counts("alice", TODAY)["chat"] == 5
