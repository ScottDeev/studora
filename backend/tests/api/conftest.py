import pytest

from app.core.config import Settings, get_settings
from app.api.rate_limits import get_model_limiter, get_request_limiter
from app.repositories.feedback import get_feedback_repository
from app.repositories.usage import get_usage_repository
from app.repositories.usage_counters import get_usage_counter_repository
from app.repositories.users import get_user_repository


@pytest.fixture(autouse=True)
def fresh_settings(monkeypatch):
    """Settings are cached; clear the cache around each test so environment changes take effect and don't leak.

    API tests ignore backend/.env entirely: limits, models or keys you set for running the app must never change
    a test's result. They use dev tokens and in-memory storage, so they can never reach real Firebase.
    A test can still change any setting with setenv.
    """
    monkeypatch.setitem(Settings.model_config, "env_file", None)
    monkeypatch.setenv("AUTH_MODE", "dev")
    monkeypatch.setenv("DATA_BACKEND", "memory")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture(autouse=True)
def fresh_usage():
    """Each test starts with no usage, no usage records, nobody's tier set, no feedback and no rate-limit history: in-memory stores live as long as the app."""
    for cached in (get_usage_counter_repository, get_usage_repository, get_user_repository, get_feedback_repository,
                   get_request_limiter, get_model_limiter):
        cached.cache_clear()
    yield
    for cached in (get_usage_counter_repository, get_usage_repository, get_user_repository, get_feedback_repository,
                   get_request_limiter, get_model_limiter):
        cached.cache_clear()
