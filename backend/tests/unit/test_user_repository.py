import pytest

from app.repositories.users import FirestoreUserRepository, InMemoryUserRepository


@pytest.fixture(params=["memory", pytest.param("firestore", marks=pytest.mark.integration)])
def repository(request):
    """Every test runs against both implementations: they must behave the same."""
    if request.param == "memory":
        return InMemoryUserRepository()
    return FirestoreUserRepository(request.getfixturevalue("firestore_client"))


def test_everyone_is_free_until_their_tier_is_set(repository):
    assert repository.tier("alice") == "free"


def test_a_set_tier_is_kept_per_user_and_can_be_changed(repository):
    repository.set_tier("alice", "premium")
    assert (repository.tier("alice"), repository.tier("bob")) == ("premium", "free")
    repository.set_tier("alice", "free")
    assert repository.tier("alice") == "free"


def test_users_can_be_listed_by_tier_most_recent_change_first(repository):
    repository.set_tier("alice", "premium")
    repository.set_tier("bob", "premium")
    repository.set_tier("carol", "free")
    assert [profile.id for profile in repository.with_tier("premium")] == ["bob", "alice"]
    repository.set_tier("bob", "free")
    assert [profile.id for profile in repository.with_tier("premium")] == ["alice"]
    assert sorted(profile.id for profile in repository.with_tier("free")) == ["bob", "carol"]
