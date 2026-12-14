import pytest

from app.repositories.documents import InMemoryDocumentRepository, new_document
from app.services.documents import PROCESSING_FAILED, process_document, remove_document
from app.storage import LocalFileStorage
from tests.fakes import SENTENCE, FakeEmbedder, FakeStore, pdf_bytes


class Setup:
    def __init__(self, tmp_path):
        self.documents = InMemoryDocumentRepository()
        self.storage = LocalFileStorage(tmp_path)
        self.store = FakeStore()

    def upload(self, data: bytes, name="cells.pdf"):
        document = new_document("alice", "bio", "d1", name, len(data))
        self.storage.save(document.storage_path, data)
        return self.documents.add(document)

    def process(self, document, max_pages=300):
        return process_document(
            document, documents=self.documents, storage=self.storage, embedder=FakeEmbedder(),
            store=self.store, count_tokens=lambda text: len(text.split()), max_pages=max_pages,
        )


@pytest.fixture
def setup(tmp_path):
    return Setup(tmp_path)


def test_a_text_pdf_is_indexed_and_marked_completed(setup):
    document = setup.upload(pdf_bytes([SENTENCE * 5, SENTENCE * 5]))

    result = setup.process(document)

    assert result.processing_status == "completed"
    assert (result.page_count, result.embedding_model, result.error) == (2, "fake-embedder", None)
    assert result.chunk_count == len(setup.store.chunks[("alice", "d1")]) > 0
    assert setup.documents.get("alice", "d1") == result
    assert result.updated_at > document.updated_at


def test_a_scanned_pdf_fails_with_a_message_the_student_can_read(setup):
    document = setup.upload(pdf_bytes(["", ""]), name="scan.pdf")

    result = setup.process(document)

    assert result.processing_status == "failed"
    assert result.error.startswith("scan.pdf has too little extractable text")
    assert setup.store.chunks == {}


def test_a_pdf_over_the_page_limit_fails_before_anything_is_stored(setup):
    document = setup.upload(pdf_bytes([SENTENCE] * 3))

    result = setup.process(document, max_pages=2)

    assert (result.processing_status, result.error) == ("failed", "cells.pdf has 3 pages; the limit is 2")
    assert setup.store.chunks == {}


def test_unexpected_errors_are_logged_and_shown_as_a_generic_message(setup, caplog):
    document = setup.upload(pdf_bytes([SENTENCE * 5]))
    setup.storage.delete(document.storage_path)     # the file has gone missing

    result = setup.process(document)

    assert (result.processing_status, result.error) == ("failed", PROCESSING_FAILED)
    assert "Processing document d1 failed" in caplog.text


def test_a_document_deleted_before_processing_is_skipped(setup):
    document = setup.upload(pdf_bytes([SENTENCE * 5]))
    setup.documents.delete("alice", "d1")

    assert setup.process(document) is None
    assert setup.store.chunks == {}


def test_a_document_deleted_while_indexing_loses_its_chunks(setup):
    document = setup.upload(pdf_bytes([SENTENCE * 5]))
    replace = setup.store.replace_document

    def delete_midway(info, chunks, vectors, model):
        replace(info, chunks, vectors, model)
        setup.documents.delete("alice", "d1")       # the student deletes it while embedding runs

    setup.store.replace_document = delete_midway

    assert setup.process(document) is None
    assert setup.store.chunks == {}
    assert setup.documents.get("alice", "d1") is None


def test_remove_deletes_the_record_the_file_and_the_chunks(setup):
    document = setup.upload(pdf_bytes([SENTENCE * 5]))
    setup.process(document)

    remove_document(document, documents=setup.documents, storage=setup.storage, store=setup.store)

    assert setup.documents.get("alice", "d1") is None
    assert setup.store.chunks == {}
    with pytest.raises(FileNotFoundError):
        setup.storage.read(document.storage_path)

def test_resume_processes_again_what_a_restart_cut_off_and_leaves_the_rest(setup):
    from app.repositories.documents import new_document
    from app.services.documents import resume_unfinished

    cut_off = setup.upload(pdf_bytes([SENTENCE] * 3))
    setup.documents.update(cut_off.model_copy(update={"processing_status": "processing"}))
    lost = new_document("bob", "chem", "d2", "gone.pdf", 10)          # its file never reached storage
    setup.documents.add(lost)
    done = new_document("alice", "bio", "d3", "done.pdf", 10).model_copy(update={"processing_status": "completed"})
    setup.documents.add(done)

    resumed = resume_unfinished(documents=setup.documents, storage=setup.storage, embedder=FakeEmbedder(),
                                store=setup.store, count_tokens=lambda text: len(text.split()), max_pages=300)

    assert resumed == 2
    assert setup.documents.get("alice", cut_off.id).processing_status == "completed"
    assert setup.documents.get("bob", lost.id).processing_status == "failed"
    assert setup.documents.get("bob", lost.id).error == PROCESSING_FAILED
    assert setup.documents.get("alice", done.id) == done                # untouched
    assert setup.documents.unfinished() == []
