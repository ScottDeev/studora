import pytest

from app.core.config import get_settings


@pytest.fixture(autouse=True)
def fresh_settings(monkeypatch):
    """Settings are cached; clear the cache around each test so environment changes take effect and don't leak.

    API tests use dev tokens and in-memory storage, whatever your .env sets: they must never reach real Firebase.
    A test can still override either with setenv.
    """
    monkeypatch.setenv("AUTH_MODE", "dev")
    monkeypatch.setenv("DATA_BACKEND", "memory")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()