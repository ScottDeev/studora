import pytest
from firebase_admin import auth

from app.core.auth import FirebaseTokenVerifier, InvalidTokenError, check_auth_config
from app.core.config import Settings


def verifier_returning(claims=None, error=None) -> FirebaseTokenVerifier:
    """A verifier whose Admin SDK call is replaced: it returns these claims or raises this error."""
    def verify_id_token(token, app):
        if error is not None:
            raise error
        return claims

    return FirebaseTokenVerifier(app=None, verify_id_token=verify_id_token)


def test_a_valid_token_gives_the_firebase_uid_as_the_user_id():
    user = verifier_returning({"uid": "Xy7abc123DEF", "email": "a@example.com"}).verify("token")
    assert (user.id, user.tier) == ("Xy7abc123DEF", "free")


def test_a_tier_claim_in_the_token_is_ignored():
    user = verifier_returning({"uid": "abc", "tier": "premium"}).verify("token")
    assert user.tier == "free"


@pytest.mark.parametrize("error", [
    auth.InvalidIdTokenError("bad signature"),
    auth.ExpiredIdTokenError("expired", cause=None),
    ValueError("empty token"),
])
def test_rejected_tokens_become_invalid_token_errors(error):
    with pytest.raises(InvalidTokenError):
        verifier_returning(error=error).verify("token")


@pytest.mark.parametrize("uid", ["", "../alice", "a b", "x" * 129])
def test_a_uid_that_isnt_safe_as_an_owner_id_is_rejected(uid):
    with pytest.raises(InvalidTokenError):
        verifier_returning({"uid": uid}).verify("token")


def firebase_settings(**changes) -> Settings:
    """Firebase-mode settings built only from these values: no .env file, and nothing from the environment."""
    values = {"firebase_project_id": None, "firebase_credentials_path": None, **changes}
    return Settings(_env_file=None, auth_mode="firebase", **values)


def test_firebase_mode_needs_a_project_and_credentials():
    with pytest.raises(RuntimeError, match="needs FIREBASE_PROJECT_ID"):
        check_auth_config(firebase_settings(firebase_project_id="studora"))


def test_firebase_mode_needs_the_credentials_file_to_exist(tmp_path):
    with pytest.raises(RuntimeError, match="does not point to a file"):
        check_auth_config(firebase_settings(firebase_project_id="studora",
                                            firebase_credentials_path=tmp_path / "missing.json"))


def test_firebase_mode_with_both_settings_starts(tmp_path):
    key_file = tmp_path / "key.json"
    key_file.write_text("{}")
    check_auth_config(firebase_settings(firebase_project_id="studora", firebase_credentials_path=key_file))