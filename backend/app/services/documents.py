"""Document work that spans storage, the record and the vector store: processing an upload, and removing it."""
import logging
import tempfile
from datetime import UTC, datetime
from pathlib import Path

from app.rag.chunking import TokenCounter
from app.rag.embeddings import Embedder
from app.rag.extraction import ExtractionError
from app.rag.ingestion import ingest_document
from app.rag.vector_store import DocumentInfo, VectorStore
from app.repositories.documents import Document, DocumentRepository
from app.storage import FileStorage

logger = logging.getLogger(__name__)

PROCESSING_FAILED = "Processing failed. Try uploading the file again."


def with_status(document: Document, **changes) -> Document:
    """A copy of the record with new field values and a fresh updated_at."""
    return document.model_copy(update={**changes, "updated_at": datetime.now(UTC)})


def process_document(
    document: Document,
    *,
    documents: DocumentRepository,
    storage: FileStorage,
    embedder: Embedder,
    store: VectorStore,
    count_tokens: TokenCounter,
    max_pages: int,
) -> Document | None:
    """Index an uploaded PDF and record the outcome: completed, or failed with a message the student can read.

    Runs after the upload has answered, so it never raises. Returns None if the document was deleted meanwhile.
    """
    processing = with_status(document, processing_status="processing")
    if not documents.update(processing):
        return None
    info = DocumentInfo(owner_id=document.owner_id, course_id=document.course_id,
                        document_id=document.id, document_name=document.file_name)
    try:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / document.file_name     # the student's name, so error messages make sense to them
            path.write_bytes(storage.read(document.storage_path))
            report = ingest_document(path, info, embedder, store, count_tokens, max_pages)
    except ExtractionError as error:
        result = with_status(processing, processing_status="failed", error=str(error))
    except Exception:
        logger.exception("Processing document %s failed", document.id)
        result = with_status(processing, processing_status="failed", error=PROCESSING_FAILED)
    else:
        result = with_status(processing, processing_status="completed", page_count=report.extraction.page_count,
                             chunk_count=report.chunk_count, embedding_model=report.embedding_model)

    if not documents.update(result):
        store.delete_document(document.owner_id, document.id)    # deleted while we indexed it: drop its chunks
        return None
    return result


def remove_document(document: Document, *, documents: DocumentRepository, storage: FileStorage,
                    store: VectorStore) -> None:
    """Delete the record first, so the document disappears at once, then its file and its chunks."""
    documents.delete(document.owner_id, document.id)
    storage.delete(document.storage_path)
    store.delete_document(document.owner_id, document.id)