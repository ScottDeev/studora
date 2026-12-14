from types import SimpleNamespace
import asyncio

import time
import litellm
import pytest
from pydantic import BaseModel

from app.core.config import Settings
from app.llm.client import LLMClient, api_base_for, api_key_for, json_rejected

@pytest.fixture(autouse=True)
def isolate_from_environment(monkeypatch):
    """Importing litellm copies backend/.env into os.environ; clear every setting so tests see only their arguments."""
    for name in Settings.model_fields:
        monkeypatch.delenv(name.upper(), raising=False)


def make_settings(**overrides) -> Settings:
    """Settings from the arguments only: no .env file (the fixture above clears the environment copy)."""
    return Settings(_env_file=None, **overrides)


def test_api_key_goes_only_to_its_own_provider():
    settings = make_settings(hf_token="hf_test", groq_api_key="gsk_test")
    assert api_key_for("huggingface/meta-llama/Llama-3.1-8B-Instruct", settings) == "hf_test"
    assert api_key_for("groq/llama-3.1-8b-instant", settings) == "gsk_test"
    assert api_key_for("ollama_chat/llama3.2:1b", settings) is None


def test_our_own_vllm_server_gets_its_url_and_key_and_no_one_else_does():
    settings = make_settings(inference_api_base="https://studora--inference.modal.run/v1",
                             inference_api_key="inference-test", groq_api_key="gsk_test")
    assert api_key_for("hosted_vllm/qwen3-8b", settings) == "inference-test"
    assert api_base_for("hosted_vllm/qwen3-8b", settings) == "https://studora--inference.modal.run/v1"
    assert api_base_for("groq/openai/gpt-oss-20b", settings) is None     # the URL never leaks to other providers
    assert api_key_for("groq/openai/gpt-oss-20b", settings) == "gsk_test"


def test_requests_to_our_vllm_server_carry_its_url(monkeypatch):
    calls = []
    monkeypatch.setattr(litellm, "completion", lambda **kwargs: calls.append(kwargs) or fake_response())
    settings = make_settings(llm_model="hosted_vllm/qwen3-8b", inference_api_base="https://example.modal.run/v1",
                             inference_api_key="inference-test")

    LLMClient(settings=settings).complete([{"role": "user", "content": "What makes ATP?"}])

    assert calls[0]["api_base"] == "https://example.modal.run/v1" and calls[0]["api_key"] == "inference-test"


def test_our_vllm_server_without_a_url_is_refused_before_anything_is_sent(monkeypatch):
    calls = []
    monkeypatch.setattr(litellm, "completion", lambda **kwargs: calls.append(kwargs) or fake_response())
    settings = make_settings(llm_model="hosted_vllm/qwen3-8b", inference_api_key="inference-test")

    with pytest.raises(ValueError, match="INFERENCE_API_BASE"):
        LLMClient(settings=settings).complete([{"role": "user", "content": "What makes ATP?"}])
    assert calls == []          # LiteLLM would otherwise send the key to api.openai.com


def test_no_key_when_the_token_is_not_set():
    assert api_key_for("huggingface/meta-llama/Llama-3.1-8B-Instruct", make_settings()) is None


def test_complete_sends_the_settings_and_returns_the_reply(monkeypatch):
    calls = []
    real_completion = litellm.completion

    def fake_completion(**kwargs):
        calls.append(kwargs)
        return real_completion(**kwargs, mock_response="Mitochondria make ATP [1].")

    monkeypatch.setattr(litellm, "completion", fake_completion)
    settings = make_settings(llm_model="ollama_chat/llama3.2:1b", llm_temperature=0.1)

    response = LLMClient(settings=settings).complete([{"role": "user", "content": "What makes ATP?"}])

    assert response.text == "Mitochondria make ATP [1]."
    assert response.model == "ollama_chat/llama3.2:1b"
    assert response.latency_seconds >= 0
    assert calls[0]["temperature"] == 0.1
    assert calls[0]["api_key"] is None
    assert "reasoning_effort" not in calls[0] and "api_base" not in calls[0]

def fake_response(prompt_details=None, completion_details=None, finish_reason="stop"):
    """A response shaped like LiteLLM's, built from the fields our client reads."""
    return SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content="no"), finish_reason=finish_reason)],
        usage=SimpleNamespace(
            prompt_tokens=89, completion_tokens=31,
            prompt_tokens_details=prompt_details, completion_tokens_details=completion_details,
        ),
        _hidden_params={"response_cost": 2.6e-05},
    )


def test_reads_reasoning_cached_tokens_and_truncation(monkeypatch):
    response = fake_response(
        prompt_details=SimpleNamespace(cached_tokens=64),
        completion_details=SimpleNamespace(reasoning_tokens=21),
        finish_reason="length",
    )
    monkeypatch.setattr(litellm, "completion", lambda **kwargs: response)

    result = LLMClient(settings=make_settings()).complete([{"role": "user", "content": "Is 9.11 > 9.9?"}])

    assert (result.completion_tokens, result.reasoning_tokens) == (31, 21)
    assert result.cached_prompt_tokens == 64
    assert result.finish_reason == "length"


def test_missing_usage_details_become_none(monkeypatch):
    monkeypatch.setattr(litellm, "completion", lambda **kwargs: fake_response())

    result = LLMClient(settings=make_settings()).complete([{"role": "user", "content": "Hi"}])

    assert result.reasoning_tokens is None
    assert result.cached_prompt_tokens is None

def test_overrides_and_response_format_are_sent(monkeypatch):
    class Schema(BaseModel):
        ok: bool

    calls = []

    def capture(**kwargs):
        calls.append(kwargs)
        return fake_response()

    monkeypatch.setattr(litellm, "completion", capture)
    client = LLMClient(
        model="groq/openai/gpt-oss-120b", settings=make_settings(llm_reasoning_effort="low"),
        reasoning_effort="medium", temperature=0.0, max_tokens=2000,
    )
    client.complete([{"role": "user", "content": "Judge this"}], response_format=Schema)

    sent = calls[0]
    assert (sent["model"], sent["reasoning_effort"], sent["temperature"], sent["max_tokens"]) == (
        "groq/openai/gpt-oss-120b", "medium", 0.0, 2000,
    )
    assert sent["response_format"] is Schema

def test_rate_limit_is_retried_then_succeeds(monkeypatch):
    attempts = []

    def flaky(**kwargs):
        attempts.append(kwargs)
        if len(attempts) == 1:
            raise litellm.RateLimitError(message="slow down", llm_provider="groq", model="m")
        return fake_response()

    monkeypatch.setattr(litellm, "completion", flaky)
    monkeypatch.setattr(time, "sleep", lambda seconds: None)

    result = LLMClient(settings=make_settings()).complete([{"role": "user", "content": "Hi"}])

    assert len(attempts) == 2
    assert result.text == "no"


def test_other_errors_are_not_retried(monkeypatch):
    attempts = []

    def broken(**kwargs):
        attempts.append(kwargs)
        raise ValueError("payment required")

    monkeypatch.setattr(litellm, "completion", broken)

    with pytest.raises(ValueError):
        LLMClient(settings=make_settings()).complete([{"role": "user", "content": "Hi"}])
    assert len(attempts) == 1

def chunk(content=None, finish_reason=None, usage=None, has_choice=True):
    """A streaming chunk shaped like LiteLLM's: a text delta, or the final usage-only chunk."""
    choice = SimpleNamespace(delta=SimpleNamespace(content=content), finish_reason=finish_reason)
    return SimpleNamespace(choices=[choice] if has_choice else [], usage=usage)


STREAM = [
    chunk("Mitochondria "),
    chunk(None),                                   # a reasoning-only chunk: no visible text
    chunk("make ATP [1]."),
    chunk(finish_reason="stop"),
    chunk(has_choice=False, usage=SimpleNamespace(
        prompt_tokens=120, completion_tokens=9, prompt_tokens_details=None,
        completion_tokens_details=SimpleNamespace(reasoning_tokens=3),
    )),
]


def streaming(chunks, calls):
    """A fake litellm.acompletion that records its arguments and returns the chunks as an async stream."""
    async def fake_acompletion(**kwargs):
        calls.append(kwargs)

        async def generate():
            for item in chunks:
                yield item

        return generate()

    return fake_acompletion


def collect(stream):
    """Run an async generator to the end and return everything it yielded."""
    async def gather():
        return [part async for part in stream]

    return asyncio.run(gather())


def test_stream_yields_text_pieces_then_the_full_response(monkeypatch):
    calls = []
    monkeypatch.setattr(litellm, "acompletion", streaming(STREAM, calls))

    *pieces, final = collect(LLMClient(settings=make_settings()).stream([{"role": "user", "content": "What makes ATP?"}]))

    assert pieces == ["Mitochondria ", "make ATP [1]."]
    assert final.text == "Mitochondria make ATP [1]."
    assert (final.prompt_tokens, final.completion_tokens, final.reasoning_tokens) == (120, 9, 3)
    assert final.finish_reason == "stop"
    assert final.first_token_seconds is not None
    assert calls[0]["stream"] is True
    assert calls[0]["stream_options"] == {"include_usage": True}


def test_stream_retries_a_rate_limit_while_opening(monkeypatch):
    failures = [litellm.RateLimitError(message="slow down", llm_provider="groq", model="m")]
    calls = []
    open_stream = streaming(STREAM, calls)

    async def flaky(**kwargs):
        if failures:
            raise failures.pop()
        return await open_stream(**kwargs)

    async def no_wait(seconds):
        pass

    monkeypatch.setattr(litellm, "acompletion", flaky)
    monkeypatch.setattr(asyncio, "sleep", no_wait)

    *pieces, final = collect(LLMClient(settings=make_settings()).stream([{"role": "user", "content": "Hi"}]))

    assert failures == []
    assert final.text == "Mitochondria make ATP [1]."

def test_a_model_given_explicitly_brings_its_own_reasoning_effort():
    settings = make_settings(llm_model="groq/openai/gpt-oss-20b", llm_reasoning_effort="low")
    assert LLMClient(settings=settings).reasoning_effort == "low"                       # the configured model's
    assert LLMClient("openai/other", settings).reasoning_effort is None                # not the configured model's
    assert LLMClient("openai/other", settings, reasoning_effort="high").reasoning_effort == "high"


def test_openai_models_get_the_openai_key():
    assert api_key_for("openai/any-model", make_settings(openai_api_key="sk-test", groq_api_key="gsk_test")) == "sk-test"


def test_every_finished_call_is_reported_once(monkeypatch):
    monkeypatch.setattr(litellm, "completion", lambda **kwargs: fake_response())
    monkeypatch.setattr(litellm, "acompletion", streaming(STREAM, []))
    heard = []
    client = LLMClient(settings=make_settings(), on_response=heard.append)

    completed = client.complete([{"role": "user", "content": "Hi"}])
    *_, streamed = collect(client.stream([{"role": "user", "content": "Hi"}]))

    assert heard == [completed, streamed]


def test_a_failing_report_never_breaks_the_call(monkeypatch):
    monkeypatch.setattr(litellm, "completion", lambda **kwargs: fake_response())

    def broken(response):
        raise RuntimeError("Firestore is down")

    assert LLMClient(settings=make_settings(), on_response=broken).complete([{"role": "user", "content": "Hi"}]).text == "no"


def groq_error(message: str) -> litellm.BadRequestError:
    return litellm.BadRequestError(message=message, model="groq/x", llm_provider="groq")


def raised_from(original: Exception, mapped: Exception) -> Exception:
    """Raise `mapped` while handling `original`, the way LiteLLM maps a provider error, and return it."""
    try:
        try:
            raise original
        except Exception:
            raise mapped
    except Exception as error:
        return error


def test_a_json_rejection_is_recognised_by_groqs_message_alone():
    assert json_rejected(groq_error("GroqException - Failed to validate JSON. Please adjust your prompt."))


def test_a_json_rejection_is_recognised_by_the_code_on_the_original_error():
    original = RuntimeError('{"error":{"code":"json_validate_failed","failed_generation":""}}')
    assert json_rejected(raised_from(original, groq_error("GroqException - something else")))


def test_other_bad_requests_are_not_json_rejections():
    original = RuntimeError('{"error":{"code":"context_length_exceeded"}}')
    assert not json_rejected(raised_from(original, groq_error("GroqException - prompt too long")))
