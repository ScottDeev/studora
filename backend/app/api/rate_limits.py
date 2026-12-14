"""Rate limits as dependencies: every signed-in request, and a stricter one for requests that call a model."""
from functools import lru_cache
from typing import Annotated

from fastapi import Depends, HTTPException, status

from app.core.auth import CurrentUserDep
from app.core.config import get_settings
from app.core.rate_limit import RateLimiter


@lru_cache
def get_request_limiter() -> RateLimiter:
    """Any API request by one user: generous, so normal use (polling processing status included) never meets it."""
    return RateLimiter(get_settings().requests_per_minute)


@lru_cache
def get_model_limiter() -> RateLimiter:
    """Requests that call a model (chat, quiz, flashcards, outline): each costs money and provider quota."""
    return RateLimiter(get_settings().model_requests_per_minute)


def too_many(retry_after: int) -> HTTPException:
    return HTTPException(
        status.HTTP_429_TOO_MANY_REQUESTS,
        detail=f"Too many requests. Try again in {retry_after} second{'s' if retry_after != 1 else ''}.",
        headers={"Retry-After": str(retry_after)},
    )


def limit_requests(user: CurrentUserDep, limiter: Annotated[RateLimiter, Depends(get_request_limiter)]) -> None:
    if (retry_after := limiter.hit(user.id)) is not None:
        raise too_many(retry_after)


def limit_model_requests(user: CurrentUserDep,
                         limiter: Annotated[RateLimiter, Depends(get_model_limiter)]) -> None:
    """Runs before the endpoint's own dependencies, so a refused request never uses a daily allowance."""
    if (retry_after := limiter.hit(user.id)) is not None:
        raise too_many(retry_after)


RateLimited = Depends(limit_requests)
ModelRateLimited = Depends(limit_model_requests)
