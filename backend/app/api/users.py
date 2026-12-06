"""The current user, as the API sees them. Lets the frontend check its token works."""
from fastapi import APIRouter

from app.core.auth import CurrentUser, CurrentUserDep

router = APIRouter(tags=["users"])


@router.get("/me", response_model=CurrentUser)
def me(user: CurrentUserDep) -> CurrentUser:
    """Return the authenticated caller."""
    return user