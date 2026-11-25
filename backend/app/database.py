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
    pass


engine = create_async_engine(
    settings.DATABASE_URL,
    echo=False,
    pool_pre_ping=True,
)

async_session_maker = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


# выдаёт сессию и закрывает её после запроса
async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with async_session_maker() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise

# создаёт таблицы при старте
async def init_db() -> None:
    # Импорт внутри функции: регистрирует модели в Base.metadata и разрывает цикл импортов.
    from app import models

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
