"""Who is making this request: verify the bearer token and return the user. Every owner-scoped endpoint depends on this."""
import re
from collections.abc import Callable
from typing import Annotated, Protocol

import firebase_admin
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from firebase_admin import auth
from pydantic import BaseModel

from app.core.config import get_settings
from app.core.firebase import get_firebase_app
from app.repositories.users import Tier, get_user_repository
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


def free_tier(user_id: str) -> Tier:
    return "free"


class FirebaseTokenVerifier:
    """Accepts Firebase ID tokens: the Admin SDK checks the signature, expiry, issuer and that it's for our project.

    The tier comes from our own records (tier_of), never from the token: a user can't make themselves premium.
    """

    def __init__(self, app: firebase_admin.App, verify_id_token: Callable[..., dict] = auth.verify_id_token,
                 tier_of: Callable[[str], Tier] = free_tier):
        self.app = app
        self.verify_id_token = verify_id_token      # swappable so tests never need a real token or network
        self.tier_of = tier_of

    def verify(self, token: str) -> CurrentUser:
        try:
            claims = self.verify_id_token(token, app=self.app)
        except (auth.InvalidIdTokenError, ValueError) as error:   # expired and revoked tokens are subclasses
            raise InvalidTokenError("invalid Firebase ID token") from error
        user_id = claims.get("uid", "")
        if not USER_ID.match(user_id):              # it becomes owner_id and part of storage paths
            raise InvalidTokenError("unexpected uid format")
        return CurrentUser(id=user_id, tier=self.tier_of(user_id))



def get_token_verifier() -> TokenVerifier:
    """The verifier for the configured auth mode (check_settings has already ruled out bad setups)."""
    if get_settings().auth_mode == "firebase":
        return FirebaseTokenVerifier(get_firebase_app(), tier_of=get_user_repository().tier)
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