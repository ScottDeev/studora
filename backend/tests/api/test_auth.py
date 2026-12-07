import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.core.auth import FirebaseTokenVerifier, get_token_verifier


def get_me(token: str | None):
    headers = {"Authorization": f"Bearer {token}"} if token is not None else {}
    return TestClient(create_app()).get("/api/v1/me", headers=headers)


def test_missing_token_is_401_with_bearer_challenge():
    response = get_me(None)
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_dev_token_identifies_the_user():
    assert get_me("dev:alice").json() == {"id": "alice", "tier": "free"}


def test_dev_token_can_carry_the_premium_tier():
    assert get_me("dev:bob:premium").json()["tier"] == "premium"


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
    assert response.json() == {"id": "firebaseUid123", "tier": "free"}