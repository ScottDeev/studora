"""Refuse unsafe or unfinished setups when the app starts, before any request is served."""
from app.core.config import Settings


def check_settings(settings: Settings) -> None:
    """Fail fast on settings that would be unsafe in production or can't work at all."""
    production = settings.environment == "production"
    if production and settings.auth_mode == "dev":
        raise RuntimeError("AUTH_MODE=dev is not allowed when ENVIRONMENT=production")
    if production and settings.data_backend == "memory":
        raise RuntimeError("DATA_BACKEND=memory is not allowed when ENVIRONMENT=production")
    if settings.auth_mode == "firebase" or settings.data_backend == "firestore":
        if not settings.firebase_project_id or settings.firebase_credentials_path is None:
            raise RuntimeError("Firebase needs FIREBASE_PROJECT_ID and FIREBASE_CREDENTIALS_PATH")
        if not settings.firebase_credentials_path.is_file():
            raise RuntimeError("FIREBASE_CREDENTIALS_PATH does not point to a file")