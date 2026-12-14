"""Which model answers whom: free users get the open-weight model, premium users the premium one (spec: model routing).

The RAG pipeline and the learning tools never see a tier; they're handed an LLMClient already pointed at the right model.
"""
from collections.abc import Callable
from dataclasses import dataclass

from functools import lru_cache

from app.core.config import Settings, get_settings
from app.llm.client import LLMClient, LLMResponse
from app.llm.fallback import FallbackLLMClient, ServerHealth, health_url
from app.repositories.users import Tier


@dataclass(frozen=True)
class ModelRoute:
    tier: Tier                    # the tier whose model this is: "free" when a premium user falls back
    model: str
    reasoning_effort: str | None
    input_price_per_million: float | None = None     # USD, for estimating each call's cost
    output_price_per_million: float | None = None


def route_for(tier: Tier, settings: Settings | None = None) -> ModelRoute:
    """The model for this tier. Premium falls back to the free model when no premium model is configured."""
    settings = settings or get_settings()
    if tier == "premium" and settings.premium_llm_model:
        return ModelRoute("premium", settings.premium_llm_model, settings.premium_llm_reasoning_effort,
                          settings.premium_llm_input_price_per_million, settings.premium_llm_output_price_per_million)
    return ModelRoute("free", settings.llm_model, settings.llm_reasoning_effort,
                      settings.llm_input_price_per_million, settings.llm_output_price_per_million)


def fallback_route(settings: Settings | None = None) -> ModelRoute | None:
    """The free model's stand-in while our own model server isn't ready, if one is configured."""
    settings = settings or get_settings()
    if not settings.fallback_llm_model:
        return None
    return ModelRoute("free", settings.fallback_llm_model, settings.fallback_llm_reasoning_effort,
                      settings.fallback_llm_input_price_per_million, settings.fallback_llm_output_price_per_million)


def prices_for(model: str, tier: Tier, settings: Settings | None = None) -> tuple[float | None, float | None]:
    """USD per million input and output tokens for the model that actually answered, which may be the fallback."""
    for route in (route_for(tier, settings), fallback_route(settings)):
        if route is not None and route.model == model:
            return route.input_price_per_million, route.output_price_per_million
    return None, None


@lru_cache
def server_health(url: str) -> ServerHealth:
    """One readiness cache per server, shared by every request in this process."""
    return ServerHealth(url)


def client_for(tier: Tier, *, max_tokens: int | None = None, settings: Settings | None = None,
               on_response: Callable[[LLMResponse], None] | None = None) -> LLMClient | FallbackLLMClient:
    """A client for this tier's model, with its own reasoning effort; on_response hears about every call.

    When that model is our own server (hosted_vllm/) and a fallback is configured, the client falls back to it
    while the server is asleep or failing.
    """
    settings = settings or get_settings()
    route = route_for(tier, settings)
    fallback = fallback_route(settings)
    own_server = route.model.startswith("hosted_vllm/") and settings.inference_api_base
    if not (own_server and fallback):
        return LLMClient(route.model, settings, reasoning_effort=route.reasoning_effort, max_tokens=max_tokens,
                         on_response=on_response)
    primary = LLMClient(route.model, settings, reasoning_effort=route.reasoning_effort, max_tokens=max_tokens,
                        on_response=on_response, timeout_seconds=settings.inference_timeout_seconds, max_attempts=1)
    backup = LLMClient(fallback.model, settings, reasoning_effort=fallback.reasoning_effort, max_tokens=max_tokens,
                       on_response=on_response)
    return FallbackLLMClient(primary, backup, server_health(health_url(settings.inference_api_base)))


def display_name(model: str) -> str:
    """"gpt-oss-20b" from "groq/openai/gpt-oss-20b": the model, without who serves it."""
    return model.rsplit("/", 1)[-1]
