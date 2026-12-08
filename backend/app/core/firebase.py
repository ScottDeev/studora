"""The Firebase Admin SDK, set up once per process: shared by auth (token checks) and Firestore (data)."""
from functools import lru_cache

import firebase_admin
from firebase_admin import credentials, firestore
from google.cloud.firestore import Client

from app.core.config import get_settings


@lru_cache
def get_firebase_app() -> firebase_admin.App:
    """Initialise the Admin SDK once, from the service-account file."""
    settings = get_settings()
    credential = credentials.Certificate(settings.firebase_credentials_path)
    return firebase_admin.initialize_app(credential, {"projectId": settings.firebase_project_id}, name="studora")


@lru_cache
def get_firestore() -> Client:
    """One Firestore client per process. It talks to the real database with the Admin SDK's credentials."""
    return firestore.client(get_firebase_app())