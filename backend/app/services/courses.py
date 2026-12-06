"""Deleting a course and everything in it."""
from app.rag.vector_store import VectorStore
from app.repositories.conversations import ConversationRepository
from app.repositories.courses import CourseRepository
from app.repositories.documents import DocumentRepository
from app.services.documents import remove_document
from app.storage import FileStorage


def delete_course(
    owner_id: str,
    course_id: str,
    *,
    courses: CourseRepository,
    documents: DocumentRepository,
    conversations: ConversationRepository,
    storage: FileStorage,
    store: VectorStore,
) -> bool:
    """Delete a course's documents (records, files, chunks) and conversations, then the course itself.

    The course goes last: if a step fails, the course is still there and deleting it again finishes the job.
    Returns False if the course isn't the owner's.
    """
    if courses.get(owner_id, course_id) is None:
        return False
    for document in documents.for_owner(owner_id, course_id):
        remove_document(document, documents=documents, storage=storage, store=store)
    for conversation in conversations.for_owner(owner_id, course_id):
        conversations.delete(owner_id, conversation.id)
    return courses.delete(owner_id, course_id)