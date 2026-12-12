"""What each tier may do, kept apart from which model it uses (PRD 4.2: entitlements are their own layer).

For now an entitlement is a daily allowance per action. Premium gets more of each; a feature only premium
users get would be another field here.
"""
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from typing import Literal

from app.core.config import Settings, get_settings
from app.repositories.users import Tier

Action = Literal["chat", "study", "upload"]
ACTIONS: tuple[Action, ...] = ("chat", "study", "upload")

# How each allowance is named to the user: "today's 30 questions".
NOUNS: dict[Action, str] = {
    "chat": "questions",
    "study": "study sets (outlines, quizzes and flashcard decks)",
    "upload": "uploads",
}


@dataclass(frozen=True)
class Entitlements:
    tier: Tier
    daily: dict[Action, int]


def entitlements_for(tier: Tier, settings: Settings | None = None) -> Entitlements:
    settings = settings or get_settings()
    if tier == "premium":
        daily = {"chat": settings.premium_daily_questions, "study": settings.premium_daily_study_sets,
                 "upload": settings.premium_daily_uploads}
    else:
        daily = {"chat": settings.free_daily_questions, "study": settings.free_daily_study_sets,
                 "upload": settings.free_daily_uploads}
    return Entitlements(tier=tier, daily=daily)


def usage_day(now: datetime | None = None) -> date:
    """Allowances are per UTC day, the same for every user wherever they are."""
    return (now or datetime.now(UTC)).date()


def resets_at(day: date) -> datetime:
    """When this day's allowances start again: the next midnight, UTC."""
    return datetime.combine(day + timedelta(days=1), time.min, tzinfo=UTC)
