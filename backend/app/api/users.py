"""The current user, as the API sees them: who they are, their plan, and which model answers them."""
from fastapi import APIRouter

from app.api.schemas import ApiModel
from app.core.auth import CurrentUserDep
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