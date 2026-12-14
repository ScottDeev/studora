"""Rebuild the vector index from the stored PDFs and their records: after losing the index, a crash part-way
through indexing, or a change of embedding model (vectors from two models can't be compared).

The records and files are the source of truth; the index is derived from them and can always be made again.
`plan_rebuild` only compares the two and changes nothing, so it can be shown first; `rebuild` carries the plan out.
"""
import logging
from dataclasses import dataclass, field

from app.rag.chunking import TokenCounter
from app.rag.embeddings import Embedder
from app.rag.vector_store import VectorStore
from app.repositories.documents import UNFINISHED, Document, DocumentRepository
from app.services.documents import process_document
from app.storage import FileStorage

logger = logging.getLogger(__name__)


@dataclass
class Stale:
    document: Document
    reason: str


@dataclass
class Orphan:
    """Chunks whose document has no record: it was deleted while the index was unreachable, or mid-indexing."""

    owner_id: str
    document_id: str
    chunk_count: int


@dataclass
class RebuildPlan:
    stale: list[Stale] = field(default_factory=list)
    orphans: list[Orphan] = field(default_factory=list)
    up_to_date: int = 0
    failed: int = 0          # failed documents are left alone: their file couldn't be read the first time


def why_stale(document: Document, indexed, embedding_model: str) -> str | None:
    """Why this document needs indexing again, or None if its chunks match its record and the current model."""
    if document.processing_status in UNFINISHED:
        return f"processing never finished (was {document.processing_status})"
    if indexed is None:
        return "not in the index"
    if indexed.chunk_count != document.chunk_count:
        return f"the index has {indexed.chunk_count} chunks, the record says {document.chunk_count}"
    if indexed.embedding_models != {embedding_model}:
        return f"embedded with {', '.join(sorted(indexed.embedding_models))}, the current model is {embedding_model}"
    return None


def plan_rebuild(documents: DocumentRepository, store: VectorStore, embedding_model: str,
                 everything: bool = False) -> RebuildPlan:
    """Compare every record with the index. With `everything`, every readable document is indexed again."""
    indexed = store.summary()
    plan = RebuildPlan()
    records = documents.every()
    for document in records:
        if document.processing_status == "failed":
            plan.failed += 1
            continue
        reason = why_stale(document, indexed.get(document.id), embedding_model)
        if reason is None and everything:
            reason = "rebuilding everything"
        if reason is None:
            plan.up_to_date += 1
        else:
            plan.stale.append(Stale(document, reason))
    known = {document.id for document in records}
    plan.orphans = [Orphan(entry.owner_id, document_id, entry.chunk_count)
                    for document_id, entry in sorted(indexed.items()) if document_id not in known]
    return plan


@dataclass
class RebuildResult:
    completed: int = 0
    failed: list[Document] = field(default_factory=list)
    removed_orphans: int = 0


def rebuild(plan: RebuildPlan, *, documents: DocumentRepository, storage: FileStorage, embedder: Embedder,
            store: VectorStore, count_tokens: TokenCounter, max_pages: int) -> RebuildResult:
    """Remove orphaned chunks, then index each stale document again from its stored file, recording the outcome.

    Indexing replaces a document's chunks, so a run that stops part-way can simply be run again.
    """
    result = RebuildResult()
    for orphan in plan.orphans:
        store.delete_document(orphan.owner_id, orphan.document_id)
        result.removed_orphans += 1
    for stale in plan.stale:
        logger.info("Indexing document %s again: %s", stale.document.id, stale.reason)
        outcome = process_document(stale.document, documents=documents, storage=storage, embedder=embedder,
                                   store=store, count_tokens=count_tokens, max_pages=max_pages)
        if outcome is None:
            continue                                  # deleted meanwhile
        if outcome.processing_status == "completed":
            result.completed += 1
        else:
            store.delete_document(outcome.owner_id, outcome.id)   # a failed document has no chunks, not old ones
            result.failed.append(outcome)
    return result
