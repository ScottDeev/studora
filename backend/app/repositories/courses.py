"""Courses: what's stored, the interface every storage backend implements, and an in-memory backend."""
from datetime import UTC, datetime
from typing import Protocol
from pydantic import BaseModel
from google.cloud.firestore import Client
from google.cloud.firestore_v1.base_query import FieldFilter

from app.repositories.ids import new_id
from app.repositories.fields import from_fields, to_fields

class Course(BaseModel):
    """A course as stored. Every course belongs to exactly one owner."""

    id: str
    owner_id: str
    title: str
    description: str = ""
    created_at: datetime
    updated_at: datetime


class CourseRepository(Protocol):
    """Course storage. Every method takes owner_id, so no caller can reach another user's courses by forgetting a check."""

    def create(self, owner_id: str, title: str, description: str = "") -> Course: ...

    def for_owner(self, owner_id: str) -> list[Course]: ...

    def get(self, owner_id: str, course_id: str) -> Course | None: ...

    def delete(self, owner_id: str, course_id: str) -> bool: ...



class InMemoryCourseRepository:
    """Keeps courses in a dict: for tests and local development. Everything is lost when the process restarts."""

    def __init__(self):
        self.courses: dict[str, Course] = {}

    def create(self, owner_id: str, title: str, description: str = "") -> Course:
        now = datetime.now(UTC)
        course = Course(id=new_id(), owner_id=owner_id, title=title, description=description,
                        created_at=now, updated_at=now)
        self.courses[course.id] = course
        return course

    def for_owner(self, owner_id: str) -> list[Course]:
        return [course for course in self.courses.values() if course.owner_id == owner_id]

    def get(self, owner_id: str, course_id: str) -> Course | None:
        course = self.courses.get(course_id)
        return course if course is not None and course.owner_id == owner_id else None

    def delete(self, owner_id: str, course_id: str) -> bool:
        if self.get(owner_id, course_id) is None:
            return False
        del self.courses[course_id]
        return True

class FirestoreCourseRepository:
    """Courses in the Firestore `courses` collection. The Admin SDK bypasses security rules, so every method checks ownerId."""

    def __init__(self, client: Client):
        self.courses = client.collection("courses")

    def create(self, owner_id: str, title: str, description: str = "") -> Course:
        now = datetime.now(UTC)
        course = Course(id=new_id(), owner_id=owner_id, title=title, description=description,
                        created_at=now, updated_at=now)
        self.courses.document(course.id).set(to_fields(course))
        return course

    def for_owner(self, owner_id: str) -> list[Course]:
        """The owner's courses, oldest first. Sorted here rather than by Firestore, so no composite index is needed."""
        snapshots = self.courses.where(filter=FieldFilter("ownerId", "==", owner_id)).stream()
        courses = [from_fields(Course, snapshot.id, snapshot.to_dict()) for snapshot in snapshots]
        return sorted(courses, key=lambda course: course.created_at)

    def get(self, owner_id: str, course_id: str) -> Course | None:
        snapshot = self.courses.document(course_id).get()
        if not snapshot.exists:
            return None
        course = from_fields(Course, snapshot.id, snapshot.to_dict())
        return course if course.owner_id == owner_id else None

    def delete(self, owner_id: str, course_id: str) -> bool:
        if self.get(owner_id, course_id) is None:
            return False
        self.courses.document(course_id).delete()
        return True