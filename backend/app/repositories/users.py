"""Users' plans: which tier each user is on. Set by the server (an admin), never by the client or the token."""
from datetime import UTC, datetime
from functools import lru_cache
from typing import Literal, Protocol

from google.cloud.firestore import Client
from pydantic import BaseModel

from app.core.config import get_settings
from app.core.firebase import get_firestore
from app.repositories.fields import from_fields, to_fields

Tier = Literal["free", "premium"]


class UserProfile(BaseModel):
    """A user's plan. Its id is the Firebase uid, the same id every owner_id holds."""

    id: str
    tier: Tier = "free"
    updated_at: datetime


class UserRepository(Protocol):
    def tier(self, user_id: str) -> Tier: ...

    def set_tier(self, user_id: str, tier: Tier) -> UserProfile: ...


class InMemoryUserRepository:
    """Keeps profiles in a dict: for tests and local development."""

    def __init__(self):
        self.profiles: dict[str, UserProfile] = {}

    def tier(self, user_id: str) -> Tier:
        """The user's tier; free for anyone without a profile."""
        profile = self.profiles.get(user_id)
        return profile.tier if profile else "free"

    def set_tier(self, user_id: str, tier: Tier) -> UserProfile:
        profile = UserProfile(id=user_id, tier=tier, updated_at=datetime.now(UTC))
        self.profiles[user_id] = profile
        return profile


class FirestoreUserRepository:
    """Profiles in the `users` collection (spec §5), one document per user, keyed by uid."""

    def __init__(self, client: Client):
        self.users = client.collection("users")

    def tier(self, user_id: str) -> Tier:
        """The user's tier; free for anyone without a profile."""
        snapshot = self.users.document(user_id).get()
        return from_fields(UserProfile, snapshot.id, snapshot.to_dict()).tier if snapshot.exists else "free"

    def set_tier(self, user_id: str, tier: Tier) -> UserProfile:
        profile = UserProfile(id=user_id, tier=tier, updated_at=datetime.now(UTC))
        self.users.document(user_id).set(to_fields(profile))
        return profile


@lru_cache
def get_user_repository() -> UserRepository:
    """Where profiles are stored: Firestore, or memory (DATA_BACKEND), like every other repository."""
    if get_settings().data_backend == "firestore":
        return FirestoreUserRepository(get_firestore())
    return InMemoryUserRepository()
