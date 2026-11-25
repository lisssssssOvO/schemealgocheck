"""Pydantic-схемы для сохранения и загрузки схем алгоритмов."""

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

NAME_MAX_LENGTH = 255


# проверяет, что в data есть nodes и edges списками
def validate_graph_data(data: dict[str, Any]) -> dict[str, Any]:
    missing = [key for key in ("nodes", "edges") if key not in data]
    if missing:
        raise ValueError(
            "Поле data должно содержать ключи: " + ", ".join(missing)
        )

    for key in ("nodes", "edges"):
        if not isinstance(data[key], list):
            raise ValueError(f"Поле data.{key} должно быть списком")

    return data


class SchemaCreate(BaseModel):
    name: str = Field(min_length=1, max_length=NAME_MAX_LENGTH)
    data: dict[str, Any]

    # проверяет data у создания
    @field_validator("data")
    @classmethod
    def check_data(cls, value: dict[str, Any]) -> dict[str, Any]:
        return validate_graph_data(value)


class SchemaUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=NAME_MAX_LENGTH)
    data: Optional[dict[str, Any]] = None

    # проверяет data у обновления, None пропускает
    @field_validator("data")
    @classmethod
    def check_data(cls, value: Optional[dict[str, Any]]) -> Optional[dict[str, Any]]:
        if value is None:
            return None
        return validate_graph_data(value)


class SchemaResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    data: dict[str, Any]
    created_at: datetime
    updated_at: datetime


class SchemaValidateRequest(BaseModel):
    nodes: list[Any]
    edges: list[Any]


class ValidationErrorItem(BaseModel):
    code: str
    message: str
    element_id: Optional[str] = None


class SchemaValidateResponse(BaseModel):
    valid: bool
    errors: list[ValidationErrorItem]
