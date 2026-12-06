"""Проверки схемы регистрации: email и повтор пароля."""

import pytest
from pydantic import ValidationError

from app.schemas.auth import UserLogin, UserRegister

VALID_PASSWORD = "secret123"


def make(**kwargs) -> UserRegister:
    """Собирает корректную регистрацию с подменой нужных полей."""
    data = {
        "email": "student@vyatsu.ru",
        "password": VALID_PASSWORD,
        "password_confirm": VALID_PASSWORD,
    }
    data.update(kwargs)
    return UserRegister(**data)


# --- Валидный email -------------------------------------------------


@pytest.mark.parametrize(
    "email",
    [
        "student@vyatsu.ru",
        "ivan.petrov@mail.ru",
        "a+b@sub.domain.org",
        "USER@EXAMPLE.COM",
        "user_name@example.co.uk",
    ],
)
def test_register_accepts_valid_email(email: str) -> None:
    """Корректный email и совпадающие пароли проходят."""
    assert make(email=email).email == email.lower()


# --- Невалидный email -----------------------------------------------


@pytest.mark.parametrize(
    "email",
    [
        "",
        "abc",
        "abc@",
        "@mail.ru",
        "mail.ru",
        "user@mail",
        "user@@mail.ru",
        "user name@mail.ru",
        "+79991234567",
        "89991234567",
        "+7 999 123-45-67",
    ],
)
def test_register_rejects_invalid_email(email: str) -> None:
    """Строки, не похожие на email, отклоняются."""
    with pytest.raises(ValidationError):
        make(email=email)


def test_error_mentions_email() -> None:
    """Текст ошибки говорит именно про email."""
    with pytest.raises(ValidationError) as exc:
        make(email="prosto_login")

    fields = [error["loc"][-1] for error in exc.value.errors()]
    assert "email" in fields, fields


# --- Нормализация ---------------------------------------------------


def test_email_is_lowercased_completely() -> None:
    """И локальная часть, и домен приводятся к нижнему регистру."""
    assert make(email="Ivan@Mail.RU").email == "ivan@mail.ru"


def test_email_is_stripped() -> None:
    """Пробелы по краям обрезаются."""
    assert make(email="  student@vyatsu.ru  ").email == "student@vyatsu.ru"


# --- Пароли ---------------------------------------------------------


def test_register_rejects_mismatched_passwords() -> None:
    """Несовпадающие пароли дают ошибку про пароли."""
    with pytest.raises(ValidationError) as exc:
        make(password="secret123", password_confirm="secret124")

    messages = [error["msg"] for error in exc.value.errors()]
    assert any("Пароли не совпадают" in message for message in messages), messages


def test_register_requires_password_confirm() -> None:
    """Поле повтора пароля обязательно."""
    with pytest.raises(ValidationError) as exc:
        UserRegister(email="student@vyatsu.ru", password=VALID_PASSWORD)

    fields = [error["loc"][-1] for error in exc.value.errors()]
    assert "password_confirm" in fields, fields


def test_register_rejects_short_password() -> None:
    """Слишком короткий пароль отклоняется."""
    with pytest.raises(ValidationError):
        make(password="123", password_confirm="123")


# --- Вход -----------------------------------------------------------


def test_login_normalizes_email() -> None:
    """Почта при входе нормализуется так же, как при регистрации."""
    model = UserLogin(email="Ivan@Mail.RU", password="secret")
    assert model.email == "ivan@mail.ru"


def test_login_accepts_old_plain_login() -> None:
    """На входе формат не проверяем: старые логины должны работать."""
    model = UserLogin(email="test", password="secret")
    assert model.email == "test"


def test_login_accepts_any_string() -> None:
    """Любая строка проходит схему входа без ошибок формата."""
    for value in ("test", "abc123", "старый_логин", "user@mail"):
        model = UserLogin(email=value, password="secret")
        assert model.email == value.lower()


def test_login_rejects_empty_email() -> None:
    """Пустой email отклоняется: иначе запрос бессмысленен."""
    with pytest.raises(ValidationError):
        UserLogin(email="", password="secret")
