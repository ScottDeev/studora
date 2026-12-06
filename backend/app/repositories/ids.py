"""Ids for stored records."""
import uuid


def new_id() -> str:
    """A random id that is unguessable and safe in URLs and filters."""
    return uuid.uuid4().hex