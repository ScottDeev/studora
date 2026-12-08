import pytest

from app.rag.answering import Citation
from app.repositories.conversations import (
    AnswerDetails,
    FirestoreConversationRepository,
    InMemoryConversationRepository,
)


@pytest.fixture(params=["memory", pytest.param("firestore", marks=pytest.mark.integration)])
def repository(request):
    """Every test runs against both implementations: they must behave the same."""
    if request.param == "memory":
        return InMemoryConversationRepository()
    return FirestoreConversationRepository(request.getfixturevalue("firestore_client"))

def test_messages_are_kept_in_order_and_move_the_conversation_up(repository):
    repository = InMemoryConversationRepository()
    conversation = repository.create("alice", "bio", "ATP")
    repository.add_message("alice", conversation.id, "user", "What makes ATP?")
    reply = repository.add_message("alice", conversation.id, "assistant", "Mitochondria [1].",
                                   AnswerDetails(model_used="fake", model_tier="free"))
    assert [m.role for m in repository.messages("alice", conversation.id)] == ["user", "assistant"]
    assert repository.get("alice", conversation.id).updated_at == reply.created_at


def test_owners_never_see_each_others_conversations(repository):
    repository = InMemoryConversationRepository()
    conversation = repository.create("alice", None, "ATP")
    repository.add_message("alice", conversation.id, "user", "Hi")
    assert repository.get("bob", conversation.id) is None
    assert repository.for_owner("bob") == []
    assert repository.messages("bob", conversation.id) == []
    with pytest.raises(LookupError):
        repository.add_message("bob", conversation.id, "user", "sneaky")


def test_listing_can_be_narrowed_to_one_course(repository):
    repository = InMemoryConversationRepository()
    biology = repository.create("alice", "bio", "ATP")
    repository.create("alice", "chem", "Bonds")
    assert repository.for_owner("alice", "bio") == [biology]
    assert len(repository.for_owner("alice")) == 2

def test_delete_removes_the_conversation_and_its_messages_for_its_owner_only(repository):
    repository = InMemoryConversationRepository()
    conversation = repository.create("alice", "bio", "ATP")
    repository.add_message("alice", conversation.id, "user", "What makes ATP?")

    assert repository.delete("bob", conversation.id) is False
    assert repository.delete("alice", conversation.id) is True
    assert repository.get("alice", conversation.id) is None
    assert repository.messages("alice", conversation.id) == []
    assert repository.delete("alice", conversation.id) is False

def test_answer_details_and_citations_survive_a_round_trip(repository):
    conversation = repository.create("alice", "bio", "ATP")
    citation = Citation(number=1, document_id="d1", document_name="cells.pdf", page_start=11, page_end=12, chunk_index=15)
    details = AnswerDetails(model_used="groq/openai/gpt-oss-20b", model_tier="free", source_references=[citation],
                            invalid_citations=[7], search_query="Where are mitochondria found?")
    reply = repository.add_message("alice", conversation.id, "assistant", "In cells [1].", details)
    assert repository.messages("alice", conversation.id) == [reply]


def test_messages_from_another_conversation_stay_apart(repository):
    first = repository.create("alice", "bio", "ATP")
    second = repository.create("alice", "bio", "Ribosomes")
    repository.add_message("alice", first.id, "user", "What makes ATP?")
    repository.add_message("alice", second.id, "user", "What do ribosomes do?")
    assert [m.content for m in repository.messages("alice", second.id)] == ["What do ribosomes do?"]
    repository.delete("alice", first.id)
    assert len(repository.messages("alice", second.id)) == 1


@pytest.mark.integration
def test_a_message_for_a_conversation_deleted_meanwhile_is_not_written(firestore_client):
    repository = FirestoreConversationRepository(firestore_client)
    conversation = repository.create("alice", "bio", "ATP")
    repository.conversations.document(conversation.id).delete()
    repository.get = lambda owner_id, conversation_id: conversation   # the ownership check ran just before the delete

    with pytest.raises(LookupError):
        repository.add_message("alice", conversation.id, "user", "What makes ATP?")
    assert list(repository.messages_collection.stream()) == []      # the batch wrote nothing, not half