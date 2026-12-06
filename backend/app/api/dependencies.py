"""What endpoints need beyond the request: built here once, swapped for fakes in tests with dependency_overrides."""
from functools import lru_cache
from typing import Annotated

from fastapi import Depends

from app.llm.client import LLMClient
from app.rag.search import DocumentSearch


@lru_cache
def get_document_search() -> DocumentSearch:
    """One DocumentSearch per process: the embedding model loads on the first request, not on every one."""
    return DocumentSearch()


def get_llm() -> LLMClient:
    """The chat model, chosen by the server's settings, never by the client."""
    return LLMClient()


DocumentSearchDep = Annotated[DocumentSearch, Depends(get_document_search)]
LLMDep = Annotated[LLMClient, Depends(get_llm)]