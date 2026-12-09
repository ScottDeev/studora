import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from tests.fakes import MissingDatabase


def test_the_server_checks_firestore_when_it_starts(monkeypatch):
    monkeypatch.setattr("app.main.check_settings", lambda settings: None)   # no real credentials needed
    monkeypatch.setenv("DATA_BACKEND", "firestore")
    monkeypatch.setattr("app.main.get_firestore", lambda: MissingDatabase())
    with pytest.raises(RuntimeError, match="No Firestore database"):
        with TestClient(create_app()):      # entering the client runs the startup (lifespan)
            pass


def test_memory_storage_checks_nothing(monkeypatch):
    monkeypatch.setenv("DATA_BACKEND", "memory")
    monkeypatch.setattr("app.main.get_firestore", lambda: pytest.fail("Firestore must not be touched"))
    with TestClient(create_app()) as client:
        assert client.get("/api/v1/health").status_code == 200