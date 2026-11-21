"""Точка входа FastAPI-приложения."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import auth, schemas
from app.core.config import settings
from app.database import init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Действия при старте и остановке приложения."""
    # При старте создаём таблицы, если их ещё нет. Для больших проектов
    # обычно переходят на миграции (Alembic), здесь этого достаточно.
    await init_db()
    yield


app = FastAPI(title="SchemeAlgoCheck", lifespan=lifespan)

app.include_router(auth.router)
app.include_router(schemas.router)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.FRONTEND_ORIGIN],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
async def health() -> dict[str, str]:
    """Простая проверка, что сервер жив."""
    return {"status": "ok"}


if __name__ == "__main__":
    # Запуск без uvicorn в командной строке: `python -m app.main`.
    # Порт берётся из настроек (BACKEND_PORT), чтобы совпадать
    # с прокси фронтенда.
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=settings.BACKEND_PORT,
        reload=True,
    )
