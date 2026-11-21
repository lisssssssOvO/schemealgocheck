"""Эндпоинты сохранения, чтения, обновления и удаления схем."""

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentUser
from app.database import get_db
from app.models.schema import Schema
from app.schemas.schema import (
    SchemaCreate,
    SchemaResponse,
    SchemaUpdate,
    SchemaValidateRequest,
    SchemaValidateResponse,
)
from app.services.validator import validate_schema

router = APIRouter(prefix="/schemas", tags=["schemas"])


async def _get_own_schema(
    schema_id: int,
    user_id: int,
    db: AsyncSession,
) -> Schema:
    """Находит схему пользователя или выбрасывает 404.

    Чужая схема для нас неотличима от несуществующей: отвечаем 404,
    а не 403. Иначе по коду ответа можно было бы перебором узнать,
    какие id схем существуют у других пользователей.
    """
    schema = await db.scalar(
        select(Schema).where(Schema.id == schema_id, Schema.user_id == user_id)
    )
    if schema is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Схема не найдена",
        )
    return schema


@router.get("", response_model=list[SchemaResponse])
async def list_schemas(
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
) -> list[Schema]:
    """Список схем текущего пользователя, новые сверху."""
    result = await db.scalars(
        select(Schema)
        .where(Schema.user_id == user.id)
        .order_by(Schema.updated_at.desc(), Schema.id.desc())
        .limit(limit)
        .offset(offset)
    )
    return list(result)


@router.post("", response_model=SchemaResponse, status_code=status.HTTP_201_CREATED)
async def create_schema(
    payload: SchemaCreate,
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> Schema:
    """Создаёт схему и привязывает её к текущему пользователю."""
    schema = Schema(
        user_id=user.id,
        name=payload.name,
        data=payload.data,
    )
    db.add(schema)
    await db.commit()
    await db.refresh(schema)
    return schema


@router.post("/validate", response_model=SchemaValidateResponse)
async def validate_schema_endpoint(
    payload: SchemaValidateRequest,
    user: CurrentUser,
) -> SchemaValidateResponse:
    """Проверяет схему по ГОСТ 19.701-90, ничего не сохраняя.

    Принимает ту же структуру, что хранится в поле data:
    ``{"nodes": [...], "edges": [...]}``. Схема при проверке
    не обязана быть сохранённой — удобно для редактора.
    """
    errors = validate_schema(payload.nodes, payload.edges)
    return SchemaValidateResponse(valid=not errors, errors=errors)


@router.get("/{schema_id}", response_model=SchemaResponse)
async def get_schema(
    schema_id: int,
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> Schema:
    """Возвращает одну схему текущего пользователя."""
    return await _get_own_schema(schema_id, user.id, db)


@router.put("/{schema_id}", response_model=SchemaResponse)
async def update_schema(
    schema_id: int,
    payload: SchemaUpdate,
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> Schema:
    """Обновляет имя и/или данные схемы.

    Меняются только переданные поля. Пустой запрос ``{}`` допустим
    и ничего не меняет.
    """
    schema = await _get_own_schema(schema_id, user.id, db)

    # exclude_unset: не переданное поле не должно затираться в None.
    changes: dict[str, Any] = payload.model_dump(exclude_unset=True)

    for field, value in changes.items():
        setattr(schema, field, value)

    await db.commit()
    await db.refresh(schema)
    return schema


@router.delete("/{schema_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_schema(
    schema_id: int,
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> None:
    """Удаляет схему текущего пользователя."""
    schema = await _get_own_schema(schema_id, user.id, db)
    await db.delete(schema)
    await db.commit()
