from datetime import UTC, datetime, timedelta

import pytest

from app.repositories.feedback import Feedback, FirestoreFeedbackRepository, InMemoryFeedbackRepository


@pytest.fixture(params=["memory", pytest.param("firestore", marks=pytest.mark.integration)])
def repository(request):
    """Every test runs against both implementations: they must behave the same."""
    if request.param == "memory":
        return InMemoryFeedbackRepository()
    return FirestoreFeedbackRepository(request.getfixturevalue("firestore_client"))


def feedback(id: str, created_at: datetime, **overrides) -> Feedback:
    fields = dict(id=id, user_id="alice", tier="free", rating=4, satisfaction="satisfied", premium_interest="maybe",
                  comment="Citations are great.", source="prompt", created_at=created_at)
    return Feedback(**{**fields, **overrides})


def test_feedback_survives_a_round_trip_and_is_read_back_by_time(repository):
    now = datetime.now(UTC)
    old = feedback("old", now - timedelta(days=10))
    new = feedback("new", now, user_id="bob", tier="premium", comment=None, source="menu")
    repository.add(new)
    repository.add(old)

    assert repository.since(now - timedelta(days=1)) == [new]
    assert repository.since(now - timedelta(days=30)) == [old, new]


def test_a_user_nobody_has_asked_has_an_empty_prompt_state(repository):
    state = repository.prompt_state("alice")
    assert (state.id, state.shown_at, state.dismissed_at, state.submitted_at) == ("alice", None, None, None)


def test_prompt_events_are_kept_per_user_and_the_first_time_counts(repository):
    shown = repository.record_prompt("alice", "shown")
    again = repository.record_prompt("alice", "shown")
    repository.record_prompt("alice", "dismissed")

    assert shown.shown_at is not None and again.shown_at == shown.shown_at
    state = repository.prompt_state("alice")
    assert state.shown_at == shown.shown_at and state.dismissed_at is not None and state.submitted_at is None
    assert repository.prompt_state("bob").shown_at is None
