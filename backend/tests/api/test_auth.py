import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.core.auth import FirebaseTokenVerifier, get_token_verifier
from app.core.config import get_settings


@pytest.fixture(autouse=True)
def models(monkeypatch):
    """Known models for both tiers, whatever backend/.env says."""
    monkeypatch.setenv("LLM_MODEL", "groq/openai/gpt-oss-20b")
    monkeypatch.setenv("PREMIUM_LLM_MODEL", "openai/premium-model")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def get_me(token: str | None):
    headers = {"Authorization": f"Bearer {token}"} if token is not None else {}
    return TestClient(create_app()).get("/api/v1/me", headers=headers)


def test_missing_token_is_401_with_bearer_challenge():
    response = get_me(None)
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_dev_token_identifies_the_user():
    assert get_me("dev:alice").json() == {"id": "alice", "tier": "free", "model": "gpt-oss-20b"}


def test_dev_token_can_carry_the_premium_tier():
    assert get_me("dev:bob:premium").json() == {"id": "bob", "tier": "premium", "model": "premium-model"}


@pytest.mark.parametrize("token", ["alice", "dev:", "dev:alice:admin", "dev:al ice"])
def test_malformed_tokens_are_rejected_without_saying_why(token):
    response = get_me(token)
    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid token"


def test_dev_auth_refuses_to_start_in_production(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("AUTH_MODE", "dev")
    with pytest.raises(RuntimeError, match="not allowed"):
        create_app()

def test_a_firebase_verified_user_reaches_the_endpoint():

    app = create_app()
    app.dependency_overrides[get_token_verifier] = lambda: FirebaseTokenVerifier(
        app=None, verify_id_token=lambda token, app: {"uid": "firebaseUid123"}
    )
    response = TestClient(app).get("/api/v1/me", headers={"Authorization": "Bearer any-token"})
    assert response.json() == {"id": "firebaseUid123", "tier": "free", "model": "gpt-oss-20b"}


def test_a_firebase_users_tier_comes_from_our_records():
    app = create_app()
    app.dependency_overrides[get_token_verifier] = lambda: FirebaseTokenVerifier(
        app=None, verify_id_token=lambda token, app: {"uid": "paid1"},
        tier_of=lambda uid: "premium" if uid == "paid1" else "free",
    )
    response = TestClient(app).get("/api/v1/me", headers={"Authorization": "Bearer any-token"})
    assert response.json()["tier"] == "premium"