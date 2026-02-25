# Лабораторная работа №4: SEO + интеграция стороннего API

## 1. Страницы и индексация
- Публичные индексируемые страницы (frontend): `/`, `/guide`.
- Служебные/закрытые страницы: `/login`, `/app`, `/app/interviews/:interviewId`.
- Для закрытых страниц включен `noindex,nofollow` через динамические meta-теги.

## 2. Базовая SEO-оптимизация frontend
- Семантика: добавлены структурированные блоки контента (`h1-h3`, `section`, `article`) на публичных страницах.
- URL: унифицирована схема маршрутов (`/app/*` для приватной зоны, публичный контур отдельно).
- Динамические meta-теги: `title`, `description`, `robots`.
- Canonical: добавляется через `useSeoMeta`.
- Open Graph / social meta: `og:title`, `og:description`, `og:url`, `og:image`, Twitter card.

## 3. Техническая SEO-поддержка на FastAPI
- `GET /robots.txt`.
- `GET /sitemap.xml`.
- Корректные статусы: `404` (существующие проверки), `403` (auth-зависимости), `410` (`/v1/public/deprecated-resources`).
- JSON-LD: реализован на странице `/guide` (`FAQPage`).

## 4. Оптимизация производительности
- Ленивые тяжелые UI-компоненты: `QAList`, `MistakeList`, `SummaryPanel` (`React.lazy` + `Suspense`).
- Снижение лишних запросов: Q&A/ошибки/summary запрашиваются только при активной вкладке.
- Сжатие ответов backend: `GZipMiddleware`.
- Стабильность отображения: фиксированная минимальная высота таб-контента (`min-height`) и контролируемые состояния загрузки.

## 5. Интеграция стороннего API
- Сценарий: подбор материалов для подготовки по теме интервью.
- Endpoint: `GET /v1/public/learning-resources?topic=...&limit=...`.
- Серверный adapter/service:
  - `app/integrations/learning_resources.py`
  - `app/repositories/learning_resources.py`
- Ключи и настройки через env:
  - `STACKEXCHANGE_API_KEY` (опционально),
  - `EXTERNAL_API_TIMEOUT_SEC`,
  - `EXTERNAL_API_RETRY_ATTEMPTS`,
  - `EXTERNAL_API_RATE_LIMIT_PER_MIN`.
- Обработка ошибок: timeout/retry/rate limit + fallback (graceful degradation).
- Ответ нормализован: `title`, `url`, `summary`, `source`, `tags`.

## 6. Клиентская часть внешних данных
- Публичный UI-блок на `/` с поиском по теме.
- Реализованы состояния:
  - загрузка,
  - пустой результат,
  - ошибка,
  - degraded/fallback режим при недоступности внешнего API.

## 7. Проверка результата
- Backend тесты: `PYTHONPATH=. .venv/bin/pytest -q` (5 passed).
- Frontend сборка: `npm run build` (успешно).
- Ручная проверка:
  - `/robots.txt` и `/sitemap.xml` доступны;
  - SEO-мета и canonical выставляются на ключевых страницах;
  - `410 Gone` на `/v1/public/deprecated-resources`;
  - публичный поиск ресурсов работает даже при отказе внешнего API (fallback).
