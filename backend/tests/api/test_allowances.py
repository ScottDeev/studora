from datetime import date

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.api.allowances import Allowance
from app.core.auth import CurrentUser
from app.core.config import get_settings
from app.main import create_app
from app.repositories.usage_counters import InMemoryUsageCounterRepository

ALICE = {"Authorization": "Bearer dev:alice"}


@pytest.fixture
def small_limits(monkeypatch):
    for name, value in {"FREE_DAILY_QUESTIONS": "2", "FREE_DAILY_STUDY_SETS": "1", "FREE_DAILY_UPLOADS": "1",
                        "PREMIUM_DAILY_QUESTIONS": "5"}.items():
        monkeypatch.setenv(name, value)
    get_settings.cache_clear()


def test_the_last_allowance_is_refused_with_when_it_resets(small_limits):
    allowance = Allowance(CurrentUser(id="alice"), InMemoryUsageCounterRepository(), day=date(2026, 12, 12))
    allowance.take("study")
    with pytest.raises(HTTPException) as refused:
        allowance.take("study")
    assert refused.value.status_code == 429
    assert refused.value.detail == ("You've used all 1 of today's study sets (outlines, quizzes and flashcard decks) "
                                    "on the free plan. They reset at midnight UTC.")
    assert int(refused.value.headers["Retry-After"]) >= 1


def test_premium_users_get_their_own_limits(small_limits):
    assert Allowance(CurrentUser(id="bob", tier="premium"), InMemoryUsageCounterRepository()).limits["chat"] == 5


def test_work_that_fails_gives_its_allowance_back(small_limits):
    counters = InMemoryUsageCounterRepository()
    allowance = Allowance(CurrentUser(id="alice"), counters, day=date(2026, 12, 12))
    with pytest.raises(RuntimeError):
        with allowance.spend("study"):
            raise RuntimeError("the model failed")
    assert counters.counts("alice", date(2026, 12, 12))["study"] == 0


def test_usage_shows_what_is_used_and_left_today(small_limits):
    client = TestClient(create_app())
    usage = client.get("/api/v1/me/usage", headers=ALICE).json()
    assert usage["tier"] == "free"
    assert usage["allowances"] == {"chat": {"used": 0, "limit": 2}, "study": {"used": 0, "limit": 1},
                                   "upload": {"used": 0, "limit": 1}}
    assert usage["resetsAt"].endswith(("T00:00:00Z", "T00:00:00+00:00"))
