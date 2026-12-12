import pytest

from app.repositories.users import InMemoryUserRepository
from app.services.tiers import UnknownUser, change_tier, resolve_user

ACCOUNTS = {"ada@uni.edu": "uid-ada"}


def lookup(email: str) -> str | None:
    return ACCOUNTS.get(email)


def test_an_email_address_is_looked_up_and_anything_else_is_a_uid():
    assert resolve_user(" ada@uni.edu ", lookup) == "uid-ada"
    assert resolve_user("uid-bob", lookup) == "uid-bob"


def test_an_unknown_email_address_is_an_error_and_changes_nothing():
    users = InMemoryUserRepository()
    with pytest.raises(UnknownUser, match="No Studora account uses nobody@uni.edu"):
        change_tier("nobody@uni.edu", "premium", users, lookup)
    assert users.profiles == {}


def test_a_change_says_what_the_tier_was_before():
    users = InMemoryUserRepository()
    up = change_tier("ada@uni.edu", "premium", users, lookup)
    down = change_tier("uid-ada", "free", users, lookup)

    assert (up.user_id, up.before, up.after, up.changed) == ("uid-ada", "free", "premium", True)
    assert (down.before, down.after) == ("premium", "free")
    assert users.tier("uid-ada") == "free"


def test_setting_the_tier_a_user_already_has_writes_nothing():
    users = InMemoryUserRepository()
    users.set_tier("uid-ada", "premium")
    written_at = users.profiles["uid-ada"].updated_at

    change = change_tier("ada@uni.edu", "premium", users, lookup)

    assert change.changed is False
    assert users.profiles["uid-ada"].updated_at == written_at   # "premium since" stays true
