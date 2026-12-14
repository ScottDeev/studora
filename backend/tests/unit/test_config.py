from app.core.config import Settings


def test_an_empty_value_means_not_set(monkeypatch):
    monkeypatch.setenv("LLM_INPUT_PRICE_PER_MILLION", "")
    monkeypatch.setenv("LLM_REASONING_EFFORT", "")
    monkeypatch.setenv("GROQ_API_KEY", "")
    settings = Settings(_env_file=None)
    assert settings.llm_input_price_per_million is None
    assert settings.llm_reasoning_effort is None
    assert settings.groq_api_key is None


def test_a_set_value_is_still_read(monkeypatch):
    monkeypatch.setenv("LLM_INPUT_PRICE_PER_MILLION", "0.17")
    assert Settings(_env_file=None).llm_input_price_per_million == 0.17
