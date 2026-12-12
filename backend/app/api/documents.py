"""Documents: upload a PDF into one of your courses, list and read your documents, delete one."""
from datetime import datetime
from pathlib import PurePath
from typing import Annotated

from fastapi import APIRouter, Form, HTTPException, Query, UploadFile, status, BackgroundTasks

from app.api.allowances import AllowanceDep
from app.api.dependencies import CourseRepositoryDep, DocumentRepositoryDep, FileStorageDep, EmbedderDep, VectorStoreDep, TokenCounterDep
from app.api.schemas import ID_PATTERN, ApiModel, ResourceId
from app.core.auth import CurrentUserDep
from app.core.config import get_settings
from app.repositories.documents import Document, ProcessingStatus, new_document
from app.repositories.ids import new_id
from app.services.documents import process_document, remove_document

router = APIRouter(prefix="/documents", tags=["documents"])

PDF_SIGNATURE = b"%PDF-"       # every PDF file starts with these bytes, whatever the client claims it is
MAX_FILE_NAME_CHARS = 200


class DocumentOut(ApiModel):
    id: str
    course_id: str
    file_name: str
    file_size: int
    processing_status: ProcessingStatus
    page_count: int | None
    chunk_count: int | None
    error: str | None
    created_at: datetime
    updated_at: datetime


def document_not_found() -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, detail="Document not found")


def display_name(file_name: str | None) -> str:
    """The uploaded name without any folder part, trimmed for display. It's never used as a path."""
    name = PurePath(file_name or "").name.strip().replace("\x00", "")
    if name in {"", ".", ".."}:
        return "document.pdf"
    return name[:MAX_FILE_NAME_CHARS]


def read_pdf(file: UploadFile, max_bytes: int) -> bytes:
    """The upload's bytes, if it's a PDF within the size limit. Reads at most one byte past the limit."""
    data = file.file.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                            detail=f"PDFs can be at most {max_bytes // (1024 * 1024)} MB")
    if not data.startswith(PDF_SIGNATURE):
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, detail="Only PDF files are supported")
    return data


@router.post("", response_model=DocumentOut, status_code=status.HTTP_202_ACCEPTED)
def upload_document(
    course_id: Annotated[str, Form(alias="courseId", pattern=ID_PATTERN)],
    file: UploadFile,
    user: CurrentUserDep,
    courses: CourseRepositoryDep,
    documents: DocumentRepositoryDep,
    storage: FileStorageDep,
    embedder: EmbedderDep,
    store: VectorStoreDep,
    count_tokens: TokenCounterDep,
    background_tasks: BackgroundTasks,
    allowance: AllowanceDep,
) -> Document:
    """Store a PDF in one of the caller's courses. Processing happens afterwards; poll the document for its status."""
    if courses.get(user.id, course_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Course not found")
    data = read_pdf(file, get_settings().max_upload_mb * 1024 * 1024)
    allowance.take("upload")            # after validation: a rejected file doesn't use an upload
    document = new_document(user.id, course_id, new_id(), display_name(file.filename), len(data))
    storage.save(document.storage_path, data)
    documents.add(document)
    background_tasks.add_task(
        process_document, document, documents=documents, storage=storage, embedder=embedder,
        store=store, count_tokens=count_tokens, max_pages=get_settings().max_pages,
    )
    return document


@router.get("", response_model=list[DocumentOut])
def list_documents(
    user: CurrentUserDep,
    documents: DocumentRepositoryDep,
    course_id: Annotated[str | None, Query(alias="courseId", pattern=ID_PATTERN)] = None,
) -> list[Document]:
    """The caller's documents; pass courseId for one course's."""
    return documents.for_owner(user.id, course_id)


@router.get("/{document_id}", response_model=DocumentOut)
def get_document(document_id: ResourceId, user: CurrentUserDep, documents: DocumentRepositoryDep) -> Document:
    """One of the caller's documents, including its processing status."""
    document = documents.get(user.id, document_id)
    if document is None:
        raise document_not_found()
    return document


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(
    document_id: ResourceId, user: CurrentUserDep, documents: DocumentRepositoryDep, storage: FileStorageDep, store:VectorStoreDep
) -> None:
    """Delete one of the caller's documents, its stored file and its chunks, so search can't return it."""
    document = documents.get(user.id, document_id)
    if document is None:
        raise document_not_found()
    remove_document(document, documents=documents, storage=storage, store=store)