import pytest

from app.learning.outline import Concept, Subtopic, Topic
from app.rag.answering import Citation
from app.repositories.outlines import FirestoreOutlineRepository, InMemoryOutlineRepository, new_outline

CITATION = Citation(number=1, document_id="d1", document_name="cells.pdf", page_start=11, page_end=12, chunk_index=15,
                    text="Mitochondria make ATP.")
TOPICS = [Topic(title="Cell energy", subtopics=[
    Subtopic(title="Mitochondria", concepts=[Concept(term="ATP", meaning="Made by mitochondria.")], sources=[CITATION]),
])]


@pytest.fixture(params=["memory", pytest.param("firestore", marks=pytest.mark.integration)])
def repository(request):
    """Every test runs against both implementations: they must behave the same."""
    if request.param == "memory":
        return InMemoryOutlineRepository()
    return FirestoreOutlineRepository(request.getfixturevalue("firestore_client"))


def test_an_outline_survives_a_round_trip(repository):
    saved = repository.save(new_outline("alice", "bio", None, TOPICS, ["d2", "d1"]))
    loaded = repository.get("alice", saved.id)
    assert loaded == saved
    assert loaded.topics[0].subtopics[0].sources == [CITATION]
    assert loaded.document_ids == ["d1", "d2"]


def test_saving_the_same_course_and_topic_again_replaces_it(repository):
    first = repository.save(new_outline("alice", "bio", "Cell Energy", TOPICS, ["d1"]))
    second = repository.save(new_outline("alice", "bio", " cell  energy ", [], ["d1", "d2"]))
    whole_course = repository.save(new_outline("alice", "bio", None, TOPICS, ["d1"]))

    assert second.id == first.id and whole_course.id != first.id
    assert [o.id for o in repository.for_course("alice", "bio")] == [whole_course.id, second.id]   # newest first
    assert repository.get("alice", first.id).document_ids == ["d1", "d2"]


def test_owners_and_courses_never_see_each_others_outlines(repository):
    saved = repository.save(new_outline("alice", "bio", None, TOPICS, ["d1"]))
    repository.save(new_outline("alice", "chem", None, TOPICS, ["d9"]))
    repository.save(new_outline("bob", "bio", None, TOPICS, ["d1"]))     # same course id, different owner

    assert [o.id for o in repository.for_course("alice", "bio")] == [saved.id]
    assert repository.get("bob", saved.id) is None
    assert repository.delete("bob", saved.id) is False
    assert repository.get("alice", saved.id) == saved


def test_delete_removes_it_for_its_owner(repository):
    saved = repository.save(new_outline("alice", "bio", None, TOPICS, ["d1"]))
    assert repository.delete("alice", saved.id) is True
    assert repository.get("alice", saved.id) is None
    assert repository.delete("alice", saved.id) is False