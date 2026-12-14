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
from app.api.rate_limits import RateLimited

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

# Every response is private, per-user JSON (or a stream of it): nothing should cache it or guess its type.
SECURITY_HEADERS = {
    "Cache-Control": "no-store",            # never keep one user's data in a browser or shared cache
    "X-Content-Type-Options": "nosniff",    # a response is only ever what its Content-Type says
    "Referrer-Policy": "no-referrer",
}


class SecurityHeaders:
    """Adds SECURITY_HEADERS to every response, keeping any an endpoint set itself.

    Plain ASGI rather than @app.middleware("http"): that style wraps streaming responses, and the chat stream
    relies on noticing at once when the student presses Stop (the client disconnecting).
    """

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        async def send_with_headers(message):
            if message["type"] == "http.response.start":
                present = {name.lower() for name, _ in message.get("headers", [])}
                extra = [(name.lower().encode(), value.encode()) for name, value in SECURITY_HEADERS.items()
                         if name.lower().encode() not in present]
                message = {**message, "headers": [*message.get("headers", []), *extra]}
            await send(message)

        await self.app(scope, receive, send_with_headers)


def create_app() -> FastAPI:
    """Build the app from the current settings: CORS for the frontend only, docs off in production."""
    settings = get_settings()
    check_settings(settings)
    docs_url = None if settings.environment == "production" else "/docs"
    app = FastAPI(title="Studora API", version="0.1.0", docs_url=docs_url, redoc_url=None, swagger_ui_parameters={"persistAuthorization": True}, lifespan=lifespan)
    app.add_middleware(SecurityHeaders)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.frontend_url],
        allow_credentials=False,
        allow_methods=["GET", "POST", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
    )
    app.include_router(health_router, prefix=API_PREFIX)        # unauthenticated, so not per-user limited
    app.include_router(users_router, prefix=API_PREFIX, dependencies=[RateLimited])
    app.include_router(chat_router, prefix=API_PREFIX, dependencies=[RateLimited])
    app.include_router(courses_router, prefix=API_PREFIX, dependencies=[RateLimited])
    app.include_router(conversations_router, prefix=API_PREFIX, dependencies=[RateLimited])
    app.include_router(documents_router, prefix=API_PREFIX, dependencies=[RateLimited])
    app.include_router(learning_tools_router, prefix=API_PREFIX, dependencies=[RateLimited])
    app.include_router(feedback_router, prefix=API_PREFIX, dependencies=[RateLimited])
    return app


app = create_app()