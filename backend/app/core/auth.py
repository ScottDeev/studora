"""Who is making this request: verify the bearer token and return the user. Every owner-scoped endpoint depends on this."""
import re
from collections.abc import Callable
from functools import lru_cache
from typing import Annotated, Literal, Protocol

import firebase_admin
from fastapi import Depends, HTTPException, status
from firebase_admin import auth, credentials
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


class FirebaseTokenVerifier:
    """Accepts Firebase ID tokens: the Admin SDK checks the signature, expiry, issuer and that it's for our project."""

    def __init__(self, app: firebase_admin.App, verify_id_token: Callable[..., dict] = auth.verify_id_token):
        self.app = app
        self.verify_id_token = verify_id_token      # swappable so tests never need a real token or network

    def verify(self, token: str) -> CurrentUser:
        try:
            claims = self.verify_id_token(token, app=self.app)
        except (auth.InvalidIdTokenError, ValueError) as error:   # expired and revoked tokens are subclasses
            raise InvalidTokenError("invalid Firebase ID token") from error
        user_id = claims.get("uid", "")
        if not USER_ID.match(user_id):              # it becomes owner_id and part of storage paths
            raise InvalidTokenError("unexpected uid format")
        return CurrentUser(id=user_id)              # tier stays free until it's read from Firestore, never from the token


def check_auth_config(settings: Settings) -> None:
    """Refuse unsafe or unfinished auth setups at startup, before any request is served."""
    if settings.auth_mode == "dev" and settings.environment == "production":
        raise RuntimeError("AUTH_MODE=dev is not allowed when ENVIRONMENT=production")
    if settings.auth_mode == "firebase":
        if not settings.firebase_project_id or settings.firebase_credentials_path is None:
            raise RuntimeError("AUTH_MODE=firebase needs FIREBASE_PROJECT_ID and FIREBASE_CREDENTIALS_PATH")
        if not settings.firebase_credentials_path.is_file():
            raise RuntimeError("FIREBASE_CREDENTIALS_PATH does not point to a file")


@lru_cache
def get_firebase_app() -> firebase_admin.App:
    """Initialise the Admin SDK once per process, from the service-account file."""
    settings = get_settings()
    credential = credentials.Certificate(settings.firebase_credentials_path)
    return firebase_admin.initialize_app(credential, {"projectId": settings.firebase_project_id}, name="studora")


def get_token_verifier() -> TokenVerifier:
    """The verifier for the configured auth mode (check_auth_config has already ruled out bad setups)."""
    if get_settings().auth_mode == "firebase":
        return FirebaseTokenVerifier(get_firebase_app())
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