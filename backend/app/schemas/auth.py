"""Pydantic-схемы для регистрации, входа и выдачи токена."""

from pydantic import BaseModel, ConfigDict, Field


class UserRegister(BaseModel):
    """Данные для регистрации нового пользователя."""

    model_config = ConfigDict(str_strip_whitespace=True)

    login: str = Field(min_length=3, max_length=64)
    password: str = Field(min_length=6, max_length=72)


class UserLogin(BaseModel):
    """Данные для входа в существующую учётную запись."""

    model_config = ConfigDict(str_strip_whitespace=True)

    login: str = Field(min_length=3, max_length=64)
    password: str = Field(min_length=6, max_length=72)


class TokenResponse(BaseModel):
    """Ответ при успешном входе: JWT и тип авторизации."""

    access_token: str
    token_type: str = "bearer"
