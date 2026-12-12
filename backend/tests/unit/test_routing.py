import pytest

from app.core.config import Settings
from app.llm.routing import client_for, display_name, route_for


@pytest.fixture(autouse=True)
def isolate_from_environment(monkeypatch):
    """Importing litellm copies backend/.env into os.environ; clear every setting so tests see only their arguments."""
    for name in Settings.model_fields:
        monkeypatch.delenv(name.upper(), raising=False)


def settings(**overrides) -> Settings:
    fields = {"llm_model": "groq/openai/gpt-oss-20b", "llm_reasoning_effort": "low"}
    return Settings(_env_file=None, **(fields | overrides))


def test_free_users_get_the_open_weight_model():
    assert route_for("free", settings(premium_llm_model="openai/premium-model")).model == "groq/openai/gpt-oss-20b"


def test_premium_users_get_the_premium_model_with_its_own_reasoning_effort():
    client = client_for("premium", settings=settings(premium_llm_model="openai/premium-model"), max_tokens=4000)
    assert (client.model, client.reasoning_effort, client.max_tokens) == ("openai/premium-model", None, 4000)


def test_premium_users_get_the_free_model_when_no_premium_model_is_configured():
    route = route_for("premium", settings())
    assert (route.tier, route.model, route.reasoning_effort) == ("free", "groq/openai/gpt-oss-20b", "low")


def test_the_display_name_leaves_out_who_serves_the_model():
    assert display_name("groq/openai/gpt-oss-20b") == "gpt-oss-20b"
    assert display_name("ollama_chat/llama3.2:1b") == "llama3.2:1b"
