"""The Studora API: builds the FastAPI app and mounts the versioned routes."""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.users import router as users_router
from app.core.startup import check_settings
from app.api.chat import router as chat_router
from app.api.health import router as health_router
from app.api.courses import router as courses_router
from app.api.conversations import router as conversations_router
from app.api.documents import router as documents_router
from app.core.config import get_settings

API_PREFIX = "/api/v1"


def create_app() -> FastAPI:
    """Build the app from the current settings: CORS for the frontend only, docs off in production."""
    settings = get_settings()
    check_settings(settings)
    docs_url = None if settings.environment == "production" else "/docs"
    app = FastAPI(title="Studora API", version="0.1.0", docs_url=docs_url, redoc_url=None, swagger_ui_parameters={"persistAuthorization": True})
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
    return app


app = create_app()