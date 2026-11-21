"""Pydantic-схемы для сохранения и загрузки схем алгоритмов."""

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

# Ограничение совпадает с размером колонки name в базе.
NAME_MAX_LENGTH = 255


def validate_graph_data(data: dict[str, Any]) -> dict[str, Any]:
    """Проверяет, что данные схемы похожи на граф.

    Схема хранится списком смежности, поэтому обязаны быть ключи
    ``nodes`` и ``edges``, и оба должны быть списками.
    Неверная структура приводит к ответу 422.
    """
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
    """Данные для создания новой схемы."""

    name: str = Field(min_length=1, max_length=NAME_MAX_LENGTH)
    data: dict[str, Any]

    @field_validator("data")
    @classmethod
    def check_data(cls, value: dict[str, Any]) -> dict[str, Any]:
        return validate_graph_data(value)


class SchemaUpdate(BaseModel):
    """Данные для частичного обновления схемы.

    Оба поля необязательны: можно переименовать схему, не трогая
    содержимое, или наоборот.
    """

    name: Optional[str] = Field(default=None, min_length=1, max_length=NAME_MAX_LENGTH)
    data: Optional[dict[str, Any]] = None

    @field_validator("data")
    @classmethod
    def check_data(cls, value: Optional[dict[str, Any]]) -> Optional[dict[str, Any]]:
        if value is None:
            return None
        return validate_graph_data(value)


class SchemaResponse(BaseModel):
    """Схема в ответе API.

    Модель читается прямо из ORM-объекта благодаря from_attributes.
    Поле user_id наружу не отдаём: клиенту оно не нужно.
    """

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    data: dict[str, Any]
    created_at: datetime
    updated_at: datetime


class SchemaValidateRequest(BaseModel):
    """Данные схемы для проверки без сохранения в базе."""

    nodes: list[Any]
    edges: list[Any]


class ValidationErrorItem(BaseModel):
    """Одна найденная ошибка построения схемы."""

    code: str
    message: str
    element_id: Optional[str] = None


class SchemaValidateResponse(BaseModel):
    """Результат проверки: схема корректна или список ошибок."""

    valid: bool
    errors: list[ValidationErrorItem]
