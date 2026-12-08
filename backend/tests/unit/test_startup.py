import pytest

from app.core.config import Settings
from app.core.startup import check_settings


def settings(**changes) -> Settings:
    """Settings built only from these values: no .env file, and nothing from the environment."""
    values = {"environment": "development", "auth_mode": "dev", "data_backend": "memory",
              "firebase_project_id": None, "firebase_credentials_path": None, **changes}
    return Settings(_env_file=None, **values)


@pytest.fixture
def key_file(tmp_path):
    path = tmp_path / "key.json"
    path.write_text("{}")
    return path


def test_local_defaults_start():
    check_settings(settings())


@pytest.mark.parametrize("unsafe, message", [
    ({"auth_mode": "dev"}, "AUTH_MODE=dev is not allowed"),
    ({"auth_mode": "firebase", "data_backend": "memory"}, "DATA_BACKEND=memory is not allowed"),
])
def test_production_refuses_dev_auth_and_memory_storage(unsafe, message, key_file):
    production = settings(environment="production", firebase_project_id="studora",
                          firebase_credentials_path=key_file, **unsafe)
    with pytest.raises(RuntimeError, match=message):
        check_settings(production)


@pytest.mark.parametrize("firebase_part", [{"auth_mode": "firebase"}, {"data_backend": "firestore"}])
def test_firebase_auth_or_storage_needs_a_project_and_credentials(firebase_part, tmp_path):
    with pytest.raises(RuntimeError, match="needs FIREBASE_PROJECT_ID"):
        check_settings(settings(firebase_project_id="studora", **firebase_part))
    with pytest.raises(RuntimeError, match="does not point to a file"):
        check_settings(settings(firebase_project_id="studora", firebase_credentials_path=tmp_path / "missing.json",
                                **firebase_part))


def test_production_with_firebase_auth_and_firestore_starts(key_file):
    check_settings(settings(environment="production", auth_mode="firebase", data_backend="firestore",
                            firebase_project_id="studora", firebase_credentials_path=key_file))