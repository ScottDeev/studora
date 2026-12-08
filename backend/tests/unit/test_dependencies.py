import pytest

from app.api.dependencies import get_conversation_repository, get_course_repository, get_document_repository
from app.core.config import get_settings
from app.repositories.conversations import FirestoreConversationRepository, InMemoryConversationRepository
from app.repositories.courses import FirestoreCourseRepository, InMemoryCourseRepository
from app.repositories.documents import FirestoreDocumentRepository, InMemoryDocumentRepository

GETTERS = [get_course_repository, get_conversation_repository, get_document_repository]


@pytest.fixture(autouse=True)
def fresh_cache():
    """The repositories and settings are cached per process; start and end each test without them."""
    for cached in [get_settings, *GETTERS]:
        cached.cache_clear()
    yield
    for cached in [get_settings, *GETTERS]:
        cached.cache_clear()


def test_memory_repositories_by_default(monkeypatch):
    monkeypatch.setenv("DATA_BACKEND", "memory")
    repositories = [getter() for getter in GETTERS]
    assert [type(r) for r in repositories] == [
        InMemoryCourseRepository, InMemoryConversationRepository, InMemoryDocumentRepository,
    ]


@pytest.mark.integration
def test_firestore_repositories_when_configured(monkeypatch, firestore_client):
    monkeypatch.setenv("DATA_BACKEND", "firestore")
    monkeypatch.setattr("app.api.dependencies.get_firestore", lambda: firestore_client)
    repositories = [getter() for getter in GETTERS]
    assert [type(r) for r in repositories] == [
        FirestoreCourseRepository, FirestoreConversationRepository, FirestoreDocumentRepository,
    ]