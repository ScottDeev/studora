"""Courses: create, list, read, rename and delete the caller's own courses."""
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, HTTPException, status
from pydantic import StringConstraints, model_validator

from app.api.dependencies import (
    ConversationRepositoryDep,
    CourseRepositoryDep,
    DocumentRepositoryDep,
    FileStorageDep,
    OutlineRepositoryDep,
    VectorStoreDep,
)
from app.api.schemas import ApiModel, RequestModel, ResourceId
from app.core.auth import CurrentUserDep
from app.repositories.courses import Course
from app.services.courses import delete_course

router = APIRouter(prefix="/courses", tags=["courses"])


Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Description = Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)]


class CourseCreate(RequestModel):
    title: Title
    description: Description = ""


class CourseUpdate(RequestModel):
    """Only the fields to change. A title can't be emptied; a description can, with ""."""

    title: Title | None = None
    description: Description | None = None

    @model_validator(mode="after")
    def something_to_change(self) -> "CourseUpdate":
        if self.title is None and self.description is None:
            raise ValueError("give a title or a description to change")
        return self


class CourseOut(ApiModel):
    id: str
    title: str
    description: str
    created_at: datetime
    updated_at: datetime


def course_not_found() -> HTTPException:
    """The same 404 whether the course doesn't exist or belongs to someone else, so ids can't be probed."""
    return HTTPException(status.HTTP_404_NOT_FOUND, detail="Course not found")


@router.post("", response_model=CourseOut, status_code=status.HTTP_201_CREATED)
def create_course(body: CourseCreate, user: CurrentUserDep, courses: CourseRepositoryDep) -> Course:
    """Create a course owned by the caller."""
    return courses.create(user.id, body.title, body.description)


@router.get("", response_model=list[CourseOut])
def list_courses(user: CurrentUserDep, courses: CourseRepositoryDep) -> list[Course]:
    """The caller's courses, oldest first."""
    return courses.for_owner(user.id)


@router.get("/{course_id}", response_model=CourseOut)
def get_course(course_id: ResourceId, user: CurrentUserDep, courses: CourseRepositoryDep) -> Course:
    """One of the caller's courses."""
    course = courses.get(user.id, course_id)
    if course is None:
        raise course_not_found()
    return course


@router.patch("/{course_id}", response_model=CourseOut)
def update_course(course_id: ResourceId, body: CourseUpdate, user: CurrentUserDep,
                  courses: CourseRepositoryDep) -> Course:
    """Rename one of the caller's courses, or change its description."""
    course = courses.update(user.id, course_id, title=body.title, description=body.description)
    if course is None:
        raise course_not_found()
    return course


@router.delete("/{course_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_course(
    course_id: ResourceId,
    user: CurrentUserDep,
    courses: CourseRepositoryDep,
    documents: DocumentRepositoryDep,
    conversations: ConversationRepositoryDep,
    outlines: OutlineRepositoryDep,
    storage: FileStorageDep,
    store: VectorStoreDep,
) -> None:
    """Delete one of the caller's courses with its documents (chunks and files), conversations and outlines."""
    deleted = delete_course(user.id, course_id, courses=courses, documents=documents,
                            conversations=conversations, outlines=outlines, storage=storage, store=store)
    if not deleted:
        raise course_not_found()