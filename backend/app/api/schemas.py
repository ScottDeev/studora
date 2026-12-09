"""Shared building blocks for request and response bodies: the API's JSON contract, kept apart from internal models."""
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel

ID_PATTERN = r"^[A-Za-z0-9_-]{1,128}$"
ResourceId = Annotated[str, Field(pattern=ID_PATTERN)]   # ids end up in database and vector filters


class ApiModel(BaseModel):
    """camelCase in JSON (courseId), snake_case in Python (course_id)."""

    model_config = ConfigDict(
        alias_generator=to_camel, validate_by_name=True, validate_by_alias=True, serialize_by_alias=True
    )


class RequestModel(ApiModel):
    """A request body: a field the API doesn't know is an error, not something to ignore."""

    model_config = ConfigDict(extra="forbid")

class Source(ApiModel):
    """A cited passage: its document, pages and text, as the frontend shows it next to an answer."""

    number: int
    document_id: str
    document_name: str
    page_start: int
    page_end: int
    text: str = ""      # empty for answers stored before passages were kept