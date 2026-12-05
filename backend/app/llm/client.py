"""Call chat models through LiteLLM, so the provider is a setting, not code."""
import logging
import time

import litellm
from pydantic import BaseModel

from app.core.config import Settings, get_settings
logger = logging.getLogger(__name__)

RETRYABLE_ERRORS = (litellm.RateLimitError, litellm.APIConnectionError, litellm.Timeout)
MAX_ATTEMPTS = 5
FIRST_BACKOFF_SECONDS = 5.0     # then 10, 20, 40: about 75 s in total, longer than a one-minute rate-limit window
PROVIDER_KEYS = {"huggingface": "hf_token", "groq": "groq_api_key"}  # model prefix -> Settings field holding its API key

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
    cost_usd: float | None


def api_key_for(model: str, settings: Settings) -> str | None:
    """The API key for this model's provider, or None for providers that need none (Ollama)."""
    field = PROVIDER_KEYS.get(model.split("/", 1)[0])
    secret = getattr(settings, field) if field else None
    return secret.get_secret_value() if secret else None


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
    ):
        self.settings = settings or get_settings()
        self.model = model or self.settings.llm_model
        self.reasoning_effort = reasoning_effort or self.settings.llm_reasoning_effort
        self.temperature = self.settings.llm_temperature if temperature is None else temperature
        self.max_tokens = max_tokens or self.settings.llm_max_tokens

    def complete(self, messages: list[Message], response_format: type[BaseModel] | None = None) -> LLMResponse:
        """Get one full reply; with response_format, the provider constrains it to that schema's JSON."""
        options = {}
        if self.reasoning_effort:
            options["reasoning_effort"] = self.reasoning_effort
        if response_format is not None:
            options["response_format"] = response_format
        for attempt in range(1, MAX_ATTEMPTS + 1):
            started = time.perf_counter()
            try:
                response = litellm.completion(
                    model=self.model,
                    messages=messages,
                    temperature=self.temperature,
                    max_tokens=self.max_tokens,
                    timeout=self.settings.llm_timeout_seconds,
                    api_key=api_key_for(self.model, self.settings),
                    **options,
                )
                break
            except RETRYABLE_ERRORS as error:
                if attempt == MAX_ATTEMPTS:
                    raise
                wait = FIRST_BACKOFF_SECONDS * 2 ** (attempt - 1)
                logger.warning("%s: %s, retry %d of %d in %.0fs", self.model, type(error).__name__,
                               attempt, MAX_ATTEMPTS - 1, wait)
                time.sleep(wait)
        usage = getattr(response, "usage", None)
        prompt_details = getattr(usage, "prompt_tokens_details", None)
        completion_details = getattr(usage, "completion_tokens_details", None)
        choice = response.choices[0]
        return LLMResponse(
            text=choice.message.content or "",
            model=self.model,
            prompt_tokens=getattr(usage, "prompt_tokens", None),
            cached_prompt_tokens=getattr(prompt_details, "cached_tokens", None),
            completion_tokens=getattr(usage, "completion_tokens", None),
            reasoning_tokens=getattr(completion_details, "reasoning_tokens", None),
            finish_reason=choice.finish_reason,
            latency_seconds=time.perf_counter() - started,
            cost_usd=response._hidden_params.get("response_cost"),
        )