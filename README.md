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
- Техническая SEO‑поддержка: `robots.txt`, `sitemap.xml`, корректный `410 Gone` для удалённого публичного маршрута.
- Публичная интеграция внешнего API (Stack Exchange) с retry, timeout, rate limit и fallback‑режимом.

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
- `poetry install --extras "analysis"` — LangChain + Gemini
- `poetry install --extras "transcription"` — WhisperX + диаризация
- `poetry install --extras "all"` — полный набор для API и Celery (LLM + транскрипция)

## Локальный запуск шаг за шагом
1. **Подготовьте окружение**
   ```bash
   # Установка виртуального окружения
   python3 -m venv .venv
   source .venv/bin/activate

   # Установка пакетного менеджера poetry
   pip install poetry

   # База: зависимости API + Celery
   poetry install --no-root
   # или полный набор (LLM + транскрипция для воркеров)
   poetry install --extras "all" --no-root
   ```

2. **Создайте `.env`**
   ```env
   APP_NAME=Tech Interview Analyzer API
   API_PREFIX=/v1
   SITE_BASE_URL=http://localhost:5173
   DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/interview_analyzer

   BROKER_URL=amqp://guest:guest@localhost:5672/
   RESULT_BACKEND=redis://localhost:6379/1

   STORAGE_ENDPOINT_URL=http://localhost:9000
   STORAGE_ACCESS_KEY=minio_admin
   STORAGE_SECRET_KEY=minio_admin_password
   STORAGE_REGION=us-east-1
   STORAGE_USE_PATH_STYLE=true
   STORAGE_BUCKET=interviews

   JWT_SECRET_KEY=change-me-to-32-chars-minimum
   JWT_ALGORITHM=HS256
   # Внешняя LLM
   LLM_PROVIDER=google-genai
   LLM_MODEL_DEFAULT=gemini-1.5-pro
   ENABLE_LOCAL_LLM=false

   EXTERNAL_API_TIMEOUT_SEC=5
   EXTERNAL_API_RETRY_ATTEMPTS=3
   EXTERNAL_API_RATE_LIMIT_PER_MIN=30
   STACKEXCHANGE_API_BASE_URL=https://api.stackexchange.com/2.3
   STACKEXCHANGE_SITE=stackoverflow
   # опционально, если есть ключ
   STACKEXCHANGE_API_KEY=
   LOG_LEVEL=INFO
   ENVIRONMENT=development

   GOOGLE_API_KEY=<your_google_api_key>
   HF_TOKEN=<your_hf_token>
   ```
   Примечание: если хотите отключить внешние вызовы (stub‑LLM), поменяйте `LLM_PROVIDER=stub` и уберите `GOOGLE_API_KEY`.

3. **Поднимите инфраструктуру (Docker Compose)**  
   Минимальный набор: Postgres (для API), Redis (результаты Celery), RabbitMQ (брокер задач), S3/MinIO (файлы/отчёты). Все сервисы описаны в `docker-compose.yml`.
   ```bash
   docker-compose up -d
   ```
   Порты по умолчанию: Postgres `5432`, Redis `6379`, RabbitMQ `5672` + панель `15672`, MinIO `9000` + консоль `9001`.
   Доступы: RabbitMQ — `guest/guest` (панель http://localhost:15672), MinIO — `minio_admin/minio_admin_password` (консоль http://localhost:9001, endpoint http://localhost:9000). Учётки совпадают с переменными из `.env`.

   !!!Также необходимо зайти в minio и создать бакет с тем же названием, что и в .env

4. **Накатите миграции**
   ```bash
   alembic upgrade head
   ```

5. **Запустите приложение и фонового воркера**
   ```bash
   # API
   uvicorn app.main:app --reload --host 0.0.0.0 --port 8080

   # Celery воркер (отдельный терминал)
   celery -A app.workers.celery_app worker --loglevel=info
   ```
