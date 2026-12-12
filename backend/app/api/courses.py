"""Courses: create, list, read and delete the caller's own courses."""
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, HTTPException, status
from pydantic import StringConstraints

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


class CourseCreate(RequestModel):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    description: Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)] = ""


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