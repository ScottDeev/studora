import pytest
from fastapi.testclient import TestClient

from app.api.dependencies import get_conversation_repository
from app.main import create_app
from app.repositories.conversations import InMemoryConversationRepository
from app.repositories.feedback import InMemoryFeedbackRepository, get_feedback_repository

ALICE = {"Authorization": "Bearer dev:alice"}
ALICE_PREMIUM = {"Authorization": "Bearer dev:alice:premium"}
ANSWER = {"rating": 4, "satisfaction": "satisfied", "premiumInterest": "maybe", "comment": "Love the citations."}


@pytest.fixture
def conversations():
    return InMemoryConversationRepository()


@pytest.fixture
def feedback():
    return InMemoryFeedbackRepository()


@pytest.fixture
def client(conversations, feedback):
    app = create_app()
    app.dependency_overrides[get_conversation_repository] = lambda: conversations
    app.dependency_overrides[get_feedback_repository] = lambda: feedback
    return TestClient(app)


def chats(conversations, count: int, owner: str = "alice"):
    for n in range(count):
        conversations.create(owner, "bio", f"Question {n}")


def should_ask(client) -> bool:
    return client.get("/api/v1/feedback/status", headers=ALICE).json()["shouldAsk"]


def test_asks_only_after_three_chats(client, conversations):
    chats(conversations, 2)
    chats(conversations, 5, owner="bob")          # someone else's chats don't count
    assert should_ask(client) is False
    chats(conversations, 1)
    assert should_ask(client) is True


def test_the_threshold_is_a_setting(client, conversations, monkeypatch):
    monkeypatch.setenv("FEEDBACK_AFTER_CONVERSATIONS", "1")
    from app.core.config import get_settings
    get_settings.cache_clear()
    chats(conversations, 1)
    assert should_ask(client) is True


def test_showing_the_prompt_keeps_asking_until_answered_or_dismissed(client, conversations):
    chats(conversations, 3)
    assert client.post("/api/v1/feedback/prompt", json={"event": "shown"}, headers=ALICE).status_code == 204
    assert should_ask(client) is True              # shown but ignored: e.g. they closed the tab
    client.post("/api/v1/feedback/prompt", json={"event": "dismissed"}, headers=ALICE)
    assert should_ask(client) is False


def test_feedback_is_stored_with_the_plan_and_ends_the_asking(client, conversations, feedback):
    chats(conversations, 3)
    response = client.post("/api/v1/feedback", json={**ANSWER, "source": "prompt"}, headers=ALICE_PREMIUM)

    assert response.status_code == 201
    [stored] = feedback.feedback
    assert stored.id == response.json()["id"]
    assert (stored.user_id, stored.tier, stored.rating, stored.satisfaction, stored.premium_interest) == (
        "alice", "premium", 4, "satisfied", "maybe")
    assert (stored.comment, stored.source) == ("Love the citations.", "prompt")
    assert should_ask(client) is False


def test_feedback_from_the_menu_also_stops_the_prompt(client, conversations, feedback):
    client.post("/api/v1/feedback", json={"rating": 5, "satisfaction": "very_satisfied", "premiumInterest": "no"},
                headers=ALICE)
    chats(conversations, 3)
    assert feedback.feedback[0].source == "menu" and feedback.feedback[0].comment is None
    assert should_ask(client) is False


def test_a_blank_comment_is_no_comment(client, feedback):
    client.post("/api/v1/feedback", json={**ANSWER, "comment": "   "}, headers=ALICE)
    assert feedback.feedback[0].comment is None


@pytest.mark.parametrize("change", [
    {"rating": 0}, {"rating": 6}, {"satisfaction": "meh"}, {"premiumInterest": "sure"},
    {"comment": "x" * 1001}, {"source": "email"}, {"userId": "bob"}, {"tier": "premium"},
])
def test_invalid_feedback_is_a_422_and_stores_nothing(client, feedback, change):
    response = client.post("/api/v1/feedback", json={**ANSWER, **change}, headers=ALICE)
    assert response.status_code == 422
    assert feedback.feedback == []


def test_an_unknown_prompt_event_is_a_422(client):
    assert client.post("/api/v1/feedback/prompt", json={"event": "submitted"}, headers=ALICE).status_code == 422


@pytest.mark.parametrize(("method", "path"), [("get", "/api/v1/feedback/status"), ("post", "/api/v1/feedback")])
def test_feedback_needs_a_signed_in_user(client, method, path):
    assert getattr(client, method)(path).status_code == 401
