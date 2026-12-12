from datetime import UTC, datetime, timedelta

import pytest
from starlette.requests import Request

from app.api.dependencies import get_learning_llm
from app.core.auth import CurrentUser
from app.core.config import Settings, get_settings
from app.llm.client import LLMResponse
from app.repositories.usage import FirestoreUsageRepository, InMemoryUsageRepository, UsageRecord
from app.services.usage import summarize_usage, usage_recorder


@pytest.fixture(autouse=True)
def models(monkeypatch):
    """Known models and prices, whatever backend/.env says: settings come from these variables only."""
    monkeypatch.setitem(Settings.model_config, "env_file", None)     # don't read backend/.env
    for name in Settings.model_fields:
        monkeypatch.delenv(name.upper(), raising=False)              # nor its copy in the environment
    monkeypatch.setenv("LLM_MODEL", "groq/openai/gpt-oss-20b")
    monkeypatch.setenv("LLM_INPUT_PRICE_PER_MILLION", "0.10")
    monkeypatch.setenv("LLM_OUTPUT_PRICE_PER_MILLION", "0.50")
    monkeypatch.setenv("DATA_BACKEND", "memory")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def response(model="groq/openai/gpt-oss-20b", cost=None) -> LLMResponse:
    return LLMResponse(text="ATP", model=model, prompt_tokens=2000, completion_tokens=400, latency_seconds=1.2345,
                       cost_usd=cost)


def record(tier="free", request_type="chat", user="alice", cost=0.001, latency=1000, at=None) -> UsageRecord:
    return UsageRecord(id=f"{user}-{request_type}-{latency}", user_id=user, model_tier=tier, provider="groq",
                       model="groq/openai/gpt-oss-20b", request_type=request_type, input_tokens=2000,
                       output_tokens=400, latency_ms=latency, estimated_cost=cost,
                       created_at=at or datetime(2026, 12, 12, 10, tzinfo=UTC))


def test_a_call_becomes_a_record_costed_at_our_configured_prices():
    usage = InMemoryUsageRepository()
    usage_recorder(CurrentUser(id="alice"), "quiz", usage)(response(cost=9.99))
    [saved] = usage.records
    assert (saved.user_id, saved.model_tier, saved.provider, saved.model, saved.request_type) == (
        "alice", "free", "groq", "groq/openai/gpt-oss-20b", "quiz")
    assert (saved.input_tokens, saved.output_tokens, saved.latency_ms) == (2000, 400, 1234)
    assert saved.estimated_cost == pytest.approx(0.0004)        # 2000 × $0.10/M + 400 × $0.50/M, not LiteLLM's 9.99


def test_without_configured_prices_litellms_estimate_is_used(monkeypatch):
    monkeypatch.delenv("LLM_INPUT_PRICE_PER_MILLION")
    get_settings.cache_clear()
    usage = InMemoryUsageRepository()
    usage_recorder(CurrentUser(id="alice"), "chat", usage)(response(cost=0.002))
    assert usage.records[0].estimated_cost == 0.002


def test_a_premium_user_without_a_premium_model_is_recorded_on_the_free_tier():
    usage = InMemoryUsageRepository()
    usage_recorder(CurrentUser(id="bob", tier="premium"), "chat", usage)(response())
    assert usage.records[0].model_tier == "free"                 # the tier whose model actually answered


def test_learning_tool_calls_are_recorded_under_the_tools_name(monkeypatch):
    usage = InMemoryUsageRepository()
    request = Request({"type": "http", "path": "/api/v1/learning-tools/flashcards", "headers": []})
    client = get_learning_llm(request, CurrentUser(id="alice"), usage)
    client.on_response(response())
    assert usage.records[0].request_type == "flashcards"


def test_the_report_totals_each_tier_and_request_type():
    lines = summarize_usage([
        record(request_type="chat", user="alice", cost=0.001, latency=900),
        record(request_type="chat", user="bob", cost=0.003, latency=1500),
        record(request_type="chat", user="bob", cost=None, latency=1100),
        record(request_type="quiz", user="alice", cost=0.01, latency=8000),
    ])
    assert [(line.request_type, line.calls, line.users) for line in lines] == [("quiz", 1, 1), ("chat", 3, 2)]
    chat = lines[1]
    assert (chat.input_tokens, chat.output_tokens, chat.median_latency_ms) == (6000, 1200, 1100)
    assert (chat.estimated_cost, chat.calls_without_cost) == (pytest.approx(0.004), 1)


@pytest.fixture(params=["memory", pytest.param("firestore", marks=pytest.mark.integration)])
def repository(request):
    if request.param == "memory":
        return InMemoryUsageRepository()
    return FirestoreUsageRepository(request.getfixturevalue("firestore_client"))


def test_records_are_read_back_from_a_start_time_oldest_first(repository):
    start = datetime(2026, 12, 12, tzinfo=UTC)
    newer = record(user="bob", at=start + timedelta(hours=2))
    older = record(user="alice", at=start + timedelta(hours=1))
    repository.add(newer)
    repository.add(older)
    repository.add(record(user="carol", at=start - timedelta(hours=1)))     # before the start: left out
    assert repository.since(start) == [older, newer]
