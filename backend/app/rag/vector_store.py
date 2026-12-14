"""Store and search chunk embeddings in ChromaDB, always scoped to one owner."""
from collections.abc import Callable
from pathlib import Path

import chromadb
from chromadb.config import Settings as ChromaSettings
from pydantic import BaseModel

from app.core.config import get_settings
from app.rag.chunking import Chunk


class DocumentInfo(BaseModel):
    """Who a document belongs to and what it's called. Stored on every one of its chunks."""

    owner_id: str
    course_id: str
    document_id: str
    document_name: str


class Passage(BaseModel):
    """One stored chunk: its text and where it sits in its document, which is what citing needs."""

    text: str
    document_id: str
    document_name: str
    page_start: int
    page_end: int
    chunk_index: int


class SearchResult(Passage):
    """A passage returned by a search, with how closely it matched (cosine similarity)."""

    score: float

class IndexedDocument(BaseModel):
    """What the index holds for one document: whose it is, how many chunks, and which models embedded them."""

    owner_id: str
    chunk_count: int
    embedding_models: set[str]


Retriever = Callable[[str, int], list[SearchResult]]   # (question, k) -> ranked results, already owner-scoped

class VectorStore:
    """A ChromaDB collection holding every user's chunks, searched with an owner filter."""

    def __init__(self, path: Path | None = None, collection_name: str | None = None):
        settings = get_settings()
        client = chromadb.PersistentClient(
            path=str(path or settings.chroma_path),
            settings=ChromaSettings(anonymized_telemetry=False),
        )
        self.collection = client.get_or_create_collection(
            name=collection_name or settings.chroma_collection,
            embedding_function=None,
            configuration={"hnsw": {"space": "cosine"}},
        )

    def replace_document(
        self, info: DocumentInfo, chunks: list[Chunk], vectors: list[list[float]], embedding_model: str
    ) -> None:
        """Index a document's chunks, first removing any it already has, so re-running is safe."""
        self.delete_document(info.owner_id, info.document_id)
        if not chunks:
            return
        self.collection.add(
            ids=[f"{info.document_id}:{chunk.chunk_index}" for chunk in chunks],
            embeddings=vectors,
            documents=[chunk.text for chunk in chunks],
            metadatas=[
                {
                    **info.model_dump(),
                    "page_start": chunk.page_start,
                    "page_end": chunk.page_end,
                    "chunk_index": chunk.chunk_index,
                    "embedding_model": embedding_model,
                }
                for chunk in chunks
            ],
        )

    def delete_document(self, owner_id: str, document_id: str) -> None:
        """Remove every chunk of one of this owner's documents. Does nothing if it has none."""
        self.collection.delete(where={"$and": [{"owner_id": owner_id}, {"document_id": document_id}]})
    
    def search(
        self, query_vector: list[float], owner_id: str, course_id: str | None = None, k: int | None = None
    ) -> list[SearchResult]:
        """Return the k chunks most similar to the query, from this owner's documents only."""
        filters = [{"owner_id": owner_id}]
        if course_id:
            filters.append({"course_id": course_id})
        where = filters[0] if len(filters) == 1 else {"$and": filters}

        result = self.collection.query(
            query_embeddings=[query_vector],
            n_results=k or get_settings().retrieval_top_k,
            where=where,
        )
        return [
            SearchResult(text=text, score=1 - distance, **metadata)
            for text, metadata, distance in zip(
                result["documents"][0], result["metadatas"][0], result["distances"][0]
            )
        ]

    def count(self, document_id: str) -> int:
        """How many chunks are stored for a document."""
        return len(self.collection.get(where={"document_id": document_id}, include=[])["ids"])

    def summary(self) -> dict[str, IndexedDocument]:
        """Every indexed document, by id. Reads all chunk metadata (no vectors or text): for admin checks only."""
        found: dict[str, IndexedDocument] = {}
        for metadata in self.collection.get(include=["metadatas"])["metadatas"]:
            entry = found.setdefault(metadata["document_id"], IndexedDocument(
                owner_id=metadata["owner_id"], chunk_count=0, embedding_models=set()))
            entry.chunk_count += 1
            entry.embedding_models.add(metadata["embedding_model"])
        return found

    def passages(self, owner_id: str, course_id: str, document_ids: list[str] | None = None) -> list[Passage]:
        """Every passage of one owner's course (or of some of its documents), in reading order per document."""
        filters: list[dict] = [{"owner_id": owner_id}, {"course_id": course_id}]
        if document_ids:
            filters.append({"document_id": {"$in": document_ids}})
        result = self.collection.get(where={"$and": filters}, include=["documents", "metadatas"])
        passages = [Passage(text=text, **metadata) for text, metadata in zip(result["documents"], result["metadatas"])]
        return sorted(passages, key=lambda passage: (passage.document_id, passage.chunk_index))