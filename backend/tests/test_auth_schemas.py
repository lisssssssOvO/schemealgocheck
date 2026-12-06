"""Регистрация: успешный случай и несовпадение паролей."""

import pytest
from pydantic import ValidationError

from app.schemas.auth import UserRegister


def test_valid_registration_passes():
    model = UserRegister(
        email="student@vyatsu.ru",
        password="secret123",
        password_confirm="secret123",
    )
    assert model.email == "student@vyatsu.ru"


def test_mismatched_passwords_rejected():
    with pytest.raises(ValidationError):
        UserRegister(
            email="student@vyatsu.ru",
            password="secret123",
            password_confirm="secret124",
        )
