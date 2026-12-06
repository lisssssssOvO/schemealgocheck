"""Pydantic-схемы для регистрации, входа и выдачи токена."""

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    field_validator,
    model_validator,
)


class UserRegister(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    # EmailStr сам проверяет формат и приводит домен к нижнему регистру.
    email: EmailStr
    password: str = Field(min_length=6, max_length=72)
    password_confirm: str = Field(min_length=6, max_length=72)

    @field_validator("email")
    @classmethod
    def lowercase_email(cls, value: str) -> str:
        """Храним адрес целиком в нижнем регистре.

        EmailStr нормализует только домен, поэтому локальную часть
        приводим сами: «Ivan@Mail.RU» и «ivan@mail.ru» — один аккаунт.
        """
        return value.lower()

    @model_validator(mode="after")
    def passwords_match(self) -> "UserRegister":
        if self.password != self.password_confirm:
            raise ValueError("Пароли не совпадают")
        return self


class UserLogin(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    # Вход принимает любую строку: у старых аккаунтов могут быть
    # логины, не похожие на email. Формат проверяет только регистрация.
    email: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=72)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        """Убирает пробелы и приводит к нижнему регистру.

        Так вход по «Student@Vyatsu.RU» находит аккаунт, заведённый
        как «student@vyatsu.ru». Старый логин «test» не меняется.
        """
        return value.strip().lower()


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
