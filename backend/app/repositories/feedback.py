"""Product feedback (PRD §8): what users tell us, and whether we've already asked each of them."""
from datetime import UTC, datetime
from functools import lru_cache
from typing import Literal, Protocol

from google.cloud.firestore import Client
from google.cloud.firestore_v1.base_query import FieldFilter
from pydantic import BaseModel

from app.core.config import get_settings
from app.core.firebase import get_firestore
from app.repositories.fields import from_fields, to_fields
from app.repositories.users import Tier

Satisfaction = Literal["very_dissatisfied", "dissatisfied", "neutral", "satisfied", "very_satisfied"]
PremiumInterest = Literal["yes", "maybe", "no"]
FeedbackSource = Literal["prompt", "menu"]      # asked for after three chats, or given unprompted from the menu
PromptEvent = Literal["shown", "dismissed"]


class Feedback(BaseModel):
    id: str
    user_id: str
    tier: Tier                      # the plan when they answered, so free and premium can be compared
    rating: int                     # 1-5: overall, how good is Studora
    satisfaction: Satisfaction      # with the answers' quality
    premium_interest: PremiumInterest
    comment: str | None
    source: FeedbackSource
    created_at: datetime


class PromptState(BaseModel):
    """Whether we've asked this user for feedback, and how it went. One per user; nothing set means never asked."""

    id: str                         # the user's id
    shown_at: datetime | None = None
    dismissed_at: datetime | None = None
    submitted_at: datetime | None = None


class FeedbackRepository(Protocol):
    def add(self, feedback: Feedback) -> None: ...

    def prompt_state(self, user_id: str) -> PromptState: ...

    def record_prompt(self, user_id: str, event: PromptEvent | Literal["submitted"]) -> PromptState: ...

    def since(self, start: datetime) -> list[Feedback]: ...


def with_event(state: PromptState, event: str) -> PromptState:
    """The state with this event's time set. The first time counts: showing it again doesn't move shown_at."""
    field = f"{event}_at"
    if getattr(state, field) is not None:
        return state
    return state.model_copy(update={field: datetime.now(UTC)})


class InMemoryFeedbackRepository:
    def __init__(self):
        self.feedback: list[Feedback] = []
        self.states: dict[str, PromptState] = {}

    def add(self, feedback: Feedback) -> None:
        self.feedback.append(feedback)

    def prompt_state(self, user_id: str) -> PromptState:
        return self.states.get(user_id, PromptState(id=user_id))

    def record_prompt(self, user_id: str, event: str) -> PromptState:
        self.states[user_id] = with_event(self.prompt_state(user_id), event)
        return self.states[user_id]

    def since(self, start: datetime) -> list[Feedback]:
        return sorted((f for f in self.feedback if f.created_at >= start), key=lambda f: f.created_at)


class FirestoreFeedbackRepository:
    """Answers in `feedback` (spec §5); each user's prompt state in `feedbackPrompts/{uid}`."""

    def __init__(self, client: Client):
        self.feedback = client.collection("feedback")
        self.prompts = client.collection("feedbackPrompts")

    def add(self, feedback: Feedback) -> None:
        self.feedback.document(feedback.id).set(to_fields(feedback))

    def prompt_state(self, user_id: str) -> PromptState:
        snapshot = self.prompts.document(user_id).get()
        return from_fields(PromptState, snapshot.id, snapshot.to_dict()) if snapshot.exists else PromptState(id=user_id)

    def record_prompt(self, user_id: str, event: str) -> PromptState:
        state = with_event(self.prompt_state(user_id), event)
        self.prompts.document(user_id).set(to_fields(state))
        return state

    def since(self, start: datetime) -> list[Feedback]:
        query = self.feedback.where(filter=FieldFilter("createdAt", ">=", start))
        found = [from_fields(Feedback, snapshot.id, snapshot.to_dict()) for snapshot in query.stream()]
        return sorted(found, key=lambda feedback: feedback.created_at)


@lru_cache
def get_feedback_repository() -> FeedbackRepository:
    """Firestore, or memory (DATA_BACKEND), like every other repository."""
    if get_settings().data_backend == "firestore":
        return FirestoreFeedbackRepository(get_firestore())
    return InMemoryFeedbackRepository()
