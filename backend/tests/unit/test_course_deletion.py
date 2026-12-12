import pytest

from app.repositories.conversations import InMemoryConversationRepository
from app.repositories.courses import InMemoryCourseRepository
from app.repositories.documents import InMemoryDocumentRepository, new_document
from app.repositories.outlines import InMemoryOutlineRepository, new_outline
from app.services.courses import delete_course
from app.storage import LocalFileStorage
from tests.fakes import FakeStore


class Setup:
    """Alice has two courses and Bob has one, each with a document (file and chunks), a conversation and an outline."""

    def __init__(self, tmp_path):
        self.courses = InMemoryCourseRepository()
        self.documents = InMemoryDocumentRepository()
        self.conversations = InMemoryConversationRepository()
        self.outlines = InMemoryOutlineRepository()
        self.storage = LocalFileStorage(tmp_path)
        self.store = FakeStore()
        self.biology = self.add_course("alice", "Biology")
        self.chemistry = self.add_course("alice", "Chemistry")
        self.bobs = self.add_course("bob", "Biology")
        self.general = self.conversations.create("alice", None, "No course")

    def add_course(self, owner_id, title):
        course = self.courses.create(owner_id, title)
        document = self.documents.add(new_document(owner_id, course.id, f"doc-{course.id}", "notes.pdf", 4))
        self.storage.save(document.storage_path, b"%PDF")
        self.store.chunks[(owner_id, document.id)] = ["chunk"]
        self.conversations.create(owner_id, course.id, "Chat")
        self.outlines.save(new_outline(owner_id, course.id, None, [], [document.id]))
        return course

    def delete(self, owner_id, course_id):
        return delete_course(owner_id, course_id, courses=self.courses, documents=self.documents,
                             conversations=self.conversations, outlines=self.outlines, storage=self.storage,
                             store=self.store)


@pytest.fixture
def setup(tmp_path):
    return Setup(tmp_path)


def test_deleting_a_course_removes_everything_in_it(setup):
    document = setup.documents.for_owner("alice", setup.biology.id)[0]

    assert setup.delete("alice", setup.biology.id) is True

    assert setup.courses.get("alice", setup.biology.id) is None
    assert setup.documents.for_owner("alice", setup.biology.id) == []
    assert setup.conversations.for_owner("alice", setup.biology.id) == []
    assert setup.outlines.for_course("alice", setup.biology.id) == []
    assert ("alice", document.id) not in setup.store.chunks
    with pytest.raises(FileNotFoundError):
        setup.storage.read(document.storage_path)


def test_other_courses_and_other_owners_are_untouched(setup):
    setup.delete("alice", setup.biology.id)

    assert len(setup.documents.for_owner("alice", setup.chemistry.id)) == 1
    assert len(setup.conversations.for_owner("alice", setup.chemistry.id)) == 1
    assert len(setup.outlines.for_course("alice", setup.chemistry.id)) == 1
    assert len(setup.outlines.for_course("bob", setup.bobs.id)) == 1
    assert setup.conversations.get("alice", setup.general.id) is not None
    assert len(setup.documents.for_owner("bob")) == 1
    assert len(setup.store.chunks) == 2


def test_someone_elses_course_is_not_deleted(setup):
    assert setup.delete("alice", setup.bobs.id) is False
    assert setup.courses.get("bob", setup.bobs.id) is not None
    assert len(setup.documents.for_owner("bob")) == 1