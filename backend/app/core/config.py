"""Настройки приложения, загружаемые из переменных окружения и файла .env."""

from pydantic import ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    DATABASE_URL: str

    JWT_SECRET: str

    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    FRONTEND_ORIGIN: str = "http://localhost:5173"

    BACKEND_PORT: int = 8001


try:
    settings = Settings()
except ValidationError as exc:
    missing = [
        str(error["loc"][0]) for error in exc.errors() if error["type"] == "missing"
    ]
    if not missing:
        raise
    raise RuntimeError(
        "Не заданы обязательные переменные окружения: "
        + ", ".join(missing)
        + ".\nСоздайте файл backend/.env на основе backend/.env.example "
        "и укажите в нём эти переменные."
    ) from None
