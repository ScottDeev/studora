"""Turn text into vectors with an open embedding model from Hugging Face."""
from sentence_transformers import SentenceTransformer

from app.core.config import get_settings

BATCH_SIZE = 32     # chunks embedded per forward pass of the model


class Embedder:
    """Embeds documents and queries with the same model, so their vectors can be compared."""

    def __init__(self, model_name: str | None = None, query_instruction: str | None = None):
        settings = get_settings()
        self.model_name = model_name or settings.embedding_model
        self.query_instruction = query_instruction if query_instruction is not None else settings.embedding_query_instruction
        self.model = SentenceTransformer(self.model_name)

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """Embed passages as they are, returning one unit-length vector per text."""
        vectors = self.model.encode(texts, batch_size=BATCH_SIZE, normalize_embeddings=True)
        return vectors.tolist()

    def embed_query(self, query: str) -> list[float]:
        """Embed a search query, with the model's query instruction in front."""
        vector = self.model.encode(self.query_instruction + query, normalize_embeddings=True)
        return vector.tolist()