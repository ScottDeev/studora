"""Records in Firestore use camelCase field names (spec §5); our models use snake_case. Convert at the boundary."""
from typing import Any, TypeVar

from pydantic import BaseModel
from pydantic.alias_generators import to_camel, to_snake

M = TypeVar("M", bound=BaseModel)


def rename_keys(value: Any, rename) -> Any:
    """Rename every dict key, however deeply nested in dicts and lists; leave other values alone."""
    if isinstance(value, dict):
        return {rename(key): rename_keys(item, rename) for key, item in value.items()}
    if isinstance(value, list):
        return [rename_keys(item, rename) for item in value]
    return value


def to_fields(model: BaseModel) -> dict:
    """A model as Firestore fields. The id is the Firestore document's own id, so it isn't stored as a field."""
    return rename_keys(model.model_dump(exclude={"id"}), to_camel)


def from_fields(model_type: type[M], document_id: str, fields: dict) -> M:
    """Rebuild a model from a Firestore document's id and fields."""
    return model_type.model_validate({"id": document_id, **rename_keys(fields, to_snake)})