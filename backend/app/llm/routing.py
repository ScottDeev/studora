"""Which model answers whom: free users get the open-weight model, premium users the premium one (spec: model routing).

The RAG pipeline and the learning tools never see a tier; they're handed an LLMClient already pointed at the right model.
"""
from dataclasses import dataclass

from app.core.config import Settings, get_settings
from app.llm.client import LLMClient
from app.repositories.users import Tier


@dataclass(frozen=True)
class ModelRoute:
    tier: Tier                    # the tier whose model this is: "free" when a premium user falls back
    model: str
    reasoning_effort: str | None


def route_for(tier: Tier, settings: Settings | None = None) -> ModelRoute:
    """The model for this tier. Premium falls back to the free model when no premium model is configured."""
    settings = settings or get_settings()
    if tier == "premium" and settings.premium_llm_model:
        return ModelRoute("premium", settings.premium_llm_model, settings.premium_llm_reasoning_effort)
    return ModelRoute("free", settings.llm_model, settings.llm_reasoning_effort)


def client_for(tier: Tier, *, max_tokens: int | None = None, settings: Settings | None = None) -> LLMClient:
    """A client for this tier's model, with its own reasoning effort."""
    route = route_for(tier, settings)
    return LLMClient(route.model, settings, reasoning_effort=route.reasoning_effort, max_tokens=max_tokens)


def display_name(model: str) -> str:
    """"gpt-oss-20b" from "groq/openai/gpt-oss-20b": the model, without who serves it."""
    return model.rsplit("/", 1)[-1]
