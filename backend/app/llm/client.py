"""Call chat models through LiteLLM, so the provider is a setting, not code."""
import asyncio
import logging
import time
from collections.abc import AsyncIterator, Callable

import litellm
from pydantic import BaseModel

from app.core.config import Settings, get_settings

logger = logging.getLogger(__name__)

RETRYABLE_ERRORS = (litellm.RateLimitError, litellm.APIConnectionError, litellm.Timeout)
MAX_ATTEMPTS = 5
FIRST_BACKOFF_SECONDS = 5.0     # then 10, 20, 40: about 75 s in total, longer than a one-minute rate-limit window
PROVIDER_KEYS = {  # model prefix -> Settings field holding its API key
    "huggingface": "hf_token", "groq": "groq_api_key", "openai": "openai_api_key",
    "hosted_vllm": "inference_api_key",    # our own vLLM server on Modal
}
JSON_REJECTED = "json_validate_failed"   # Groq's error code when a reply didn't match the enforced schema
JSON_REJECTED_MESSAGE = "Failed to validate JSON"


def json_rejected(error: BaseException) -> bool:
    """Whether the provider refused a reply for not matching the enforced JSON schema.

    LiteLLM's mapped error may carry only Groq's message, with the error code on the original error underneath,
    so the whole chain of causes is checked for either.
    """
    seen: set[int] = set()
    current: BaseException | None = error
    while current is not None and id(current) not in seen:
        seen.add(id(current))
        text = str(current)
        if JSON_REJECTED in text or JSON_REJECTED_MESSAGE in text:
            return True
        current = current.__cause__ or current.__context__
    return False

Message = dict[str, str]


class LLMResponse(BaseModel):
    """A model's reply, with what we need to track cost, speed and truncation."""

    text: str
    model: str
    prompt_tokens: int | None
    cached_prompt_tokens: int | None = None
    completion_tokens: int | None
    reasoning_tokens: int | None = None      # included in completion_tokens, not added to it
    finish_reason: str | None = None         # "stop" = finished, "length" = cut off by llm_max_tokens
    latency_seconds: float
    first_token_seconds: float | None = None  # streams only: how long the user waited before text appeared
    cost_usd: float | None


def api_key_for(model: str, settings: Settings) -> str | None:
    """The API key for this model's provider, or None for providers that need none (Ollama)."""
    field = PROVIDER_KEYS.get(model.split("/", 1)[0])
    secret = getattr(settings, field) if field else None
    return secret.get_secret_value() if secret else None


def api_base_for(model: str, settings: Settings) -> str | None:
    """Where to send requests: only our own vLLM server has a URL of its own; other providers use LiteLLM's.

    Without INFERENCE_API_BASE, LiteLLM would send a hosted_vllm request, key included, to api.openai.com,
    so that's refused here before anything is sent.
    """
    if model.split("/", 1)[0] != "hosted_vllm":
        return None
    if not settings.inference_api_base:
        raise ValueError(f"{model} needs INFERENCE_API_BASE: your vLLM server's URL followed by /v1")
    return settings.inference_api_base


def usage_fields(usage) -> dict:
    """Token counts from a LiteLLM usage object; anything the provider didn't report becomes None."""
    prompt_details = getattr(usage, "prompt_tokens_details", None)
    completion_details = getattr(usage, "completion_tokens_details", None)
    return {
        "prompt_tokens": getattr(usage, "prompt_tokens", None),
        "cached_prompt_tokens": getattr(prompt_details, "cached_tokens", None),
        "completion_tokens": getattr(usage, "completion_tokens", None),
        "reasoning_tokens": getattr(completion_details, "reasoning_tokens", None),
    }


class LLMClient:
    """Sends chat messages to the configured model and reports tokens, latency and cost."""

    def __init__(
        self,
        model: str | None = None,
        settings: Settings | None = None,
        *,
        reasoning_effort: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
        on_response: Callable[[LLMResponse], None] | None = None,
        timeout_seconds: float | None = None,
        max_attempts: int = MAX_ATTEMPTS,
    ):
        self.settings = settings or get_settings()
        self.on_response = on_response      # told about every finished call: how usage gets recorded
        self.model = model or self.settings.llm_model
        # Reasoning effort belongs to a model: a model given here brings its own (or none), and only the
        # configured model uses LLM_REASONING_EFFORT. Non-reasoning models reject the parameter.
        if model:
            self.reasoning_effort = reasoning_effort
        else:
            self.reasoning_effort = reasoning_effort or self.settings.llm_reasoning_effort
        self.temperature = self.settings.llm_temperature if temperature is None else temperature
        self.max_tokens = max_tokens or self.settings.llm_max_tokens
        self.timeout_seconds = timeout_seconds or self.settings.llm_timeout_seconds
        self.max_attempts = max_attempts      # 1 when a fallback is waiting: better to switch than to back off

    def _request(self, messages: list[Message], response_format: type[BaseModel] | None = None) -> dict:
        """The arguments every call sends; reasoning effort and schema only when they're set."""
        request = {
            "model": self.model,
            "messages": messages,
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
            "timeout": self.timeout_seconds,
            "api_key": api_key_for(self.model, self.settings),
        }
        if api_base := api_base_for(self.model, self.settings):
            request["api_base"] = api_base
        if self.reasoning_effort:
            request["reasoning_effort"] = self.reasoning_effort
        if response_format is not None:
            request["response_format"] = response_format
        return request

    def _report(self, response: LLMResponse) -> LLMResponse:
        """Pass a finished call to on_response. Recording usage must never break the user's request."""
        if self.on_response is not None:
            try:
                self.on_response(response)
            except Exception:
                logger.exception("recording usage failed for %s", self.model)
        return response

    def _backoff(self, attempt: int, error: Exception) -> float:
        """Seconds to wait before the next attempt (5, 10, 20, 40), logged so retries are visible."""
        wait = FIRST_BACKOFF_SECONDS * 2 ** (attempt - 1)
        logger.warning("%s: %s, retry %d of %d in %.0fs", self.model, type(error).__name__,
                       attempt, self.max_attempts - 1, wait)
        return wait

    def complete(self, messages: list[Message], response_format: type[BaseModel] | None = None) -> LLMResponse:
        """Get one full reply; with response_format, the provider constrains it to that schema's JSON."""
        request = self._request(messages, response_format)
        for attempt in range(1, self.max_attempts + 1):
            started = time.perf_counter()
            try:
                response = litellm.completion(**request)
                break
            except RETRYABLE_ERRORS as error:
                if attempt == self.max_attempts:
                    raise
                time.sleep(self._backoff(attempt, error))
        choice = response.choices[0]
        return self._report(LLMResponse(
            text=choice.message.content or "",
            model=self.model,
            **usage_fields(getattr(response, "usage", None)),
            finish_reason=choice.finish_reason,
            latency_seconds=time.perf_counter() - started,
            cost_usd=response._hidden_params.get("response_cost"),
        ))

    async def stream(self, messages: list[Message]) -> AsyncIterator[str | LLMResponse]:
        """Yield the reply's text pieces as they arrive, then one LLMResponse with the full text and usage.

        Retries only while opening the stream: once text has gone out, retrying would send it twice.
        """
        started = time.perf_counter()
        for attempt in range(1, self.max_attempts + 1):
            try:
                chunks = await litellm.acompletion(
                    **self._request(messages), stream=True, stream_options={"include_usage": True}
                )
                break
            except RETRYABLE_ERRORS as error:
                if attempt == self.max_attempts:
                    raise
                await asyncio.sleep(self._backoff(attempt, error))

        parts: list[str] = []
        usage = finish_reason = first_token_seconds = None
        async for chunk in chunks:
            usage = getattr(chunk, "usage", None) or usage          # arrives in the last chunk
            if not chunk.choices:
                continue
            choice = chunk.choices[0]
            finish_reason = choice.finish_reason or finish_reason
            text = choice.delta.content                             # None for reasoning-only chunks
            if text:
                if first_token_seconds is None:
                    first_token_seconds = time.perf_counter() - started
                parts.append(text)
                yield text

        final = LLMResponse(
            text="".join(parts),
            model=self.model,
            **usage_fields(usage),
            finish_reason=finish_reason,
            latency_seconds=time.perf_counter() - started,
            first_token_seconds=first_token_seconds,
            cost_usd=None,
        )
        await asyncio.to_thread(self._report, final)       # off the event loop: recording may write to Firestore
        yield final