"""Turn a PDF into searchable chunks: extract, chunk, embed, store."""
import logging
from pathlib import Path

from pydantic import BaseModel

from app.rag.chunking import TokenCounter, chunk_pages
from app.rag.embeddings import Embedder
from app.rag.extraction import ExtractionReport, extract_document
from app.rag.vector_store import DocumentInfo, VectorStore

logger = logging.getLogger(__name__)


class IngestionReport(BaseModel):
    """What ingesting one document produced. The API will store it with the document's metadata."""

    document_id: str
    extraction: ExtractionReport
    chunk_count: int
    embedding_model: str


def ingest_document(
    path: Path, info: DocumentInfo, embedder: Embedder, store: VectorStore, count_tokens: TokenCounter
) -> IngestionReport:
    """Index one PDF and report what happened. Re-running replaces the previous chunks."""
    extracted = extract_document(path)
    chunks = chunk_pages(extracted.pages, count_tokens)
    vectors = embedder.embed_documents([chunk.text for chunk in chunks])
    store.replace_document(info, chunks, vectors, embedder.model_name)

    logger.info("Indexed %s: %d pages, %d chunks", info.document_name, extracted.report.page_count, len(chunks))
    for warning in extracted.report.warnings:
        logger.warning("%s: %s", info.document_name, warning)
    return IngestionReport(
        document_id=info.document_id,
        extraction=extracted.report,
        chunk_count=len(chunks),
        embedding_model=embedder.model_name,
    )