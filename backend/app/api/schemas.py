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


# ищет схему юзера или отдаёт 404
async def _get_own_schema(
    schema_id: int,
    user_id: int,
    db: AsyncSession,
) -> Schema:
    schema = await db.scalar(
        select(Schema).where(Schema.id == schema_id, Schema.user_id == user_id)
    )
    if schema is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Схема не найдена",
        )
    return schema


# отдаёт схемы юзера, новые сверху
@router.get("", response_model=list[SchemaResponse])
async def list_schemas(
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
) -> list[Schema]:
    result = await db.scalars(
        select(Schema)
        .where(Schema.user_id == user.id)
        .order_by(Schema.updated_at.desc(), Schema.id.desc())
        .limit(limit)
        .offset(offset)
    )
    return list(result)


# сохраняет новую схему
@router.post("", response_model=SchemaResponse, status_code=status.HTTP_201_CREATED)
async def create_schema(
    payload: SchemaCreate,
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> Schema:
    schema = Schema(
        user_id=user.id,
        name=payload.name,
        data=payload.data,
    )
    db.add(schema)
    await db.commit()
    await db.refresh(schema)
    return schema


# гоняет схему через валидатор, не сохраняя
@router.post("/validate", response_model=SchemaValidateResponse)
async def validate_schema_endpoint(
    payload: SchemaValidateRequest,
    user: CurrentUser,
) -> SchemaValidateResponse:
    errors = validate_schema(payload.nodes, payload.edges)
    return SchemaValidateResponse(valid=not errors, errors=errors)


# отдаёт одну схему по id
@router.get("/{schema_id}", response_model=SchemaResponse)
async def get_schema(
    schema_id: int,
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> Schema:
    return await _get_own_schema(schema_id, user.id, db)


# меняет только переданные поля
@router.put("/{schema_id}", response_model=SchemaResponse)
async def update_schema(
    schema_id: int,
    payload: SchemaUpdate,
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> Schema:
    schema = await _get_own_schema(schema_id, user.id, db)

    changes: dict[str, Any] = payload.model_dump(exclude_unset=True)

    for field, value in changes.items():
        setattr(schema, field, value)

    await db.commit()
    await db.refresh(schema)
    return schema


# удаляет схему юзера
@router.delete("/{schema_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_schema(
    schema_id: int,
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> None:
    schema = await _get_own_schema(schema_id, user.id, db)
    await db.delete(schema)
    await db.commit()
