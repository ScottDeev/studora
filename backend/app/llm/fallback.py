"""Use our own model server when it's ready, and a hosted model when it isn't.

The free model runs on a GPU that scales to zero, and waking it takes about three minutes. Rather than make a student
wait, each request first asks the server whether it's ready. If it isn't, or it fails before saying anything, the
request goes to the fallback model (Groq) instead. Asking also wakes the server, so a few minutes after the first
question of a quiet spell, questions go back to it.
"""
import asyncio
import logging
import threading
import time
from collections.abc import AsyncIterator, Callable

import httpx
import litellm
from pydantic import BaseModel

from app.llm.client import LLMClient, LLMResponse, Message

logger = logging.getLogger(__name__)

# Errors that mean "the server isn't there right now", not "this request is wrong": only these switch models.
# A bad key or a bad request is a bug to see, not something to paper over with another provider.
UNAVAILABLE = (
    litellm.ServiceUnavailableError, litellm.BadGatewayError, litellm.InternalServerError,
    litellm.APIConnectionError, litellm.Timeout,
)


class ServerHealth:
    """Is the model server ready? Asked at most once per `ttl` seconds, and never for longer than `timeout`.

    The answer is cached either way: when the server is asleep, every request in the next `ttl` seconds goes
    straight to the fallback without asking again.
    """

    def __init__(self, url: str, *, ttl: float = 15.0, timeout: float = 2.0,
                 clock: Callable[[], float] = time.monotonic, get: Callable[..., httpx.Response] = httpx.get):
        self.url, self.ttl, self.timeout, self.clock, self.get = url, ttl, timeout, clock, get
        self.lock = threading.Lock()
        self.checked_at: float | None = None
        self.ready = False

    def __call__(self) -> bool:
        with self.lock:
            now = self.clock()
            if self.checked_at is None or now - self.checked_at >= self.ttl:
                self.ready = self._ask()
                self.checked_at = now
            return self.ready

    def _ask(self) -> bool:
        try:
            ready = self.get(self.url, timeout=self.timeout).status_code == 200
        except httpx.HTTPError:
            ready = False
        if not ready:
            logger.info("Model server not ready at %s: using the fallback model", self.url)
        return ready


def health_url(api_base: str) -> str:
    """vLLM's /health sits beside /v1: https://host/v1 -> https://host/health."""
    base = api_base.rstrip("/")
    return (base[: -len("/v1")] if base.endswith("/v1") else base) + "/health"


class FallbackLLMClient:
    """The same interface as LLMClient: callers never know which model answered, except from the response."""

    def __init__(self, primary: LLMClient, fallback: LLMClient, ready: Callable[[], bool]):
        self.primary, self.fallback, self.ready = primary, fallback, ready

    @property
    def model(self) -> str:
        return self.primary.model

    def complete(self, messages: list[Message], response_format: type[BaseModel] | None = None) -> LLMResponse:
        if self.ready():
            try:
                return self.primary.complete(messages, response_format)
            except UNAVAILABLE as error:
                logger.warning("%s failed (%s): answering with %s", self.primary.model, type(error).__name__,
                               self.fallback.model)
        return self.fallback.complete(messages, response_format)

    async def stream(self, messages: list[Message]) -> AsyncIterator[str | LLMResponse]:
        """Switches only before the first word: once text has reached the student, a second answer can't follow."""
        if await asyncio.to_thread(self.ready):
            spoke = False
            try:
                async for part in self.primary.stream(messages):
                    spoke = spoke or isinstance(part, str)
                    yield part
                return
            except UNAVAILABLE as error:
                if spoke:
                    raise
                logger.warning("%s failed (%s): answering with %s", self.primary.model, type(error).__name__,
                               self.fallback.model)
        async for part in self.fallback.stream(messages):
            yield part
