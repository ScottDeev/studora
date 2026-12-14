import pytest

from app.repositories.documents import FirestoreDocumentRepository, InMemoryDocumentRepository, new_document


@pytest.fixture(params=["memory", pytest.param("firestore", marks=pytest.mark.integration)])
def repository(request):
    """Every test runs against both implementations: they must behave the same."""
    if request.param == "memory":
        return InMemoryDocumentRepository()
    return FirestoreDocumentRepository(request.getfixturevalue("firestore_client"))


def add(repository, owner_id="alice", course_id="bio", document_id="d1"):
    return repository.add(new_document(owner_id, course_id, document_id, "cells.pdf", 1024))


def test_an_added_document_can_be_read_back_by_its_owner_only(repository):
    document = add(repository)
    assert repository.get("alice", "d1") == document
    assert repository.get("bob", "d1") is None
    assert repository.get("alice", "no-such-document") is None


def test_listing_filters_by_owner_and_course(repository):
    biology = add(repository, document_id="d1")
    chemistry = add(repository, course_id="chem", document_id="d2")
    add(repository, owner_id="bob", document_id="d3")
    assert repository.for_owner("alice", "bio") == [biology]
    assert {document.id for document in repository.for_owner("alice")} == {biology.id, chemistry.id}


def test_update_saves_the_new_status(repository):
    document = add(repository)
    completed = document.model_copy(update={"processing_status": "completed", "page_count": 32, "chunk_count": 47})
    assert repository.update(completed) is True
    assert repository.get("alice", "d1") == completed


def test_update_does_not_bring_back_a_deleted_document(repository):
    document = add(repository)
    assert repository.delete("alice", "d1") is True
    assert repository.update(document.model_copy(update={"processing_status": "completed"})) is False
    assert repository.get("alice", "d1") is None


def test_only_the_owner_can_update_or_delete(repository):
    document = add(repository)
    assert repository.update(document.model_copy(update={"owner_id": "bob"})) is False
    assert repository.delete("bob", "d1") is False
    assert repository.get("alice", "d1") == document


@pytest.mark.integration
def test_an_update_racing_a_delete_reports_the_document_gone(firestore_client):
    repository = FirestoreDocumentRepository(firestore_client)
    document = add(repository)
    repository.documents.document("d1").delete()
    repository.get = lambda owner_id, document_id: document    # the ownership check ran just before the delete

    assert repository.update(document.model_copy(update={"processing_status": "completed"})) is False
    assert not repository.documents.document("d1").get().exists

def test_unfinished_lists_pending_and_processing_documents_of_every_owner(repository):
    pending = add(repository, document_id="d1")
    processing = repository.add(new_document("bob", "chem", "d2", "acids.pdf", 10)
                                .model_copy(update={"processing_status": "processing"}))
    for document_id, status in (("d3", "completed"), ("d4", "failed")):
        repository.add(new_document("alice", "bio", document_id, "x.pdf", 1)
                       .model_copy(update={"processing_status": status}))

    assert [document.id for document in repository.unfinished()] == [pending.id, processing.id]   # oldest first


def test_every_lists_all_owners_documents_whatever_their_status(repository):
    first = add(repository, document_id="d1")
    second = repository.add(new_document("bob", "chem", "d2", "acids.pdf", 10)
                            .model_copy(update={"processing_status": "failed"}))
    assert [document.id for document in repository.every()] == [first.id, second.id]   # oldest first
