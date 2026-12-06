"""Who is making this request: verify the bearer token and return the user. Every owner-scoped endpoint depends on this."""
import re
from typing import Annotated, Literal, Protocol

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel

from app.core.config import Settings, get_settings

Tier = Literal["free", "premium"]
DEV_TOKEN_PREFIX = "dev:"
USER_ID = re.compile(r"^[A-Za-z0-9_-]{1,128}$")


class CurrentUser(BaseModel):
    """The authenticated caller. Its id is the owner_id for every query; its tier is set by the server, never the client."""

    id: str
    tier: Tier = "free"


class InvalidTokenError(Exception):
    """The token is missing, malformed, expired or not trusted. The reason stays server-side."""


class TokenVerifier(Protocol):
    """Anything that can turn a bearer token into a user: the dev verifier now, Firebase later."""

    def verify(self, token: str) -> CurrentUser: ...


class DevTokenVerifier:
    """Development only: accepts 'dev:<user id>' or 'dev:<user id>:premium'. Never allowed in production."""

    def verify(self, token: str) -> CurrentUser:
        if not token.startswith(DEV_TOKEN_PREFIX):
            raise InvalidTokenError("not a dev token")
        user_id, _, tier = token.removeprefix(DEV_TOKEN_PREFIX).partition(":")
        if not USER_ID.match(user_id) or tier not in ("", "free", "premium"):
            raise InvalidTokenError("malformed dev token")
        return CurrentUser(id=user_id, tier=tier or "free")


def check_auth_config(settings: Settings) -> None:
    """Refuse unsafe or unfinished auth setups at startup, before any request is served."""
    if settings.auth_mode == "dev" and settings.environment == "production":
        raise RuntimeError("AUTH_MODE=dev is not allowed when ENVIRONMENT=production")
    if settings.auth_mode == "firebase":
        raise RuntimeError("AUTH_MODE=firebase is not implemented yet")


def get_token_verifier() -> TokenVerifier:
    """The verifier for the configured auth mode (check_auth_config has already ruled out bad setups)."""
    return DevTokenVerifier()


def unauthorized(detail: str) -> HTTPException:
    """A 401 that tells the client to send a bearer token, and nothing about why the last one failed."""
    return HTTPException(status.HTTP_401_UNAUTHORIZED, detail=detail, headers={"WWW-Authenticate": "Bearer"})


bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    verifier: Annotated[TokenVerifier, Depends(get_token_verifier)],
) -> CurrentUser:
    """Read the bearer token and verify it; any failure is a generic 401."""
    if credentials is None:
        raise unauthorized("Missing bearer token")
    try:
        return verifier.verify(credentials.credentials)
    except InvalidTokenError as error:
        raise unauthorized("Invalid token") from error


CurrentUserDep = Annotated[CurrentUser, Depends(get_current_user)]