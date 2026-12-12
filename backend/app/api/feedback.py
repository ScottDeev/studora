"""Product feedback (PRD §8): ask once, after real use, and store what users say with their plan."""
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, status
from pydantic import Field, field_validator

from app.api.dependencies import ConversationRepositoryDep
from app.api.schemas import ApiModel, RequestModel
from app.core.auth import CurrentUserDep
from app.core.config import get_settings
from app.repositories.feedback import (
    Feedback,
    FeedbackRepository,
    FeedbackSource,
    PremiumInterest,
    PromptEvent,
    Satisfaction,
    get_feedback_repository,
)
from app.repositories.ids import new_id

router = APIRouter(prefix="/feedback", tags=["feedback"])

FeedbackRepositoryDep = Annotated[FeedbackRepository, Depends(get_feedback_repository)]


class FeedbackStatusOut(ApiModel):
    should_ask: bool


@router.get("/status", response_model=FeedbackStatusOut)
def feedback_status(
    user: CurrentUserDep, feedback: FeedbackRepositoryDep, conversations: ConversationRepositoryDep
) -> FeedbackStatusOut:
    """Whether the app should ask this user for feedback now: after enough chats, and never twice.

    Answering or saying "Not now" both end it. Feedback from the menu counts as answering.
    """
    state = feedback.prompt_state(user.id)
    if state.submitted_at or state.dismissed_at:
        return FeedbackStatusOut(should_ask=False)
    chats = len(conversations.for_owner(user.id))
    return FeedbackStatusOut(should_ask=chats >= get_settings().feedback_after_conversations)


class PromptEventIn(RequestModel):
    event: PromptEvent


@router.post("/prompt", status_code=status.HTTP_204_NO_CONTENT)
def record_prompt(body: PromptEventIn, user: CurrentUserDep, feedback: FeedbackRepositoryDep) -> None:
    """Record that the prompt was shown, or that the user said "Not now"."""
    feedback.record_prompt(user.id, body.event)


class FeedbackIn(RequestModel):
    rating: int = Field(ge=1, le=5)
    satisfaction: Satisfaction
    premium_interest: PremiumInterest
    comment: str | None = Field(default=None, max_length=1000)
    source: FeedbackSource = "menu"

    @field_validator("comment")
    @classmethod
    def blank_is_none(cls, comment: str | None) -> str | None:
        """Kept as typed, but an empty or whitespace-only comment is no comment."""
        return comment if comment and comment.strip() else None


@router.post("", status_code=status.HTTP_201_CREATED)
def submit_feedback(body: FeedbackIn, user: CurrentUserDep, feedback: FeedbackRepositoryDep) -> dict[str, str]:
    """Store the feedback with the user's current plan, and stop asking them."""
    record = Feedback(id=new_id(), user_id=user.id, tier=user.tier, created_at=datetime.now(UTC),
                      **body.model_dump(by_alias=False))
    feedback.add(record)
    feedback.record_prompt(user.id, "submitted")
    return {"id": record.id}
