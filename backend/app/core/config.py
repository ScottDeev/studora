"""Application settings, read from environment variables and backend/.env."""
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import SecretStr
BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Every setting has a default for local development; environment variables override them."""
    environment: Literal["development", "test", "production"] = "development"
    frontend_url: str = "http://localhost:3000"
    auth_mode: Literal["dev", "firebase"] = "dev"
    # An empty value means "not set": GROQ_API_KEY= in .env, or LLM_INPUT_PRICE_PER_MILLION= on the command line
    # to switch a price off for one run.
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", extra="ignore", env_parse_none_str="")
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    embedding_query_instruction: str = "Represent this sentence for searching relevant passages: "
    chroma_path: Path = BACKEND_DIR / "chroma_db"
    chroma_collection: str = "studora_documents"
    retrieval_top_k: int = 5
    min_relevance_score: float = 0.5   # below this top score, the sources are withheld from the model (see EXPERIMENTS.md)
    llm_model: str = "ollama_chat/llama3.2:1b"
    llm_temperature: float = 0.1
    llm_max_tokens: int = 700
    llm_timeout_seconds: float = 60.0
    llm_reasoning_effort: str | None = None   # "low", "medium" or "high" for reasoning models; None for others
    learning_max_tokens: int = 4000      # a quiz is far longer than a chat answer, and reasoning counts too
    premium_llm_model: str | None = None              # premium users' model; unset: they get the free model too
    premium_llm_reasoning_effort: str | None = None   # only for reasoning models
    premium_llm_input_price_per_million: float | None = None    # USD, from the provider's pricing page
    premium_llm_output_price_per_million: float | None = None
    # Daily allowances per UTC day (PRD 4.1-4.2: defined limits for free users, higher ones for premium)
    free_daily_questions: int = 30
    free_daily_study_sets: int = 10      # outlines, quizzes and flashcard decks together
    free_daily_uploads: int = 10
    premium_daily_questions: int = 300
    premium_daily_study_sets: int = 100
    premium_daily_uploads: int = 50
    requests_per_minute: int = 120          # per user, any signed-in API request
    model_requests_per_minute: int = 10     # per user, requests that call a model: chat and study tools
    resume_unfinished_documents: bool = True   # at startup, process again uploads a restart cut off
    feedback_after_conversations: int = 3   # ask for feedback after this many chats (PRD §8), once per user
    llm_input_price_per_million: float | None = None    # USD per million prompt tokens, from the provider's pricing page
    llm_output_price_per_million: float | None = None   # USD per million completion tokens (reasoning included)
    judge_model: str = "groq/openai/gpt-oss-120b"   # a different, larger model than the one being judged
    judge_reasoning_effort: str | None = "medium"
    judge_max_tokens: int = 2000                    # reasoning plus one verdict per sentence
    upload_dir: Path = BACKEND_DIR / "data" / "uploads"   # local file storage until Firebase Storage
    max_upload_mb: int = 20
    max_pages: int = 300                 # longer PDFs fail before embedding, which is the slow part
    data_backend: Literal["memory", "firestore"] = "memory"   # memory: lost on restart; for tests and quick runs
    firebase_project_id: str | None = None
    firebase_credentials_path: Path | None = None   # service-account JSON, kept outside the repo
    firebase_web_api_key: SecretStr | None = None   # only for scripts/firebase_token.py; the server never uses it
    hf_token: SecretStr | None = None
    groq_api_key: SecretStr | None = None
    openai_api_key: SecretStr | None = None
    # Studora's own open-weight model on Modal (inference/serve.py), used with LLM_MODEL=hosted_vllm/<served name>
    inference_api_base: str | None = None       # the deployment's URL followed by /v1
    inference_api_key: SecretStr | None = None   # the key in the Modal secret "studora-inference"
    inference_timeout_seconds: float = 180.0     # slower than a hosted API: a long quiz at ~25 tokens/s takes a while
    # The free model's stand-in while our own server is asleep or failing (e.g. groq/openai/gpt-oss-20b).
    # Unset: no fallback, and a cold server makes free users wait for it.
    fallback_llm_model: str | None = None
    fallback_llm_reasoning_effort: str | None = None
    fallback_llm_input_price_per_million: float | None = None
    fallback_llm_output_price_per_million: float | None = None


@lru_cache
def get_settings() -> Settings:
    """Load the settings once and reuse them."""
    return Settings()