# Tech Interview Analyzer — бэкенд API

Бэкенд сервиса Tech Interview Analyzer на FastAPI. Приложение реализует REST‑интерфейс из предоставленного OpenAPI: загрузка файлов интервью, постановка задач обработки, выдача транскриптов, аналитики и отчётов.

## Основные возможности
- Аутентификация по JWT с поддержкой HttpOnly‑cookie.
- Выдача presigned URL для одиночных и multipart‑загрузок в S3‑совместимое хранилище.
- Управление жизненным циклом интервью: создание, переобработка, отслеживание job.
- Потоковые обновления прогресса по SSE.
- Фильтрация и экспорт транскриптов (txt/json/vtt/srt), выдача Q&A, списка ошибок и итоговой сводки.
- Выдача отчётов (PDF/Markdown/JSON), сохранённых моделью.
- Админский просмотр ModelRun для аудита вызовов LLM.

## Структура проекта
```
app/
  main.py                 # фабрика FastAPI
  core/                   # конфигурация и логирование
  api/routers/            # роутеры по доменам из OpenAPI
  schemas/                # Pydantic‑схемы запросов/ответов
  db/models/              # ORM‑модели SQLAlchemy
  repositories/           # слой доступа к данным и оркестрация
  integrations/           # S3, брокер, LLM‑заглушки
  workers/                # Celery‑воркеры и задачи
  db/migrations/          # окружение Alembic и ревизии
```
Дополнительное описание: `docs/backend_architecture.md`.

## Требования
- Python 3.11/3.12
- PostgreSQL 14+
- RabbitMQ или иной брокер, совместимый с Celery
- Redis (результаты Celery по умолчанию)
- S3‑совместимое хранилище (AWS S3, MinIO и т.п.)

Для полного контура обработки можно установить дополнительные группы зависимостей:
- `pip install .[transcription]` — WhisperX + диаризация
- `pip install .[analysis]` — LangChain + Gemini

## Установка
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
```
Инструменты для разработки:
```bash
pip install -e .[dev]
```

## Настройки
Конфигурация задаётся через переменные окружения (поддерживается `.env`). Важные ключи:

| Переменная | Описание | Значение по умолчанию |
| --- | --- | --- |
| `APP_NAME` | название сервиса | Tech Interview Analyzer API |
| `API_PREFIX` | базовый префикс API | `/v1` |
| `DATABASE_URL` | DSN для SQLAlchemy | `postgresql+psycopg://postgres:postgres@localhost:5432/interview_analyzer` |
| `BROKER_URL` | брокер Celery | `amqp://guest:guest@localhost:5672/` |
| `RESULT_BACKEND` | backend Celery | `redis://localhost:6379/1` |
| `STORAGE_BUCKET` | бакет для медиа/отчётов | `interviews` |
| `STORAGE_ENDPOINT_URL` | кастомный endpoint S3 | `None` |
| `JWT_SECRET_KEY` | секрет для подписи JWT (≥16 символов) | `change-me-now-please` |
| `USE_COOKIE_AUTH` | включить HttpOnly‑cookie | `true` |

Полный список параметров см. в `app/core/config.py`.

## Миграции БД
```bash
# после изменения моделей
alembic revision --autogenerate -m "description"

# применение
alembic upgrade head

# пример отката
alembic downgrade -1
```

## Запуск API
```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8080
```
- OpenAPI: `http://localhost:8080/openapi.json`
- Swagger UI: `http://localhost:8080/docs`

## Фоновые воркеры
Celery обрабатывает задачи, созданные API.
```bash
celery -A app.workers.celery_app worker --loglevel=info
```
При росте нагрузки можно развести очереди (transcription, diarization, analysis, reports).

## Тесты
```bash
pytest
```

## Веб-интерфейс
В директории `frontend/` расположен клиент на React. Запуск:

```bash
cd frontend
npm install
npm run dev
```

При необходимости укажите базовый URL API в `.env.local`:

```
VITE_API_BASE_URL="http://localhost:8080/v1"
```

Для воспроизведения медиа добавлен эндпоинт `GET /v1/interviews/{interview_id}/media`, возвращающий временную ссылку на файл в S3.

## Следующие шаги
1. Оптимизировать производительность пайплайна (кеш транскрипций, GPU/CPU профили, повторное использование моделей).
2. Объединить вызовы LLM с интерфейсом `LLMProvider` и централизовать учёт токенов/стоимости.
3. Добавить кеширование и метрики (Redis, Prometheus) плюс наблюдаемость.
4. Укрепить аутентификацию (ротация refresh‑токенов, logout) и лимитирование запросов.
5. Расширить автоматические тесты (юнит, интеграционные, контрактные по OpenAPI).
