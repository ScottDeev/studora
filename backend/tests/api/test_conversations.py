import pytest
from fastapi.testclient import TestClient

from app.api.dependencies import get_conversation_repository
from app.main import create_app
from app.rag.answering import Citation
from app.repositories.conversations import AnswerDetails, InMemoryConversationRepository

ALICE = {"Authorization": "Bearer dev:alice"}
BOB = {"Authorization": "Bearer dev:bob"}


@pytest.fixture
def repository():
    return InMemoryConversationRepository()


@pytest.fixture
def client(repository):
    app = create_app()
    app.dependency_overrides[get_conversation_repository] = lambda: repository
    return TestClient(app)


def seed(repository):
    """Alice has one biology conversation with a question and a cited answer."""
    conversation = repository.create("alice", "bio", "What makes ATP?")
    repository.add_message("alice", conversation.id, "user", "What makes ATP?")
    citation = Citation(number=1, document_id="bio", document_name="bio.pdf", page_start=11, page_end=11,
                        chunk_index=15, text="Mitochondria make ATP.")
    repository.add_message("alice", conversation.id, "assistant", "Mitochondria [1].", AnswerDetails(
        model_used="fake", model_tier="free", source_references=[citation], invalid_citations=[7],
    ))
    return conversation


def test_list_filters_by_course(client, repository):
    conversation = seed(repository)
    repository.create("alice", "chem", "Bonds")
    listed = client.get("/api/v1/conversations", headers=ALICE, params={"courseId": "bio"}).json()
    assert [item["id"] for item in listed] == [conversation.id]
    assert set(listed[0]) == {"id", "courseId", "title", "createdAt", "updatedAt"}


def test_a_conversation_comes_back_with_its_messages_as_the_frontend_needs_them(client, repository):
    conversation = seed(repository)
    body = client.get(f"/api/v1/conversations/{conversation.id}", headers=ALICE).json()
    user, assistant = body["messages"]
    assert (user["role"], user["content"], user["sources"]) == ("user", "What makes ATP?", [])
    assert assistant["content"] == "Mitochondria [1]."
    assert assistant["sources"] == [
        {"number": 1, "documentId": "bio", "documentName": "bio.pdf", "pageStart": 11, "pageEnd": 11,
         "text": "Mitochondria make ATP."},
    ]
    assert assistant["invalidCitations"] == [7]
    assert "modelUsed" not in assistant and "ownerId" not in body

def test_an_answer_stored_before_passages_were_kept_still_loads(client, repository):
    conversation = repository.create("alice", "bio", "What makes ATP?")
    old = Citation.model_validate(
        {"number": 1, "document_id": "bio", "document_name": "bio.pdf", "page_start": 11, "page_end": 11, "chunk_index": 15}
    )
    repository.add_message("alice", conversation.id, "assistant", "Mitochondria [1].",
                           AnswerDetails(model_used="fake", model_tier="free", source_references=[old]))
    body = client.get(f"/api/v1/conversations/{conversation.id}", headers=ALICE).json()
    assert body["messages"][0]["sources"][0]["text"] == ""

def test_another_users_conversation_is_404(client, repository):
    conversation = seed(repository)
    assert client.get(f"/api/v1/conversations/{conversation.id}", headers=BOB).status_code == 404
    assert client.get("/api/v1/conversations", headers=BOB).json() == []


def test_conversations_need_a_token(client):
    assert client.get("/api/v1/conversations").status_code == 401

def test_delete_returns_204_and_only_the_owner_can_delete(client, repository):
    conversation = seed(repository)
    url = f"/api/v1/conversations/{conversation.id}"
    assert client.delete(url, headers=BOB).status_code == 404
    assert client.delete(url, headers=ALICE).status_code == 204
    assert client.get(url, headers=ALICE).status_code == 404