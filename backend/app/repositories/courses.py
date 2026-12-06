"""Courses: what's stored, the interface every storage backend implements, and an in-memory backend."""
import uuid
from datetime import UTC, datetime
from typing import Protocol

from pydantic import BaseModel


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

    def list(self, owner_id: str) -> list[Course]: ...

    def get(self, owner_id: str, course_id: str) -> Course | None: ...

    def delete(self, owner_id: str, course_id: str) -> bool: ...


def new_id() -> str:
    """A random id that is unguessable and safe in URLs and filters."""
    return uuid.uuid4().hex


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

    def list(self, owner_id: str) -> list[Course]:
        return [course for course in self.courses.values() if course.owner_id == owner_id]

    def get(self, owner_id: str, course_id: str) -> Course | None:
        course = self.courses.get(course_id)
        return course if course is not None and course.owner_id == owner_id else None

    def delete(self, owner_id: str, course_id: str) -> bool:
        if self.get(owner_id, course_id) is None:
            return False
        del self.courses[course_id]
        return True