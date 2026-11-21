"""Асинхронное подключение к PostgreSQL: движок, сессии и базовый класс моделей."""

from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from app.core.config import settings


class Base(DeclarativeBase):
    """Базовый класс для всех ORM-моделей приложения."""


# Движок создаётся один раз на всё приложение.
# pool_pre_ping проверяет «живость» соединения перед выдачей из пула.
engine = create_async_engine(
    settings.DATABASE_URL,
    echo=False,
    pool_pre_ping=True,
)

# Фабрика асинхронных сессий.
# expire_on_commit=False, чтобы объекты оставались доступны после коммита
# (иначе обращение к полям после закрытия сессии вызовет ошибку).
async_session_maker = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Зависимость FastAPI: выдаёт сессию БД и гарантированно её закрывает."""
    async with async_session_maker() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise


async def init_db() -> None:
    """Создаёт таблицы по описанным моделям, если их ещё нет."""
    # Импорт внутри функции нужен, чтобы модели гарантированно были
    # зарегистрированы в метаданных Base к моменту create_all,
    # и чтобы не возникло циклического импорта.
    from app import models  # noqa: F401

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
