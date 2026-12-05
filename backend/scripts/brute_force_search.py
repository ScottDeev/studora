"""Search one PDF by comparing a question's vector with every chunk's vector (no database)."""
import sys
from pathlib import Path

from app.rag.chunking import chunk_pages, embedding_token_counter
from app.rag.embeddings import Embedder
from app.rag.extraction import extract_pages

TOP_K = 3


def dot(a: list[float], b: list[float]) -> float:
    """Dot product; for unit-length vectors this equals cosine similarity."""
    return sum(x * y for x, y in zip(a, b))


if __name__ == "__main__":
    pdf_path, question = Path(sys.argv[1]), sys.argv[2]
    chunks = chunk_pages(extract_pages(pdf_path), embedding_token_counter())
    embedder = Embedder()
    chunk_vectors = embedder.embed_documents([chunk.text for chunk in chunks])
    query_vector = embedder.embed_query(question)

    scored = [(dot(query_vector, vector), chunk) for vector, chunk in zip(chunk_vectors, chunks)]
    scored.sort(key=lambda pair: pair[0], reverse=True)
    for score, chunk in scored[:TOP_K]:
        print(f"{score:.3f}  pages {chunk.page_start}-{chunk.page_end}  {repr(chunk.text[:120])}")