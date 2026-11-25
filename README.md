# SchemeAlgoCheck

Веб-приложение для построения схем алгоритмов по ГОСТ 19.701-90 с автоматической проверкой.

## Стек

- **Frontend:** React 19, Vite 8, @xyflow/react (холст), react-router-dom 7
- **Backend:** Python, FastAPI, SQLAlchemy 2 (async), asyncpg, python-jose (JWT)
- **БД:** PostgreSQL

## Требования

- Python 3.12+
- Node.js 20+
- PostgreSQL 14+

## Запуск с нуля

### 1. База данных

Создать базу (пользователь по умолчанию — `postgres`):

```bash
psql -U postgres -c "CREATE DATABASE schemas_db;"
```

Таблицы создаются автоматически при старте бэкенда — миграции не нужны.

### 2. Бэкенд

```bash
cd backend

# виртуальное окружение
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # Linux / macOS

# зависимости
pip install -r requirements.txt

# конфигурация
copy .env.example .env          # Windows
# cp .env.example .env          # Linux / macOS
```

В `backend/.env` обязательно указать:

```env
DATABASE_URL=postgresql+asyncpg://postgres:ПАРОЛЬ@localhost:5432/schemas_db
JWT_SECRET=длинный-случайный-ключ
```

Запуск:

```bash
python -m app.main
```

Бэкенд поднимется на `http://localhost:8001`, проверка живости — `GET /health`.

### 3. Фронтенд

```bash
cd frontend

npm install
npm run dev
```

Приложение откроется на `http://localhost:5173`. Запросы на `/api/*` Vite проксирует на бэкенд, поэтому CORS не мешает.

## Проверка и сборка

```bash
# тесты бэкенда (85 тестов)
cd backend
.venv\Scripts\python -m pytest

# production-сборка фронтенда
cd frontend
npm run build
```

## Структура

```
backend/
  app/
    api/          # эндпоинты: auth, schemas
    core/         # конфигурация и безопасность (JWT, bcrypt)
    models/       # ORM-модели User и Schema
    schemas/      # Pydantic-схемы запросов и ответов
    services/
      validator/  # проверки схем по ГОСТ 19.701-90
  tests/
    validator_tests/
frontend/
  src/
    components/   # узлы, рёбра, панели
    hooks/        # логика редактора
    lib/          # утилиты графа и геометрии
    pages/        # страницы приложения
```

## Поддерживаемые блоки

| Блок | Тип | Фигура |
|---|---|---|
| Терминатор | `terminator` | стадион |
| Процесс | `process` | прямоугольник |
| Предопределённый процесс | `predefined` | рамка с боковыми линиями |
| Решение | `decision` | ромб |
| Данные | `data`, `io` | параллелограмм |
| Начало цикла | `loop_start` | шестиугольник со срезанными верхними углами |
| Конец цикла | `loop_end` | шестиугольник со срезанными нижними углами |

Роль терминатора определяется по подписи: «Начало» / «Конец» — границы основной схемы, любая другая подпись — имя подпрограммы.

## API

| Метод | Путь | Описание |
|---|---|---|
| POST | `/auth/register` | регистрация |
| POST | `/auth/login` | вход, выдаёт JWT |
| GET | `/schemas` | список схем пользователя |
| POST | `/schemas` | создать схему |
| POST | `/schemas/validate` | проверить схему по ГОСТ, не сохраняя |
| GET | `/schemas/{id}` | одна схема |
| PUT | `/schemas/{id}` | обновить |
| DELETE | `/schemas/{id}` | удалить |

Все эндпоинты, кроме `/auth/*` и `/health`, требуют заголовок `Authorization: Bearer <токен>`.
