"""Saved outlines: one per course and topic (or the whole course), replaced when it's made again."""
import uuid
from datetime import UTC, datetime
from typing import Protocol

from google.cloud.firestore import Client
from google.cloud.firestore_v1.base_query import FieldFilter
from pydantic import BaseModel

from app.learning.generation import same_text
from app.learning.outline import Topic
from app.repositories.fields import from_fields, to_fields

OUTLINE_IDS = uuid.UUID("0b7f6c52-3d1e-4c8a-9f0e-5a2b7c9d4e61")   # fixed: the same course and topic always give the same id


class SavedOutline(BaseModel):
    id: str
    owner_id: str
    course_id: str
    topic: str | None                # None: the whole course
    topics: list[Topic]
    document_ids: list[str]          # the course's ready documents when it was made, to tell when it's out of date
    created_at: datetime


def outline_id(owner_id: str, course_id: str, topic: str | None) -> str:
    """The same id for the same owner, course and topic (ignoring case and spacing), so saving again replaces."""
    key = same_text(topic) if topic else ""
    return uuid.uuid5(OUTLINE_IDS, f"{owner_id}\n{course_id}\n{key}").hex


def new_outline(owner_id: str, course_id: str, topic: str | None, topics: list[Topic],
                document_ids: list[str]) -> SavedOutline:
    return SavedOutline(id=outline_id(owner_id, course_id, topic), owner_id=owner_id, course_id=course_id,
                        topic=topic, topics=topics, document_ids=sorted(document_ids), created_at=datetime.now(UTC))


class OutlineRepository(Protocol):
    """Outline storage. Every method takes owner_id, like the other repositories."""

    def save(self, outline: SavedOutline) -> SavedOutline: ...

    def get(self, owner_id: str, outline_id: str) -> SavedOutline | None: ...

    def for_course(self, owner_id: str, course_id: str) -> list[SavedOutline]: ...

    def delete(self, owner_id: str, outline_id: str) -> bool: ...


class InMemoryOutlineRepository:
    """Keeps outlines in a dict: for tests and local development."""

    def __init__(self):
        self.outlines: dict[str, SavedOutline] = {}

    def save(self, outline: SavedOutline) -> SavedOutline:
        """Store the outline, replacing any saved for the same course and topic."""
        self.outlines[outline.id] = outline
        return outline

    def get(self, owner_id: str, outline_id: str) -> SavedOutline | None:
        outline = self.outlines.get(outline_id)
        return outline if outline is not None and outline.owner_id == owner_id else None

    def for_course(self, owner_id: str, course_id: str) -> list[SavedOutline]:
        """The course's saved outlines, newest first."""
        found = [o for o in self.outlines.values() if o.owner_id == owner_id and o.course_id == course_id]
        return sorted(found, key=lambda outline: outline.created_at, reverse=True)

    def delete(self, owner_id: str, outline_id: str) -> bool:
        if self.get(owner_id, outline_id) is None:
            return False
        del self.outlines[outline_id]
        return True


class FirestoreOutlineRepository:
    """Outlines in the `outlines` collection, keyed by outline_id, so saving again overwrites in one write."""

    def __init__(self, client: Client):
        self.outlines = client.collection("outlines")

    def save(self, outline: SavedOutline) -> SavedOutline:
        self.outlines.document(outline.id).set(to_fields(outline))
        return outline

    def get(self, owner_id: str, outline_id: str) -> SavedOutline | None:
        snapshot = self.outlines.document(outline_id).get()
        if not snapshot.exists:
            return None
        outline = from_fields(SavedOutline, snapshot.id, snapshot.to_dict())
        return outline if outline.owner_id == owner_id else None

    def for_course(self, owner_id: str, course_id: str) -> list[SavedOutline]:
        """The course's saved outlines, newest first."""
        query = (self.outlines
                 .where(filter=FieldFilter("ownerId", "==", owner_id))
                 .where(filter=FieldFilter("courseId", "==", course_id)))
        found = [from_fields(SavedOutline, snapshot.id, snapshot.to_dict()) for snapshot in query.stream()]
        return sorted(found, key=lambda outline: outline.created_at, reverse=True)

    def delete(self, owner_id: str, outline_id: str) -> bool:
        if self.get(owner_id, outline_id) is None:
            return False
        self.outlines.document(outline_id).delete()
        return True