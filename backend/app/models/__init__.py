"""ORM-модели приложения.

Импорты нужны, чтобы все модели регистрировались в метаданных Base
до вызова create_all() из app.database.
"""

from app.models.schema import Schema
from app.models.user import User

__all__ = ["Schema", "User"]
