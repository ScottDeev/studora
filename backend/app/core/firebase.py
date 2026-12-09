"""The Firebase Admin SDK, set up once per process: shared by auth (token checks) and Firestore (data)."""
from functools import lru_cache

import firebase_admin
from firebase_admin import credentials, firestore
from google.cloud.firestore import Client
from google.api_core.exceptions import NotFound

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

def check_firestore(client: Client) -> None:
    """Fail at startup if the database is missing, instead of with a 500 on every request.

    One tiny read: it costs a single document read, and any other problem (permissions, network) also stops startup.
    """
    try:
        list(client.collection("courses").limit(1).stream())
    except NotFound as error:
        raise RuntimeError(
            f"No Firestore database in project {client.project}: create it in the Firebase console"
        ) from error