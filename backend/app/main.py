"""The Studora API: builds the FastAPI app and mounts the versioned routes."""
import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.users import router as users_router
from app.core.startup import check_settings
from app.api.chat import router as chat_router
from app.api.health import router as health_router
from app.api.courses import router as courses_router
from app.api.conversations import router as conversations_router
from app.api.documents import router as documents_router
from app.api.learning_tools import router as learning_tools_router
from app.api.feedback import router as feedback_router
from app.core.firebase import check_firestore, get_firestore
from app.core.config import get_settings
from app.api.dependencies import (
    get_document_repository,
    get_embedder,
    get_file_storage,
    get_token_counter,
    get_vector_store,
)
from app.services.documents import resume_unfinished

logger = logging.getLogger(__name__)


def resume_documents() -> None:
    """Process again the uploads a restart cut off (see resume_unfinished). Never raises: it runs unattended."""
    try:
        settings = get_settings()
        resumed = resume_unfinished(
            documents=get_document_repository(), storage=get_file_storage(), embedder=get_embedder(),
            store=get_vector_store(), count_tokens=get_token_counter(), max_pages=settings.max_pages,
        )
        if resumed:
            logger.info("Resumed processing of %d document(s) a restart interrupted", resumed)
    except Exception:
        logger.exception("Resuming interrupted documents failed")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Runs once when the server starts: check the services the settings depend on are really there,
    then finish any uploads a restart interrupted, in the background so the server answers meanwhile."""
    settings = get_settings()
    if settings.data_backend == "firestore":
        await asyncio.to_thread(check_firestore, get_firestore())
    if settings.resume_unfinished_documents:
        app.state.resuming = asyncio.create_task(asyncio.to_thread(resume_documents))   # kept so it isn't collected
    yield

API_PREFIX = "/api/v1"


def create_app() -> FastAPI:
    """Build the app from the current settings: CORS for the frontend only, docs off in production."""
    settings = get_settings()
    check_settings(settings)
    docs_url = None if settings.environment == "production" else "/docs"
    app = FastAPI(title="Studora API", version="0.1.0", docs_url=docs_url, redoc_url=None, swagger_ui_parameters={"persistAuthorization": True}, lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.frontend_url],
        allow_credentials=False,
        allow_methods=["GET", "POST", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
    )
    app.include_router(health_router, prefix=API_PREFIX)
    app.include_router(users_router, prefix=API_PREFIX)
    app.include_router(chat_router, prefix=API_PREFIX)
    app.include_router(courses_router, prefix=API_PREFIX)
    app.include_router(conversations_router, prefix=API_PREFIX)
    app.include_router(documents_router, prefix=API_PREFIX)
    app.include_router(learning_tools_router, prefix=API_PREFIX)
    app.include_router(feedback_router, prefix=API_PREFIX)
    return app


app = create_app()