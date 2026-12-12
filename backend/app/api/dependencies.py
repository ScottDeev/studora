"""What endpoints need beyond the request: built here once, swapped for fakes in tests with dependency_overrides."""
from functools import lru_cache
from typing import Annotated

from fastapi import Depends, Request

from app.core.config import get_settings
from app.core.firebase import get_firestore
from app.repositories.documents import DocumentRepository, FirestoreDocumentRepository, InMemoryDocumentRepository
from app.storage import FileStorage, LocalFileStorage
from app.learning.generation import learning_client
from app.core.auth import CurrentUserDep
from app.llm.client import LLMClient
from app.llm.routing import client_for
from app.rag.search import DocumentSearch
from app.repositories.courses import CourseRepository, FirestoreCourseRepository, InMemoryCourseRepository
from app.repositories.outlines import FirestoreOutlineRepository, InMemoryOutlineRepository, OutlineRepository
from app.repositories.usage import UsageRepository, get_usage_repository
from app.services.usage import usage_recorder
from app.repositories.conversations import (
    ConversationRepository,
    FirestoreConversationRepository,
    InMemoryConversationRepository,
)
from app.rag.chunking import TokenCounter, embedding_token_counter
from app.rag.embeddings import Embedder
from app.rag.vector_store import VectorStore

@lru_cache
def get_embedder() -> Embedder:
    """One embedding model per process: it loads on the first request that needs it, not on every one."""
    return Embedder()


@lru_cache
def get_vector_store() -> VectorStore:
    """One vector store client per process, shared by search, processing and deletes."""
    return VectorStore()


@lru_cache
def get_token_counter() -> TokenCounter:
    """The embedding model's tokenizer, which decides chunk sizes."""
    return embedding_token_counter()


EmbedderDep = Annotated[Embedder, Depends(get_embedder)]
VectorStoreDep = Annotated[VectorStore, Depends(get_vector_store)]
TokenCounterDep = Annotated[TokenCounter, Depends(get_token_counter)]


def get_document_search(embedder: EmbedderDep, store: VectorStoreDep) -> DocumentSearch:
    """Search over the shared embedder and store; building it is cheap."""
    return DocumentSearch(embedder, store)


UsageRepositoryDep = Annotated[UsageRepository, Depends(get_usage_repository)]


def get_llm(user: CurrentUserDep, usage: UsageRepositoryDep) -> LLMClient:
    """The chat model for the caller's tier, chosen by the server, never by the client. Every call is recorded."""
    return client_for(user.tier, on_response=usage_recorder(user, "chat", usage))


def get_learning_llm(request: Request, user: CurrentUserDep, usage: UsageRepositoryDep) -> LLMClient:
    """The same model, with room for a whole quiz in one reply. Calls are recorded under the tool's name,
    the last part of its path: /learning-tools/quiz is "quiz"."""
    tool = request.url.path.rstrip("/").rsplit("/", 1)[-1]
    return learning_client(user.tier, on_response=usage_recorder(user, tool, usage))

def use_firestore() -> bool:
    return get_settings().data_backend == "firestore"


@lru_cache
def get_course_repository() -> CourseRepository:
    """Where courses are stored: Firestore, or memory (DATA_BACKEND). Chosen here, so no endpoint changes."""
    return FirestoreCourseRepository(get_firestore()) if use_firestore() else InMemoryCourseRepository()


@lru_cache
def get_conversation_repository() -> ConversationRepository:
    """Where conversations and messages are stored, like courses."""
    return FirestoreConversationRepository(get_firestore()) if use_firestore() else InMemoryConversationRepository()


@lru_cache
def get_outline_repository() -> OutlineRepository:
    """Where saved outlines are stored, like courses."""
    return FirestoreOutlineRepository(get_firestore()) if use_firestore() else InMemoryOutlineRepository()


@lru_cache
def get_document_repository() -> DocumentRepository:
    """Where document records are stored, like courses."""
    return FirestoreDocumentRepository(get_firestore()) if use_firestore() else InMemoryDocumentRepository()


@lru_cache
def get_file_storage() -> FileStorage:
    """Where uploaded files are kept: a local folder now, Firebase Storage later."""
    return LocalFileStorage(get_settings().upload_dir)

DocumentSearchDep = Annotated[DocumentSearch, Depends(get_document_search)]
LLMDep = Annotated[LLMClient, Depends(get_llm)]
LearningLLMDep = Annotated[LLMClient, Depends(get_learning_llm)]
CourseRepositoryDep = Annotated[CourseRepository, Depends(get_course_repository)]
ConversationRepositoryDep = Annotated[ConversationRepository, Depends(get_conversation_repository)]
DocumentRepositoryDep = Annotated[DocumentRepository, Depends(get_document_repository)]
OutlineRepositoryDep = Annotated[OutlineRepository, Depends(get_outline_repository)]
FileStorageDep = Annotated[FileStorage, Depends(get_file_storage)]


