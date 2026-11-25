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

# auto_error=False: свой ответ вместо стандартного, чтобы был заголовок WWW-Authenticate.
bearer_scheme = HTTPBearer(auto_error=False)


# собирает 401 с заголовком WWW-Authenticate
def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


# достаёт пользователя из токена в заголовке
async def get_current_user(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None, Depends(bearer_scheme)
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> User:
    if credentials is None or not credentials.credentials:
        raise _unauthorized("Требуется авторизация")

    token = credentials.credentials

    try:
        payload = decode_access_token(token)
    except JWTError:
        raise _unauthorized("Недействительный токен") from None

    subject = payload.get("sub")
    if subject is None:
        raise _unauthorized("Недействительный токен")

    # sub в JWT всегда строка, а id в базе — целое число.
    try:
        user_id = int(subject)
    except (TypeError, ValueError):
        raise _unauthorized("Недействительный токен") from None

    user = await db.scalar(select(User).where(User.id == user_id))
    if user is None:
        raise _unauthorized("Пользователь не найден")

    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
