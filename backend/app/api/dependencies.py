"""What endpoints need beyond the request: built here once, swapped for fakes in tests with dependency_overrides."""
from functools import lru_cache
from typing import Annotated

from fastapi import Depends

from app.core.config import get_settings
from app.repositories.documents import DocumentRepository, InMemoryDocumentRepository
from app.storage import FileStorage, LocalFileStorage
from app.llm.client import LLMClient
from app.rag.search import DocumentSearch
from app.repositories.courses import CourseRepository, InMemoryCourseRepository
from app.repositories.conversations import ConversationRepository, InMemoryConversationRepository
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

@lru_cache
def get_document_repository() -> DocumentRepository:
    """Where document records are stored. In memory for now, like courses."""
    return InMemoryDocumentRepository()


@lru_cache
def get_file_storage() -> FileStorage:
    """Where uploaded files are kept: a local folder now, Firebase Storage later."""
    return LocalFileStorage(get_settings().upload_dir)

DocumentSearchDep = Annotated[DocumentSearch, Depends(get_document_search)]
LLMDep = Annotated[LLMClient, Depends(get_llm)]
CourseRepositoryDep = Annotated[CourseRepository, Depends(get_course_repository)]
ConversationRepositoryDep = Annotated[ConversationRepository, Depends(get_conversation_repository)]
DocumentRepositoryDep = Annotated[DocumentRepository, Depends(get_document_repository)]
FileStorageDep = Annotated[FileStorage, Depends(get_file_storage)]


