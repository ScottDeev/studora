"""What endpoints need beyond the request: built here once, swapped for fakes in tests with dependency_overrides."""
from functools import lru_cache
from typing import Annotated

from fastapi import Depends

from app.llm.client import LLMClient
from app.rag.search import DocumentSearch
from app.repositories.courses import CourseRepository, InMemoryCourseRepository
from app.repositories.conversations import ConversationRepository, InMemoryConversationRepository

@lru_cache
def get_document_search() -> DocumentSearch:
    """One DocumentSearch per process: the embedding model loads on the first request, not on every one."""
    return DocumentSearch()


def get_llm() -> LLMClient:
    """The chat model, chosen by the server's settings, never by the client."""
    return LLMClient()

@lru_cache
def get_course_repository() -> CourseRepository:
    """Where courses are stored. In memory for now; Firestore later, chosen here so no endpoint changes."""
    return InMemoryCourseRepository()

@lru_cache
def get_conversation_repository() -> ConversationRepository:
    """Where conversations and messages are stored. In memory for now, like courses."""
    return InMemoryConversationRepository()

DocumentSearchDep = Annotated[DocumentSearch, Depends(get_document_search)]
LLMDep = Annotated[LLMClient, Depends(get_llm)]
CourseRepositoryDep = Annotated[CourseRepository, Depends(get_course_repository)]
ConversationRepositoryDep = Annotated[ConversationRepository, Depends(get_conversation_repository)]



