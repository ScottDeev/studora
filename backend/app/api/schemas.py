"""Shared building blocks for request and response bodies: the API's JSON contract, kept apart from internal models."""
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel

ResourceId = Annotated[str, Field(pattern=r"^[A-Za-z0-9_-]{1,128}$")]   # ids end up in database and vector filters


class ApiModel(BaseModel):
    """camelCase in JSON (courseId), snake_case in Python (course_id)."""

    model_config = ConfigDict(
        alias_generator=to_camel, validate_by_name=True, validate_by_alias=True, serialize_by_alias=True
    )


class RequestModel(ApiModel):
    """A request body: a field the API doesn't know is an error, not something to ignore."""

    model_config = ConfigDict(extra="forbid")