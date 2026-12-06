"""Search one owner's documents: embed the question, then query only that owner's chunks."""
from app.rag.embeddings import Embedder
from app.rag.vector_store import Retriever, VectorStore


class DocumentSearch:
    """Holds the embedding model and the vector store, which are slow to load, so one instance serves every request."""

    def __init__(self, embedder: Embedder | None = None, store: VectorStore | None = None):
        self.embedder = embedder or Embedder()
        self.store = store or VectorStore()

    def retriever(self, owner_id: str, course_id: str | None = None) -> Retriever:
        """A retriever that can only see this owner's documents, optionally narrowed to one course."""
        def retrieve(question: str, k: int):
            return self.store.search(self.embedder.embed_query(question), owner_id=owner_id, course_id=course_id, k=k)

        return retrieve