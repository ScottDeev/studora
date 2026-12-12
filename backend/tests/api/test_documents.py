import pytest
from fastapi.testclient import TestClient

from app.api.dependencies import get_course_repository, get_document_repository, get_file_storage, get_embedder, get_vector_store, get_token_counter
from app.core.config import get_settings
from app.main import create_app
from app.repositories.courses import InMemoryCourseRepository
from app.repositories.documents import InMemoryDocumentRepository
from app.storage import LocalFileStorage
from tests.fakes import SENTENCE, FakeEmbedder, FakeStore, pdf_bytes

ALICE = {"Authorization": "Bearer dev:alice"}
BOB = {"Authorization": "Bearer dev:bob"}
PDF = b"%PDF-1.7\n fake pdf body"


class Setup:
    """A fresh app with its own stores, a course for Alice, and file storage in a temporary folder."""

    def __init__(self, tmp_path):
        self.courses = InMemoryCourseRepository()
        self.documents = InMemoryDocumentRepository()
        self.storage = LocalFileStorage(tmp_path)
        self.store = FakeStore()
        self.course = self.courses.create("alice", "Biology")
        app = create_app()
        app.dependency_overrides[get_course_repository] = lambda: self.courses
        app.dependency_overrides[get_document_repository] = lambda: self.documents
        app.dependency_overrides[get_file_storage] = lambda: self.storage
        app.dependency_overrides[get_embedder] = FakeEmbedder
        app.dependency_overrides[get_vector_store] = lambda: self.store
        app.dependency_overrides[get_token_counter] = lambda: lambda text: len(text.split())
        self.client = TestClient(app)

    def upload(self, data=PDF, name="lecture 1.pdf", course_id=None, headers=ALICE):
        return self.client.post(
            "/api/v1/documents", headers=headers,
            data={"courseId": course_id or self.course.id},
            files={"file": (name, data, "application/pdf")},
        )


@pytest.fixture
def setup(tmp_path):
    return Setup(tmp_path)


def test_upload_stores_the_file_and_returns_a_pending_document(setup):
    response = setup.upload()
    assert response.status_code == 202
    body = response.json()
    assert (body["fileName"], body["fileSize"], body["processingStatus"]) == ("lecture 1.pdf", len(PDF), "pending")
    assert "storagePath" not in body and "ownerId" not in body
    stored = setup.documents.get("alice", body["id"])
    assert stored.storage_path == f"users/alice/documents/{body['id']}.pdf"
    assert setup.storage.read(stored.storage_path) == PDF

def test_a_text_pdf_is_processed_after_the_upload_answers(setup):
    # TestClient runs background tasks before returning, so the result is ready to read.
    document_id = setup.upload(data=pdf_bytes([SENTENCE * 5, SENTENCE * 5])).json()["id"]

    body = setup.client.get(f"/api/v1/documents/{document_id}", headers=ALICE).json()

    assert (body["processingStatus"], body["pageCount"], body["error"]) == ("completed", 2, None)
    assert body["chunkCount"] == len(setup.store.chunks[("alice", document_id)])


def test_a_broken_pdf_shows_failed_with_the_reason(setup):
    document_id = setup.upload(data=PDF).json()["id"]

    body = setup.client.get(f"/api/v1/documents/{document_id}", headers=ALICE).json()

    assert (body["processingStatus"], body["error"]) == ("failed", "lecture 1.pdf is not a valid PDF")

def test_the_client_file_name_is_only_for_display(setup):
    body = setup.upload(name="../../etc/passwd.pdf").json()
    assert body["fileName"] == "passwd.pdf"
    assert setup.documents.get("alice", body["id"]).storage_path.startswith("users/alice/documents/")


def test_a_file_that_isnt_a_pdf_is_rejected_whatever_its_name(setup):
    response = setup.upload(data=b"MZ\x90 not a pdf", name="virus.pdf")
    assert response.status_code == 415
    assert setup.documents.for_owner("alice") == []


def test_a_file_over_the_size_limit_is_rejected(setup, monkeypatch):
    monkeypatch.setenv("MAX_UPLOAD_MB", "1")
    get_settings.cache_clear()                      # the settings were already read when the app was built
    response = setup.upload(data=PDF + b"x" * (1024 * 1024))
    assert response.status_code == 413
    assert setup.documents.for_owner("alice") == []


def test_you_can_only_upload_into_your_own_course(setup):
    assert setup.upload(headers=BOB).status_code == 404
    assert setup.upload(course_id="no-such-course").status_code == 404


def test_listing_filters_by_course_and_hides_other_users_documents(setup):
    document_id = setup.upload().json()["id"]
    other = setup.courses.create("alice", "Chemistry")
    setup.upload(course_id=other.id)
    listed = setup.client.get("/api/v1/documents", headers=ALICE, params={"courseId": setup.course.id}).json()
    assert [item["id"] for item in listed] == [document_id]
    assert setup.client.get("/api/v1/documents", headers=BOB).json() == []
    assert setup.client.get(f"/api/v1/documents/{document_id}", headers=BOB).status_code == 404


def test_delete_removes_the_record_the_file_and_the_chunks(setup):
    document_id = setup.upload(data=pdf_bytes([SENTENCE * 5])).json()["id"]
    assert ("alice", document_id) in setup.store.chunks
    path = setup.documents.get("alice", document_id).storage_path
    assert setup.client.delete(f"/api/v1/documents/{document_id}", headers=BOB).status_code == 404
    assert setup.client.delete(f"/api/v1/documents/{document_id}", headers=ALICE).status_code == 204
    assert setup.client.get(f"/api/v1/documents/{document_id}", headers=ALICE).status_code == 404
    with pytest.raises(FileNotFoundError):
        setup.storage.read(path)
    assert setup.store.chunks == {}


def test_upload_needs_a_course_and_a_token(setup):
    no_course = setup.client.post("/api/v1/documents", headers=ALICE, files={"file": ("a.pdf", PDF, "application/pdf")})
    assert no_course.status_code == 422
    assert setup.client.get("/api/v1/documents").status_code == 401

def test_uploads_stop_at_the_daily_allowance_and_rejected_files_dont_count(setup, monkeypatch):
    monkeypatch.setenv("FREE_DAILY_UPLOADS", "1")
    get_settings.cache_clear()
    assert setup.upload(data=b"MZ\x90 not a pdf").status_code == 415      # rejected: costs nothing
    assert setup.upload().status_code == 202
    refused = setup.upload(name="lecture 2.pdf")
    assert refused.status_code == 429
    assert "today's uploads" in refused.json()["detail"]
    assert len(setup.documents.for_owner("alice")) == 1     # nothing stored for the refused upload
