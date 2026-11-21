"""Общие зависимости FastAPI: получение текущего пользователя из JWT."""

from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import decode_access_token
from app.database import get_db
from app.models.user import User

# auto_error=False: не отдаём стандартную ошибку FastAPI, а формируем свою,
# чтобы ответ был единообразным и содержал заголовок WWW-Authenticate.
bearer_scheme = HTTPBearer(auto_error=False)


def _unauthorized(detail: str) -> HTTPException:
    """Единый ответ на любые проблемы с токеном."""
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


async def get_current_user(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None, Depends(bearer_scheme)
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> User:
    """Возвращает пользователя, которому принадлежит предъявленный токен.

    Извлекает токен из заголовка ``Authorization: Bearer <токен>``,
    проверяет подпись и срок действия, затем ищет пользователя в базе.
    При любой проблеме выбрасывает 401.
    """
    if credentials is None or not credentials.credentials:
        raise _unauthorized("Требуется авторизация")

    token = credentials.credentials

    try:
        payload = decode_access_token(token)
    except JWTError:
        # Просроченный токен, чужая подпись, мусор вместо токена.
        raise _unauthorized("Недействительный токен") from None

    subject = payload.get("sub")
    if subject is None:
        raise _unauthorized("Недействительный токен")

    # В JWT поле sub всегда строка, а id в базе — целое число.
    try:
        user_id = int(subject)
    except (TypeError, ValueError):
        raise _unauthorized("Недействительный токен") from None

    user = await db.scalar(select(User).where(User.id == user_id))
    if user is None:
        # Токен подписан верно, но пользователь уже удалён.
        raise _unauthorized("Пользователь не найден")

    return user


# Готовый к использованию тип для аннотаций в эндпоинтах.
CurrentUser = Annotated[User, Depends(get_current_user)]
