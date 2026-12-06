import pytest

from app.repositories.conversations import AnswerDetails, InMemoryConversationRepository


def test_messages_are_kept_in_order_and_move_the_conversation_up():
    repository = InMemoryConversationRepository()
    conversation = repository.create("alice", "bio", "ATP")
    repository.add_message("alice", conversation.id, "user", "What makes ATP?")
    reply = repository.add_message("alice", conversation.id, "assistant", "Mitochondria [1].",
                                   AnswerDetails(model_used="fake", model_tier="free"))
    assert [m.role for m in repository.messages("alice", conversation.id)] == ["user", "assistant"]
    assert repository.get("alice", conversation.id).updated_at == reply.created_at


def test_owners_never_see_each_others_conversations():
    repository = InMemoryConversationRepository()
    conversation = repository.create("alice", None, "ATP")
    repository.add_message("alice", conversation.id, "user", "Hi")
    assert repository.get("bob", conversation.id) is None
    assert repository.for_owner("bob") == []
    assert repository.messages("bob", conversation.id) == []
    with pytest.raises(LookupError):
        repository.add_message("bob", conversation.id, "user", "sneaky")


def test_listing_can_be_narrowed_to_one_course():
    repository = InMemoryConversationRepository()
    biology = repository.create("alice", "bio", "ATP")
    repository.create("alice", "chem", "Bonds")
    assert repository.for_owner("alice", "bio") == [biology]
    assert len(repository.for_owner("alice")) == 2

def test_delete_removes_the_conversation_and_its_messages_for_its_owner_only():
    repository = InMemoryConversationRepository()
    conversation = repository.create("alice", "bio", "ATP")
    repository.add_message("alice", conversation.id, "user", "What makes ATP?")

    assert repository.delete("bob", conversation.id) is False
    assert repository.delete("alice", conversation.id) is True
    assert repository.get("alice", conversation.id) is None
    assert repository.messages("alice", conversation.id) == []
    assert repository.delete("alice", conversation.id) is False