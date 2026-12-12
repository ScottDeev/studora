"""Daily allowances in the API: take one before doing limited work, and give it back if the work fails on our side."""
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, date, datetime
from typing import Annotated

from fastapi import Depends, HTTPException, status

from app.core.auth import CurrentUser, CurrentUserDep
from app.core.entitlements import NOUNS, Action, entitlements_for, resets_at, usage_day
from app.repositories.usage_counters import UsageCounterRepository, get_usage_counter_repository

UsageCountersDep = Annotated[UsageCounterRepository, Depends(get_usage_counter_repository)]


class Allowance:
    """The caller's allowances for today."""

    def __init__(self, user: CurrentUser, counters: UsageCounterRepository, day: date | None = None):
        self.user = user
        self.counters = counters
        self.day = day or usage_day()
        self.limits = entitlements_for(user.tier).daily

    def take(self, action: Action) -> None:
        """Count one of today's allowance; a 429 saying when it resets if none is left."""
        limit = self.limits[action]
        if not self.counters.take(self.user.id, self.day, action, limit):
            reset = resets_at(self.day)
            raise HTTPException(
                status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"You've used all {limit} of today's {NOUNS[action]} on the {self.user.tier} plan. "
                       "They reset at midnight UTC.",
                headers={"Retry-After": str(max(1, int((reset - datetime.now(UTC)).total_seconds())))},
            )

    def give_back(self, action: Action) -> None:
        self.counters.give_back(self.user.id, self.day, action)

    @contextmanager
    def spend(self, action: Action) -> Iterator[None]:
        """Take one for the work inside; if it fails, give it back, so users aren't charged for our errors."""
        self.take(action)
        try:
            yield
        except BaseException:
            self.give_back(action)
            raise


def get_allowance(user: CurrentUserDep, counters: UsageCountersDep) -> Allowance:
    return Allowance(user, counters)


AllowanceDep = Annotated[Allowance, Depends(get_allowance)]
