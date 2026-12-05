import math

import pytest

from app.rag.embeddings import Embedder

pytestmark = pytest.mark.integration

MITOCHONDRIA = "Mitochondria produce most of the cell's ATP through cellular respiration."
RIBOSOMES = "Ribosomes are the cellular structures that carry out protein synthesis."


def dot(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b))


@pytest.fixture(scope="module")
def embedder():
    return Embedder()


def test_document_vectors_have_model_dimensions_and_unit_length(embedder):
    vectors = embedder.embed_documents([MITOCHONDRIA, RIBOSOMES])

    assert len(vectors) == 2
    assert all(len(vector) == 384 for vector in vectors)
    assert all(math.isclose(math.hypot(*vector), 1.0, rel_tol=1e-3) for vector in vectors)


def test_query_is_closest_to_the_relevant_passage(embedder):
    mitochondria, ribosomes = embedder.embed_documents([MITOCHONDRIA, RIBOSOMES])

    query = embedder.embed_query("Which organelle makes ATP?")

    assert dot(query, mitochondria) > dot(query, ribosomes)