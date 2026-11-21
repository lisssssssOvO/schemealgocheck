"""Настройки приложения, загружаемые из переменных окружения и файла .env."""

from pydantic import ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Конфигурация приложения.

    Значения берутся из переменных окружения и файла ``.env``.
    Секретов в значениях по умолчанию нет намеренно: если обязательная
    переменная не задана, приложение не запустится.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Обязательная переменная: строка подключения к PostgreSQL.
    # Значения по умолчанию нет, чтобы пароль не хранился в коде.
    DATABASE_URL: str

    # Обязательная переменная: секрет для подписи JWT.
    # Значения по умолчанию нет, чтобы приложение не запустилось
    # с общеизвестным ключом и токены нельзя было подделать.
    JWT_SECRET: str

    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    # Адрес фронтенда для CORS.
    FRONTEND_ORIGIN: str = "http://localhost:5173"

    # Порт, на котором запускается бэкенд при `python -m app.main`.
    # Совпадает с target прокси в frontend/vite.config.js.
    BACKEND_PORT: int = 8001


try:
    # Единый экземпляр настроек на всё приложение.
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
