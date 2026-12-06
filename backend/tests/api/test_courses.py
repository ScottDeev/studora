import pytest
from fastapi.testclient import TestClient

from app.api.dependencies import get_course_repository
from app.main import create_app
from app.repositories.courses import InMemoryCourseRepository

ALICE = {"Authorization": "Bearer dev:alice"}
BOB = {"Authorization": "Bearer dev:bob"}


@pytest.fixture
def client():
    """A fresh app with its own empty course store, so tests don't share courses."""
    app = create_app()
    repository = InMemoryCourseRepository()
    app.dependency_overrides[get_course_repository] = lambda: repository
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


@pytest.mark.parametrize("body", [{"title": "  "}, {"title": "x" * 121}, {"title": "Bio", "ownerId": "bob"}])
def test_invalid_courses_are_rejected(client, body):
    assert client.post("/api/v1/courses", headers=ALICE, json=body).status_code == 422


def test_a_malformed_id_is_rejected_before_lookup(client):
    assert client.get("/api/v1/courses/bad.id", headers=ALICE).status_code == 422


def test_courses_need_a_token(client):
    assert client.get("/api/v1/courses").status_code == 401