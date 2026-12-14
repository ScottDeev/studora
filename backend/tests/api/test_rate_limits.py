import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.main import create_app

ALICE = {"Authorization": "Bearer dev:alice"}
BOB = {"Authorization": "Bearer dev:bob"}
MISSING_COURSE = {"courseId": "nosuchcourse"}


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("REQUESTS_PER_MINUTE", "3")
    monkeypatch.setenv("MODEL_REQUESTS_PER_MINUTE", "1")
    get_settings.cache_clear()
    return TestClient(create_app())


def test_each_user_gets_their_own_per_minute_limit(client):
    assert [client.get("/api/v1/courses", headers=ALICE).status_code for _ in range(3)] == [200] * 3

    refused = client.get("/api/v1/courses", headers=ALICE)
    assert refused.status_code == 429
    assert refused.json()["detail"].startswith("Too many requests. Try again in ")
    assert 1 <= int(refused.headers["Retry-After"]) <= 60
    assert client.get("/api/v1/courses", headers=BOB).status_code == 200


def test_health_checks_are_never_limited(client):
    assert {client.get("/api/v1/health").status_code for _ in range(10)} == {200}


@pytest.mark.parametrize(("path", "body"), [
    ("/api/v1/chat/stream", {**MISSING_COURSE, "message": "What makes ATP?"}),
    ("/api/v1/learning-tools/quiz", MISSING_COURSE),
    ("/api/v1/learning-tools/flashcards", MISSING_COURSE),
    ("/api/v1/learning-tools/outline", MISSING_COURSE),
])
def test_model_requests_have_a_stricter_limit(client, path, body):
    assert client.post(path, json=body, headers=ALICE).status_code == 404      # counted, though it failed
    assert client.post(path, json=body, headers=ALICE).status_code == 429      # see also test_chat.py


def test_model_and_request_limits_are_counted_separately(client):
    client.post("/api/v1/learning-tools/quiz", json=MISSING_COURSE, headers=ALICE)   # 1 of 3 requests, 1 of 1 model
    assert client.get("/api/v1/courses", headers=ALICE).status_code == 200
    assert client.post("/api/v1/learning-tools/outline", json=MISSING_COURSE, headers=ALICE).status_code == 429
