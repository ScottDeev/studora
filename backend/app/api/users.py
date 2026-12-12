"""The current user, as the API sees them: who they are, their plan, which model answers them, and today's usage."""
from datetime import datetime

from fastapi import APIRouter

from app.api.allowances import AllowanceDep
from app.api.schemas import ApiModel
from app.core.auth import CurrentUserDep
from app.core.entitlements import ACTIONS, Action, resets_at
from app.llm.routing import display_name, route_for
from app.repositories.users import Tier

router = APIRouter(tags=["users"])


class MeOut(ApiModel):
    id: str
    tier: Tier
    model: str           # shown to the user, so free users know they're talking to an open-weight model (PRD 4.1)


@router.get("/me", response_model=MeOut)
def me(user: CurrentUserDep) -> MeOut:
    """Return the authenticated caller, their tier and the model their tier uses."""
    return MeOut(id=user.id, tier=user.tier, model=display_name(route_for(user.tier).model))


class AllowanceOut(ApiModel):
    used: int
    limit: int


class UsageOut(ApiModel):
    tier: Tier
    resets_at: datetime
    allowances: dict[Action, AllowanceOut]


@router.get("/me/usage", response_model=UsageOut)
def my_usage(user: CurrentUserDep, allowance: AllowanceDep) -> UsageOut:
    """How much of each daily allowance the caller has used today, and when they reset."""
    used = allowance.counters.counts(user.id, allowance.day)
    return UsageOut(
        tier=user.tier,
        resets_at=resets_at(allowance.day),
        allowances={action: AllowanceOut(used=used[action], limit=allowance.limits[action]) for action in ACTIONS},
    )
