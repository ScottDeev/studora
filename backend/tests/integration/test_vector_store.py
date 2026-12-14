import pytest

from app.rag.chunking import Chunk
from app.rag.vector_store import DocumentInfo, VectorStore

pytestmark = pytest.mark.integration

FAKE_MODEL = "fake-model"


def make_chunks(*texts: str) -> list[Chunk]:
    return [
        Chunk(text=text, chunk_index=index, page_start=1, page_end=1, token_count=1)
        for index, text in enumerate(texts)
    ]


def doc(owner: str, course: str, document: str) -> DocumentInfo:
    return DocumentInfo(owner_id=owner, course_id=course, document_id=document, document_name=f"{document}.pdf")


@pytest.fixture
def store(tmp_path):
    return VectorStore(path=tmp_path, collection_name="test")


def test_search_returns_most_similar_chunk_first(store):
    store.replace_document(
        doc("alice", "bio", "cells"), make_chunks("about x", "about y"), [[1, 0, 0], [0, 1, 0]], FAKE_MODEL
    )

    results = store.search([1, 0, 0], owner_id="alice", k=2)

    assert [result.text for result in results] == ["about x", "about y"]
    assert results[0].score == pytest.approx(1.0)


def test_search_never_returns_another_owners_chunks(store):
    store.replace_document(doc("alice", "bio", "a-doc"), make_chunks("alice text"), [[0, 1, 0]], FAKE_MODEL)
    store.replace_document(doc("bob", "bio", "b-doc"), make_chunks("bob text"), [[1, 0, 0]], FAKE_MODEL)

    results = store.search([1, 0, 0], owner_id="alice", k=5)

    assert [result.text for result in results] == ["alice text"]


def test_search_can_be_limited_to_one_course(store):
    store.replace_document(doc("alice", "bio", "bio-doc"), make_chunks("bio text"), [[1, 0, 0]], FAKE_MODEL)
    store.replace_document(doc("alice", "chem", "chem-doc"), make_chunks("chem text"), [[1, 0, 0]], FAKE_MODEL)

    results = store.search([1, 0, 0], owner_id="alice", course_id="chem", k=5)

    assert [result.text for result in results] == ["chem text"]


def test_reingesting_replaces_chunks_instead_of_duplicating(store):
    info = doc("alice", "bio", "cells")
    store.replace_document(info, make_chunks("one", "two", "three"), [[1, 0, 0], [0, 1, 0], [0, 0, 1]], FAKE_MODEL)

    store.replace_document(info, make_chunks("one", "two"), [[1, 0, 0], [0, 1, 0]], FAKE_MODEL)

    assert store.count("cells") == 2

def test_delete_document_removes_only_that_owners_document(store):
    store.replace_document(doc("alice", "bio", "cells"), make_chunks("a", "b"), [[1, 0, 0], [0, 1, 0]], FAKE_MODEL)
    store.replace_document(doc("alice", "bio", "genes"), make_chunks("c"), [[0, 0, 1]], FAKE_MODEL)

    store.delete_document("bob", "cells")       # not Bob's: nothing happens
    assert store.count("cells") == 2

    store.delete_document("alice", "cells")
    assert (store.count("cells"), store.count("genes")) == (0, 1)

def test_passages_lists_a_course_in_reading_order_for_its_owner_only(store):
    store.replace_document(doc("alice", "bio", "cells"), make_chunks("c0", "c1", "c2"), [[1, 0, 0]] * 3, FAKE_MODEL)
    store.replace_document(doc("alice", "bio", "atoms"), make_chunks("a0"), [[0, 1, 0]], FAKE_MODEL)
    store.replace_document(doc("alice", "chem", "acids"), make_chunks("other course"), [[0, 0, 1]], FAKE_MODEL)
    store.replace_document(doc("bob", "bio", "bobs"), make_chunks("bob's"), [[0, 0, 1]], FAKE_MODEL)

    passages = store.passages("alice", "bio")

    assert [(p.document_id, p.chunk_index, p.text) for p in passages] == [
        ("atoms", 0, "a0"), ("cells", 0, "c0"), ("cells", 1, "c1"), ("cells", 2, "c2"),
    ]
    assert passages[0].document_name == "atoms.pdf"


def test_passages_can_be_limited_to_some_documents(store):
    store.replace_document(doc("alice", "bio", "cells"), make_chunks("c0"), [[1, 0, 0]], FAKE_MODEL)
    store.replace_document(doc("alice", "bio", "atoms"), make_chunks("a0"), [[0, 1, 0]], FAKE_MODEL)

    assert [p.text for p in store.passages("alice", "bio", document_ids=["cells"])] == ["c0"]
    assert store.passages("alice", "empty-course") == []

def test_summary_of_an_empty_index_is_empty(store):
    assert store.summary() == {}


def test_summary_counts_each_documents_chunks_and_the_models_that_embedded_them(store):
    store.replace_document(doc("alice", "bio", "cells"), make_chunks("a", "b"), [[1, 0, 0], [0, 1, 0]], FAKE_MODEL)
    store.replace_document(doc("bob", "chem", "acids"), make_chunks("c"), [[0, 0, 1]], "other-model")

    summary = store.summary()

    assert summary["cells"].owner_id == "alice" and summary["cells"].chunk_count == 2
    assert summary["cells"].embedding_models == {FAKE_MODEL}
    assert summary["acids"].embedding_models == {"other-model"}
