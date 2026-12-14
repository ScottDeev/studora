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

def test_startup_resumes_interrupted_uploads_in_the_background(monkeypatch):
    import threading
    called = threading.Event()
    monkeypatch.setenv("DATA_BACKEND", "memory")
    monkeypatch.setattr("app.main.resume_documents", called.set)
    with TestClient(create_app()) as client:
        assert client.get("/api/v1/health").status_code == 200
        assert called.wait(timeout=5)


def test_resuming_can_be_turned_off(monkeypatch):
    monkeypatch.setenv("DATA_BACKEND", "memory")
    monkeypatch.setenv("RESUME_UNFINISHED_DOCUMENTS", "false")
    monkeypatch.setattr("app.main.resume_documents", lambda: pytest.fail("must not resume"))
    with TestClient(create_app()) as client:
        assert client.get("/api/v1/health").status_code == 200


def test_a_failure_while_resuming_is_logged_not_raised(monkeypatch, caplog):
    import app.main as main
    monkeypatch.setattr(main, "get_document_repository", lambda: (_ for _ in ()).throw(RuntimeError("boom")))
    main.resume_documents()
    assert "Resuming interrupted documents failed" in caplog.text
