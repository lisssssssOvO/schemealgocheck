"""ORM-модель пользователя."""

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    from app.models.schema import Schema


class User(Base):
    """Учётная запись пользователя."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    login: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    # Хранится только хеш пароля, сам пароль не сохраняется.
    password_hash: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
    )

    # Схемы, принадлежащие пользователю.
    # При удалении пользователя его схемы удаляются вместе с ним.
    schemas: Mapped[list["Schema"]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
    )
