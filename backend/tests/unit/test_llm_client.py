import litellm
import pytest

from app.core.config import Settings
from app.llm.client import LLMClient, api_key_for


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
    assert "reasoning_effort" not in calls[0]