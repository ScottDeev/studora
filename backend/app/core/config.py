"""Application settings, read from environment variables and backend/.env."""
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Every setting has a default for local development; environment variables override them."""

    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", extra="ignore")

    embedding_model: str = "BAAI/bge-small-en-v1.5"
    embedding_query_instruction: str = "Represent this sentence for searching relevant passages: "
    chroma_path: Path = BACKEND_DIR / "chroma_db"
    chroma_collection: str = "studora_documents"
    retrieval_top_k: int = 5


@lru_cache
def get_settings() -> Settings:
    """Load the settings once and reuse them."""
    return Settings()