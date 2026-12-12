"""One record per model call: who, which tier and model, what for, tokens, latency and estimated cost (spec §5.6)."""
from datetime import datetime
from functools import lru_cache
from typing import Protocol

from google.cloud.firestore import Client
from google.cloud.firestore_v1.base_query import FieldFilter
from pydantic import BaseModel

from app.core.config import get_settings
from app.core.firebase import get_firestore
from app.repositories.fields import from_fields, to_fields
from app.repositories.users import Tier


class UsageRecord(BaseModel):
    id: str
    user_id: str
    model_tier: Tier
    provider: str                   # "groq", "openai": who served it, and who bills for it
    model: str
    request_type: str               # "chat", "quiz", "flashcards", "outline"
    input_tokens: int | None
    output_tokens: int | None       # reasoning tokens included, as providers bill them
    latency_ms: int
    estimated_cost: float | None    # USD; None when the model's prices aren't known
    created_at: datetime


class UsageRepository(Protocol):
    def add(self, record: UsageRecord) -> None: ...

    def since(self, start: datetime) -> list[UsageRecord]: ...


class InMemoryUsageRepository:
    def __init__(self):
        self.records: list[UsageRecord] = []

    def add(self, record: UsageRecord) -> None:
        self.records.append(record)

    def since(self, start: datetime) -> list[UsageRecord]:
        """Every record from `start` on, oldest first: for reports, never for one user's requests."""
        return sorted((r for r in self.records if r.created_at >= start), key=lambda r: r.created_at)


class FirestoreUsageRepository:
    """Records in the `usage` collection. Written once, never changed: one write per model call."""

    def __init__(self, client: Client):
        self.usage = client.collection("usage")

    def add(self, record: UsageRecord) -> None:
        self.usage.document(record.id).set(to_fields(record))

    def since(self, start: datetime) -> list[UsageRecord]:
        query = self.usage.where(filter=FieldFilter("createdAt", ">=", start))   # one field: no composite index
        found = [from_fields(UsageRecord, snapshot.id, snapshot.to_dict()) for snapshot in query.stream()]
        return sorted(found, key=lambda record: record.created_at)


@lru_cache
def get_usage_repository() -> UsageRepository:
    """Firestore, or memory (DATA_BACKEND), like every other repository."""
    if get_settings().data_backend == "firestore":
        return FirestoreUsageRepository(get_firestore())
    return InMemoryUsageRepository()
