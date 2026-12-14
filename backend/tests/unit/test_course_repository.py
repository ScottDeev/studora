import pytest

from app.repositories.courses import FirestoreCourseRepository, InMemoryCourseRepository


@pytest.fixture(params=["memory", pytest.param("firestore", marks=pytest.mark.integration)])
def repository(request):
    """Every test runs against both implementations: they must behave the same."""
    if request.param == "memory":
        return InMemoryCourseRepository()
    return FirestoreCourseRepository(request.getfixturevalue("firestore_client"))


def test_created_course_can_be_read_back_by_its_owner(repository):
    course = repository.create("alice", "Biology", "Cells")
    assert repository.get("alice", course.id) == course
    assert repository.for_owner("alice") == [course]
    assert course.created_at == course.updated_at


def test_owners_never_see_each_others_courses(repository):
    course = repository.create("alice", "Biology")
    assert repository.get("bob", course.id) is None
    assert repository.for_owner("bob") == []
    assert repository.delete("bob", course.id) is False
    assert repository.get("alice", course.id) == course


def test_delete_removes_the_course(repository):
    course = repository.create("alice", "Biology")
    assert repository.delete("alice", course.id) is True
    assert repository.get("alice", course.id) is None
    assert repository.delete("alice", course.id) is False


def test_ids_are_unique(repository):
    assert repository.create("alice", "A").id != repository.create("alice", "B").id


def test_a_missing_course_is_none(repository):
    assert repository.get("alice", "no-such-course") is None

def test_update_changes_only_the_given_fields_for_the_owner(repository):
    course = repository.create("alice", "Biology", "Cells")

    renamed = repository.update("alice", course.id, title="Biology 101")

    assert (renamed.title, renamed.description) == ("Biology 101", "Cells")
    assert renamed.updated_at > course.updated_at and renamed.created_at == course.created_at
    assert repository.get("alice", course.id) == renamed
    cleared = repository.update("alice", course.id, description="")
    assert (cleared.title, cleared.description) == ("Biology 101", "")


def test_nobody_else_can_update_a_course(repository):
    course = repository.create("alice", "Biology")
    assert repository.update("bob", course.id, title="Mine now") is None
    assert repository.update("alice", "no-such-course", title="x") is None
    assert repository.get("alice", course.id).title == "Biology"
