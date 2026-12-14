import pytest
from fastapi.testclient import TestClient

from app.api.dependencies import (
    get_conversation_repository,
    get_course_repository,
    get_document_repository,
    get_file_storage,
    get_outline_repository,
    get_vector_store,
)
from app.main import create_app
from app.repositories.conversations import InMemoryConversationRepository
from app.repositories.courses import InMemoryCourseRepository
from app.repositories.documents import InMemoryDocumentRepository, new_document
from app.repositories.outlines import InMemoryOutlineRepository
from app.storage import LocalFileStorage
from tests.fakes import FakeStore

ALICE = {"Authorization": "Bearer dev:alice"}
BOB = {"Authorization": "Bearer dev:bob"}


class Stores:
    """Empty stores for one test, so tests don't share courses and nothing touches real files or Chroma."""

    def __init__(self, tmp_path):
        self.courses = InMemoryCourseRepository()
        self.documents = InMemoryDocumentRepository()
        self.conversations = InMemoryConversationRepository()
        self.outlines = InMemoryOutlineRepository()
        self.storage = LocalFileStorage(tmp_path)
        self.vectors = FakeStore()


@pytest.fixture
def stores(tmp_path):
    return Stores(tmp_path)


@pytest.fixture
def client(stores):
    app = create_app()
    app.dependency_overrides[get_course_repository] = lambda: stores.courses
    app.dependency_overrides[get_document_repository] = lambda: stores.documents
    app.dependency_overrides[get_conversation_repository] = lambda: stores.conversations
    app.dependency_overrides[get_outline_repository] = lambda: stores.outlines
    app.dependency_overrides[get_file_storage] = lambda: stores.storage
    app.dependency_overrides[get_vector_store] = lambda: stores.vectors
    return TestClient(app)


def create(client, title="Biology", headers=ALICE):
    return client.post("/api/v1/courses", headers=headers, json={"title": title, "description": "Cells"})


def test_create_returns_201_and_the_course_in_camel_case(client):
    response = create(client)
    assert response.status_code == 201
    body = response.json()
    assert body["title"] == "Biology"
    assert set(body) == {"id", "title", "description", "createdAt", "updatedAt"}


def test_created_course_appears_in_the_list_and_can_be_read(client):
    course = create(client).json()
    assert client.get("/api/v1/courses", headers=ALICE).json() == [course]
    assert client.get(f"/api/v1/courses/{course['id']}", headers=ALICE).json() == course


def test_another_user_gets_404_not_403(client):
    course_id = create(client).json()["id"]
    assert client.get("/api/v1/courses", headers=BOB).json() == []
    assert client.get(f"/api/v1/courses/{course_id}", headers=BOB).status_code == 404
    assert client.delete(f"/api/v1/courses/{course_id}", headers=BOB).status_code == 404


def test_delete_returns_204_then_the_course_is_gone(client):
    course_id = create(client).json()["id"]
    assert client.delete(f"/api/v1/courses/{course_id}", headers=ALICE).status_code == 204
    assert client.get(f"/api/v1/courses/{course_id}", headers=ALICE).status_code == 404

def test_deleting_a_course_deletes_its_documents_and_conversations(client, stores):
    course_id = create(client).json()["id"]
    stores.documents.add(new_document("alice", course_id, "d1", "notes.pdf", 4))
    stores.conversations.create("alice", course_id, "Chat")

    assert client.delete(f"/api/v1/courses/{course_id}", headers=ALICE).status_code == 204

    assert stores.documents.for_owner("alice") == []
    assert stores.conversations.for_owner("alice") == []

@pytest.mark.parametrize("body", [{"title": "  "}, {"title": "x" * 121}, {"title": "Bio", "ownerId": "bob"}])
def test_invalid_courses_are_rejected(client, body):
    assert client.post("/api/v1/courses", headers=ALICE, json=body).status_code == 422


def test_a_malformed_id_is_rejected_before_lookup(client):
    assert client.get("/api/v1/courses/bad.id", headers=ALICE).status_code == 422


def test_courses_need_a_token(client):
    assert client.get("/api/v1/courses").status_code == 401

def test_rename_returns_the_updated_course(client):
    course = create(client).json()

    response = client.patch(f"/api/v1/courses/{course['id']}", headers=ALICE, json={"title": "  Biology 101 "})

    assert response.status_code == 200
    renamed = response.json()
    assert (renamed["title"], renamed["description"]) == ("Biology 101", "Cells")
    assert client.get(f"/api/v1/courses/{course['id']}", headers=ALICE).json() == renamed


def test_another_users_course_cant_be_renamed(client):
    course_id = create(client).json()["id"]
    assert client.patch(f"/api/v1/courses/{course_id}", headers=BOB, json={"title": "Mine"}).status_code == 404
    assert client.get(f"/api/v1/courses/{course_id}", headers=ALICE).json()["title"] == "Biology"


@pytest.mark.parametrize("body", [{}, {"title": "  "}, {"title": "x" * 121}, {"title": None, "description": None},
                                  {"title": "Bio", "ownerId": "bob"}])
def test_invalid_updates_are_rejected(client, body):
    course_id = create(client).json()["id"]
    assert client.patch(f"/api/v1/courses/{course_id}", headers=ALICE, json=body).status_code == 422
