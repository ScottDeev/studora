"""Turn a PDF into searchable chunks: extract, chunk, embed, store."""
import logging
from pathlib import Path

from app.rag.chunking import TokenCounter, chunk_pages
from app.rag.embeddings import Embedder
from app.rag.extraction import extract_pages
from app.rag.vector_store import DocumentInfo, VectorStore

logger = logging.getLogger(__name__)


def ingest_document(
    path: Path, info: DocumentInfo, embedder: Embedder, store: VectorStore, count_tokens: TokenCounter
) -> int:
    """Index one PDF and return how many chunks were stored. Re-running replaces the previous chunks."""
    pages = extract_pages(path)
    chunks = chunk_pages(pages, count_tokens)
    vectors = embedder.embed_documents([chunk.text for chunk in chunks])
    store.replace_document(info, chunks, vectors, embedder.model_name)
    logger.info("Indexed %s: %d pages, %d chunks", info.document_name, len(pages), len(chunks))
    return len(chunks)