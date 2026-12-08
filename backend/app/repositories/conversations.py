"""Conversations and their messages: what's stored, the storage interface, and an in-memory backend."""
from datetime import UTC, datetime
from typing import Literal, Protocol
from google.api_core.exceptions import NotFound
from google.cloud.firestore import Client
from google.cloud.firestore_v1.base_query import FieldFilter
from pydantic import BaseModel

from app.core.auth import Tier
from app.rag.answering import Citation
from app.repositories.ids import new_id
from app.repositories.fields import from_fields, to_fields

Role = Literal["user", "assistant"]


class Conversation(BaseModel):
    """A chat thread. It belongs to one owner and, optionally, one course; its course never changes."""

    id: str
    owner_id: str
    course_id: str | None
    title: str
    created_at: datetime
    updated_at: datetime


class AnswerDetails(BaseModel):
    """What we know about an assistant message beyond its text: who wrote it and how it was checked."""

    model_used: str
    model_tier: Tier
    source_references: list[Citation] = []
    abstained: bool = False
    general_knowledge: bool = False
    invalid_citations: list[int] = []
    search_query: str | None = None          # what retrieval searched for, so a bad rewrite can be traced


class Message(BaseModel):
    """One message in a conversation, stored exactly as written. Only assistant messages have details."""

    id: str
    owner_id: str
    conversation_id: str
    role: Role
    content: str
    created_at: datetime
    details: AnswerDetails | None = None


class ConversationRepository(Protocol):
    """Conversation storage. Every method takes owner_id, like CourseRepository."""

    def create(self, owner_id: str, course_id: str | None, title: str) -> Conversation: ...

    def get(self, owner_id: str, conversation_id: str) -> Conversation | None: ...

    def for_owner(self, owner_id: str, course_id: str | None = None) -> list[Conversation]: ...

    def add_message(
        self, owner_id: str, conversation_id: str, role: Role, content: str, details: AnswerDetails | None = None
    ) -> Message: ...

    def messages(self, owner_id: str, conversation_id: str) -> list[Message]: ...

    def delete(self, owner_id: str, conversation_id: str) -> bool: ...


class InMemoryConversationRepository:
    """Keeps conversations and messages in dicts: for tests and local development."""

    def __init__(self):
        self.conversations: dict[str, Conversation] = {}
        self.messages_by_conversation: dict[str, list[Message]] = {}

    def create(self, owner_id: str, course_id: str | None, title: str) -> Conversation:
        now = datetime.now(UTC)
        conversation = Conversation(id=new_id(), owner_id=owner_id, course_id=course_id, title=title,
                                    created_at=now, updated_at=now)
        self.conversations[conversation.id] = conversation
        self.messages_by_conversation[conversation.id] = []
        return conversation

    def get(self, owner_id: str, conversation_id: str) -> Conversation | None:
        conversation = self.conversations.get(conversation_id)
        return conversation if conversation is not None and conversation.owner_id == owner_id else None

    def for_owner(self, owner_id: str, course_id: str | None = None) -> list[Conversation]:
        """The owner's conversations, most recently active first; only one course's if course_id is given."""
        found = [
            conversation for conversation in self.conversations.values()
            if conversation.owner_id == owner_id and (course_id is None or conversation.course_id == course_id)
        ]
        return sorted(found, key=lambda conversation: conversation.updated_at, reverse=True)

    def add_message(
        self, owner_id: str, conversation_id: str, role: Role, content: str, details: AnswerDetails | None = None
    ) -> Message:
        conversation = self.get(owner_id, conversation_id)
        if conversation is None:
            raise LookupError("conversation not found")
        message = Message(id=new_id(), owner_id=owner_id, conversation_id=conversation_id, role=role,
                          content=content, created_at=datetime.now(UTC), details=details)
        self.messages_by_conversation[conversation_id].append(message)
        conversation.updated_at = message.created_at
        return message

    def messages(self, owner_id: str, conversation_id: str) -> list[Message]:
        """The conversation's messages, oldest first; empty if it isn't the owner's."""
        if self.get(owner_id, conversation_id) is None:
            return []
        return list(self.messages_by_conversation[conversation_id])

    def delete(self, owner_id: str, conversation_id: str) -> bool:
        """Delete the conversation and its messages; False if it isn't the owner's."""
        if self.get(owner_id, conversation_id) is None:
            return False
        del self.conversations[conversation_id]
        del self.messages_by_conversation[conversation_id]
        return True

BATCH_LIMIT = 500   # Firestore's maximum number of writes in one batch


class FirestoreConversationRepository:
    """Conversations in the `conversations` collection and their messages in `messages` (spec §5).

    Messages are a top-level collection, not a subcollection, so each carries its ownerId and conversationId.
    """

    def __init__(self, client: Client):
        self.client = client
        self.conversations = client.collection("conversations")
        self.messages_collection = client.collection("messages")

    def create(self, owner_id: str, course_id: str | None, title: str) -> Conversation:
        now = datetime.now(UTC)
        conversation = Conversation(id=new_id(), owner_id=owner_id, course_id=course_id, title=title,
                                    created_at=now, updated_at=now)
        self.conversations.document(conversation.id).set(to_fields(conversation))
        return conversation

    def get(self, owner_id: str, conversation_id: str) -> Conversation | None:
        snapshot = self.conversations.document(conversation_id).get()
        if not snapshot.exists:
            return None
        conversation = from_fields(Conversation, snapshot.id, snapshot.to_dict())
        return conversation if conversation.owner_id == owner_id else None

    def for_owner(self, owner_id: str, course_id: str | None = None) -> list[Conversation]:
        """The owner's conversations, most recently active first; only one course's if course_id is given."""
        query = self.conversations.where(filter=FieldFilter("ownerId", "==", owner_id))
        if course_id is not None:
            query = query.where(filter=FieldFilter("courseId", "==", course_id))
        found = [from_fields(Conversation, snapshot.id, snapshot.to_dict()) for snapshot in query.stream()]
        return sorted(found, key=lambda conversation: conversation.updated_at, reverse=True)

    def add_message(
        self, owner_id: str, conversation_id: str, role: Role, content: str, details: AnswerDetails | None = None
    ) -> Message:
        if self.get(owner_id, conversation_id) is None:
            raise LookupError("conversation not found")
        message = Message(id=new_id(), owner_id=owner_id, conversation_id=conversation_id, role=role,
                          content=content, created_at=datetime.now(UTC), details=details)
        batch = self.client.batch()       # the message and the conversation's new updatedAt land together, or neither
        batch.set(self.messages_collection.document(message.id), to_fields(message))
        batch.update(self.conversations.document(conversation_id), {"updatedAt": message.created_at})
        try:
            batch.commit()
        except NotFound as error:         # the conversation was deleted after the check above
            raise LookupError("conversation not found") from error
        return message

    def _message_snapshots(self, owner_id: str, conversation_id: str):
        return (self.messages_collection
                .where(filter=FieldFilter("conversationId", "==", conversation_id))
                .where(filter=FieldFilter("ownerId", "==", owner_id))
                .stream())

    def messages(self, owner_id: str, conversation_id: str) -> list[Message]:
        """The conversation's messages, oldest first; empty if it isn't the owner's."""
        if self.get(owner_id, conversation_id) is None:
            return []
        found = [from_fields(Message, snapshot.id, snapshot.to_dict())
                 for snapshot in self._message_snapshots(owner_id, conversation_id)]
        return sorted(found, key=lambda message: message.created_at)

    def delete(self, owner_id: str, conversation_id: str) -> bool:
        """Delete the messages, then the conversation, in batches of at most BATCH_LIMIT writes."""
        if self.get(owner_id, conversation_id) is None:
            return False
        references = [snapshot.reference for snapshot in self._message_snapshots(owner_id, conversation_id)]
        references.append(self.conversations.document(conversation_id))     # last, so a failure can be retried
        for start in range(0, len(references), BATCH_LIMIT):
            batch = self.client.batch()
            for reference in references[start:start + BATCH_LIMIT]:
                batch.delete(reference)
            batch.commit()
        return True