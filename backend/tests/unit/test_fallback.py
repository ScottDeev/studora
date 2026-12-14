import asyncio

import httpx
import litellm
import pytest

from app.core.config import Settings
from app.llm.client import LLMClient, LLMResponse
from app.llm.fallback import FallbackLLMClient, ServerHealth, health_url
from app.llm.routing import client_for, prices_for

MESSAGES = [{"role": "user", "content": "What makes ATP?"}]


@pytest.fixture(autouse=True)
def isolate_from_environment(monkeypatch):
    """Importing litellm copies backend/.env into os.environ; clear every setting so tests see only their arguments."""
    for name in Settings.model_fields:
        monkeypatch.delenv(name.upper(), raising=False)


def response(model: str, text: str = "Mitochondria [1].") -> LLMResponse:
    return LLMResponse(text=text, model=model, prompt_tokens=10, completion_tokens=5, latency_seconds=0.1,
                       cost_usd=None)


def unavailable() -> Exception:
    return litellm.ServiceUnavailableError(message="no server", model="hosted_vllm/qwen3-8b-fp8",
                                           llm_provider="hosted_vllm")


class FakeClient:
    """Answers like LLMClient, or fails with `error` (after `say_first`, if given)."""

    def __init__(self, model, error=None, say_first=None):
        self.model, self.error, self.say_first, self.calls = model, error, say_first, 0

    def complete(self, messages, response_format=None):
        self.calls += 1
        if self.error:
            raise self.error
        return response(self.model)

    async def stream(self, messages):
        self.calls += 1
        if self.say_first:
            yield self.say_first
        if self.error:
            raise self.error
        yield "Mitochondria"
        yield response(self.model)


def collect(client, messages=MESSAGES):
    async def run():
        return [part async for part in client.stream(messages)]
    return asyncio.run(run())


# ---- choosing a model ----

def test_a_ready_server_answers():
    own, groq = FakeClient("hosted_vllm/qwen3-8b-fp8"), FakeClient("groq/openai/gpt-oss-20b")
    assert FallbackLLMClient(own, groq, lambda: True).complete(MESSAGES).model == "hosted_vllm/qwen3-8b-fp8"
    assert groq.calls == 0


def test_a_sleeping_server_is_skipped_without_trying_it():
    own, groq = FakeClient("hosted_vllm/qwen3-8b-fp8"), FakeClient("groq/openai/gpt-oss-20b")
    assert FallbackLLMClient(own, groq, lambda: False).complete(MESSAGES).model == "groq/openai/gpt-oss-20b"
    assert own.calls == 0


@pytest.mark.parametrize("error", [unavailable(), litellm.Timeout(message="slow", model="m", llm_provider="p"),
                                   litellm.APIConnectionError(message="gone", model="m", llm_provider="p")])
def test_a_server_that_fails_to_answer_hands_over_to_the_fallback(error):
    own, groq = FakeClient("hosted_vllm/qwen3-8b-fp8", error=error), FakeClient("groq/openai/gpt-oss-20b")
    assert FallbackLLMClient(own, groq, lambda: True).complete(MESSAGES).model == "groq/openai/gpt-oss-20b"


def test_a_wrong_key_is_an_error_not_a_reason_to_switch():
    error = litellm.AuthenticationError(message="bad key", model="m", llm_provider="hosted_vllm")
    own, groq = FakeClient("hosted_vllm/qwen3-8b-fp8", error=error), FakeClient("groq/openai/gpt-oss-20b")
    with pytest.raises(litellm.AuthenticationError):
        FallbackLLMClient(own, groq, lambda: True).complete(MESSAGES)
    assert groq.calls == 0


# ---- streaming ----

def test_a_stream_falls_back_when_the_server_sleeps_or_fails_before_its_first_word():
    for ready, own in ((False, FakeClient("hosted_vllm/q")), (True, FakeClient("hosted_vllm/q", error=unavailable()))):
        parts = collect(FallbackLLMClient(own, FakeClient("groq/openai/gpt-oss-20b"), lambda: ready))
        assert parts[0] == "Mitochondria" and parts[-1].model == "groq/openai/gpt-oss-20b"


def test_a_stream_that_fails_after_its_first_word_is_not_answered_twice():
    own = FakeClient("hosted_vllm/q", error=unavailable(), say_first="Mito")
    groq = FakeClient("groq/openai/gpt-oss-20b")
    with pytest.raises(litellm.ServiceUnavailableError):
        collect(FallbackLLMClient(own, groq, lambda: True))
    assert groq.calls == 0


# ---- asking the server ----

class Clock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


def test_readiness_is_asked_once_per_interval_and_remembered_either_way():
    answers, asked, clock = iter([503, 200]), [], Clock()

    def get(url, timeout):
        asked.append((url, timeout))
        return httpx.Response(next(answers))

    health = ServerHealth("https://host/health", ttl=15, timeout=2, clock=clock, get=get)
    assert health() is False and health() is False        # asleep: remembered, not asked again
    clock.now = 15
    assert health() is True                               # asked again after the interval: awake now
    assert asked == [("https://host/health", 2), ("https://host/health", 2)]


def test_an_unreachable_server_is_not_ready():
    def get(url, timeout):
        raise httpx.ConnectTimeout("no answer")
    assert ServerHealth("https://host/health", get=get)() is False


def test_the_health_url_sits_beside_v1():
    assert health_url("https://host.modal.direct/v1") == "https://host.modal.direct/health"
    assert health_url("https://host.modal.direct/v1/") == "https://host.modal.direct/health"


# ---- routing ----

def settings(**overrides) -> Settings:
    fields = {"llm_model": "hosted_vllm/qwen3-8b-fp8", "inference_api_base": "https://host/v1",
              "fallback_llm_model": "groq/openai/gpt-oss-20b", "fallback_llm_reasoning_effort": "low",
              "fallback_llm_input_price_per_million": 0.17, "fallback_llm_output_price_per_million": 0.36}
    return Settings(_env_file=None, **(fields | overrides))


def test_free_users_on_our_own_server_get_a_fallback_that_switches_quickly():
    client = client_for("free", settings=settings(inference_timeout_seconds=180), max_tokens=4000)
    assert isinstance(client, FallbackLLMClient)
    assert (client.primary.model, client.primary.max_attempts, client.primary.timeout_seconds) == \
        ("hosted_vllm/qwen3-8b-fp8", 1, 180)
    assert (client.fallback.model, client.fallback.reasoning_effort, client.fallback.max_tokens) == \
        ("groq/openai/gpt-oss-20b", "low", 4000)


def test_no_fallback_without_one_configured_or_for_a_hosted_model():
    assert isinstance(client_for("free", settings=settings(fallback_llm_model=None)), LLMClient)
    assert isinstance(client_for("free", settings=settings(llm_model="groq/openai/gpt-oss-20b")), LLMClient)


def test_a_fallback_answer_is_priced_as_the_fallback_model():
    assert prices_for("groq/openai/gpt-oss-20b", "free", settings()) == (0.17, 0.36)
    assert prices_for("hosted_vllm/qwen3-8b-fp8", "free", settings()) == (None, None)   # GPU time, not tokens
