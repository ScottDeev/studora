"""Rebuilding the index against a real Chroma store, real files and in-memory records; only embedding is faked."""
import pytest

from app.rag.vector_store import VectorStore
from app.repositories.documents import InMemoryDocumentRepository, new_document
from app.services.documents import PROCESSING_FAILED, process_document
from app.services.index_rebuild import plan_rebuild, rebuild
from app.storage import LocalFileStorage
from tests.fakes import SENTENCE, FakeEmbedder, pdf_bytes

pytestmark = pytest.mark.integration

MODEL = FakeEmbedder.model_name


class Course:
    """Two indexed documents, as the app leaves them after normal uploads."""

    def __init__(self, tmp_path):
        self.documents = InMemoryDocumentRepository()
        self.storage = LocalFileStorage(tmp_path / "files")
        self.store = VectorStore(path=tmp_path / "index", collection_name="test")
        self.cells = self.upload("d1", "alice")
        self.acids = self.upload("d2", "bob")

    def upload(self, document_id, owner_id, status=None):
        data = pdf_bytes([SENTENCE * 40, SENTENCE * 40])
        document = new_document(owner_id, "bio", document_id, f"{document_id}.pdf", len(data))
        self.storage.save(document.storage_path, data)
        self.documents.add(document)
        if status:                                   # left unprocessed, as a crash would leave it
            return self.documents.update(document.model_copy(update={"processing_status": status})) and document
        return process_document(document, **self.parts())

    def parts(self):
        return dict(documents=self.documents, storage=self.storage, embedder=FakeEmbedder(), store=self.store,
                    count_tokens=lambda text: len(text.split()), max_pages=300)

    def plan(self, everything=False):
        return plan_rebuild(self.documents, self.store, MODEL, everything=everything)

    def stale(self, everything=False):
        return {stale.document.id: stale.reason for stale in self.plan(everything).stale}


@pytest.fixture
def course(tmp_path):
    return Course(tmp_path)


def test_a_freshly_indexed_course_needs_nothing(course):
    plan = course.plan()
    assert plan.stale == [] and plan.orphans == [] and plan.up_to_date == 2


def test_finds_every_kind_of_stale_document_and_leaves_failed_ones_alone(course):
    course.store.delete_document("alice", "d1")                                   # index lost
    course.documents.update(course.acids.model_copy(update={"chunk_count": 99}))  # crash mid-indexing
    course.upload("d3", "alice", status="processing")                             # cut off by a restart
    course.upload("d4", "alice", status="failed")

    assert course.stale() == {
        "d1": "not in the index",
        "d2": f"the index has {course.acids.chunk_count} chunks, the record says 99",
        "d3": "processing never finished (was processing)",
    }
    assert course.plan().failed == 1


def test_a_document_embedded_with_another_model_is_stale(course):
    plan = plan_rebuild(course.documents, course.store, "new-model")
    assert {stale.reason for stale in plan.stale} == {f"embedded with {MODEL}, the current model is new-model"}


def test_everything_rebuilds_up_to_date_documents_too(course):
    assert course.stale(everything=True) == {"d1": "rebuilding everything", "d2": "rebuilding everything"}


def test_chunks_without_a_document_record_are_orphans(course):
    course.documents.delete("bob", "d2")                  # record gone, chunks left behind
    [orphan] = course.plan().orphans
    assert (orphan.owner_id, orphan.document_id, orphan.chunk_count) == ("bob", "d2", course.acids.chunk_count)


def test_rebuild_restores_the_index_and_a_second_check_finds_nothing(course):
    course.store.delete_document("alice", "d1")
    course.upload("d3", "alice", status="pending")
    course.documents.delete("bob", "d2")

    result = rebuild(course.plan(), **course.parts())

    assert (result.completed, result.failed, result.removed_orphans) == (2, [], 1)
    assert course.store.count("d1") == course.cells.chunk_count
    assert course.documents.get("alice", "d3").processing_status == "completed"
    assert course.store.count("d2") == 0
    plan = course.plan()
    assert plan.stale == [] and plan.orphans == [] and plan.up_to_date == 2


def test_a_document_whose_file_is_gone_fails_and_loses_its_old_chunks(course):
    course.storage.delete(course.cells.storage_path)

    result = rebuild(course.plan(everything=True), **course.parts())

    assert [document.id for document in result.failed] == ["d1"] and result.completed == 1
    assert course.documents.get("alice", "d1").error == PROCESSING_FAILED
    assert course.store.count("d1") == 0                  # search must not keep citing a document marked failed
    assert course.plan().failed == 1                      # and later checks leave it alone
