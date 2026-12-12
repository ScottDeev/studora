import pytest
from firebase_admin import auth

from app.core.auth import FirebaseTokenVerifier, InvalidTokenError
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


def test_the_tier_is_looked_up_by_the_verified_uid():
    asked = []
    verifier = FirebaseTokenVerifier(app=None, verify_id_token=lambda token, app: {"uid": "abc", "tier": "free"},
                                     tier_of=lambda uid: asked.append(uid) or "premium")
    assert verifier.verify("token").tier == "premium"
    assert asked == ["abc"]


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
