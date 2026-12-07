import pytest

from app.core.config import get_settings


@pytest.fixture(autouse=True)
def fresh_settings(monkeypatch):
    """Settings are cached; clear the cache around each test so environment changes take effect and don't leak.

    API tests use dev tokens, whatever AUTH_MODE your .env sets; a test can still override it with setenv.
    """
    monkeypatch.setenv("AUTH_MODE", "dev")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()