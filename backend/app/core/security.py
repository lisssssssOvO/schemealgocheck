"""Хеширование паролей и работа с JWT-токенами."""

from datetime import datetime, timedelta, timezone
from typing import Any

from jose import jwt
from passlib.context import CryptContext

from app.core.config import settings


pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

DUMMY_PASSWORD_HASH = (
    "$2b$12$WS4nCQbgYNMoxapV2/MDwePU1mDkkMawAWBqNUNnWRFgJ0rq/JFoG"
)


# возвращает bcrypt-хеш пароля
def hash_password(password: str) -> str:
    return pwd_context.hash(password)


# сверяет пароль с хешем
def verify_password(plain_password: str, password_hash: str) -> bool:
    return pwd_context.verify(plain_password, password_hash)


# фиктивная проверка, чтобы время ответа было одинаковым
def verify_password_dummy(password: str) -> None:
    pwd_context.verify(password, DUMMY_PASSWORD_HASH)


# подписывает JWT с id и сроком
def create_access_token(subject: str | int) -> str:
    expire = datetime.now(timezone.utc) + timedelta(
        minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES
    )
    payload: dict[str, Any] = {
        "sub": str(subject),
        "exp": expire,
    }
    return jwt.encode(
        payload,
        settings.JWT_SECRET,
        algorithm=settings.JWT_ALGORITHM,
    )


# проверяет подпись и достаёт payload
def decode_access_token(token: str) -> dict[str, Any]:
    return jwt.decode(
        token,
        settings.JWT_SECRET,
        algorithms=[settings.JWT_ALGORITHM],
    )
