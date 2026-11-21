"""Эндпоинты регистрации и входа."""

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import (
    create_access_token,
    hash_password,
    verify_password,
    verify_password_dummy,
)
from app.database import get_db
from app.models.user import User
from app.schemas.auth import TokenResponse, UserLogin, UserRegister

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(
    payload: UserRegister,
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Создаёт нового пользователя с уникальным логином."""
    existing = await db.scalar(select(User).where(User.login == payload.login))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Пользователь с таким логином уже существует",
        )

    user = User(
        login=payload.login,
        password_hash=hash_password(payload.password),
    )
    db.add(user)

    try:
        await db.commit()
    except IntegrityError:
        # Страховка от гонки: два запроса прошли проверку одновременно
        # и оба пытаются вставить один и тот же логин.
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Пользователь с таким логином уже существует",
        ) from None

    await db.refresh(user)
    return {
        "id": user.id,
        "login": user.login,
        "created_at": user.created_at,
    }


@router.post("/login", response_model=TokenResponse)
async def login(
    payload: UserLogin,
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    """Проверяет логин и пароль, возвращает JWT-токен."""
    user = await db.scalar(select(User).where(User.login == payload.login))

    if user is None:
        # Пользователя нет, но проверку пароля всё равно выполняем —
        # на фиктивном хеше. Иначе время ответа выдавало бы,
        # зарегистрирован ли такой логин.
        verify_password_dummy(payload.password)
        password_ok = False
    else:
        password_ok = verify_password(payload.password, user.password_hash)

    # Одинаковый ответ для «нет такого логина» и «неверный пароль»,
    # чтобы нельзя было перебором выяснить существующие логины.
    if not password_ok:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Неверный логин или пароль",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return TokenResponse(access_token=create_access_token(user.id))
