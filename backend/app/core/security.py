"""Хеширование паролей и работа с JWT-токенами."""

from datetime import datetime, timedelta, timezone
from typing import Any

from jose import jwt
from passlib.context import CryptContext

from app.core.config import settings


# bcrypt — стойкий алгоритм с солью, подходит для паролей.
# deprecated="auto" позволяет позже менять схему без правки кода.
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# Фиктивный хеш от произвольного пароля. Нужен, чтобы при входе
# с несуществующим логином всё равно выполнялась одна проверка bcrypt —
# иначе ответ возвращался бы заметно быстрее и по времени можно было
# выяснить, какие логины зарегистрированы.
DUMMY_PASSWORD_HASH = (
    "$2b$12$WS4nCQbgYNMoxapV2/MDwePU1mDkkMawAWBqNUNnWRFgJ0rq/JFoG"
)


def hash_password(password: str) -> str:
    """Возвращает хеш пароля для сохранения в базе.

    Открытый пароль нигде не хранится: в БД попадает только эта строка.
    """
    return pwd_context.hash(password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Сверяет введённый пароль с сохранённым хешем.

    Возвращает True, если пароль подходит. Сравнение устойчиво
    к атакам по времени, так как выполняется средствами bcrypt.
    """
    return pwd_context.verify(plain_password, password_hash)


def verify_password_dummy(password: str) -> None:
    """Выполняет проверку пароля против фиктивного хеша.

    Вызывается, когда пользователь с таким логином не найден: работа
    всё та же, что и при реальной проверке, поэтому время ответа
    не зависит от того, существует логин или нет.
    """
    pwd_context.verify(password, DUMMY_PASSWORD_HASH)


def create_access_token(subject: str | int) -> str:
    """Создаёт подписанный JWT-токен для указанного пользователя.

    ``subject`` — идентификатор пользователя, он кладётся в поле ``sub``.
    Срок жизни берётся из настроек (ACCESS_TOKEN_EXPIRE_MINUTES).
    """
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


def decode_access_token(token: str) -> dict[str, Any]:
    """Проверяет подпись и срок действия токена, возвращает его содержимое.

    Если токен просрочен или подпись не совпадает, библиотека jose
    выбрасывает JWTError — вызывающий код должен это обработать.
    """
    return jwt.decode(
        token,
        settings.JWT_SECRET,
        algorithms=[settings.JWT_ALGORITHM],
    )
