import pytest

from app.core.config import get_settings


@pytest.fixture(autouse=True)
def fresh_settings():
    """Settings are cached; clear the cache around each test so environment changes take effect and don't leak."""
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()