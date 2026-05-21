# Automatoria — Survey Server & Client

Платформа для сбора брифа (опрос), генерации сайта через LangGraph, личного кабинета и Telegram-бота. Репозиторий объединяет backend API, веб-интерфейс, инфраструктуру БД и вспомогательные сервисы.

## Что внутри

| Компонент | Путь | Назначение |
|-----------|------|------------|
| **API** | `api/` | FastAPI: опрос, auth, генерация, медиа, платежи, деплой |
| **Chat UI** | `chat-ui/` | React + Vite — основной веб-опросник |
| **DB** | `db/` | Docker Compose: PostgreSQL 14 + Redis 7 |
| **Telegram bot** | `tg-bot/` | Aiogram-бот с тем же сценарием опроса |
| **Server** | `server/` | Deploy API и вспомогательные сервисы на проде |
| **Kong** | `kong/` | Конфиг API-gateway (если используется) |

**Генерация сайтов** вынесена в отдельный репозиторий **[AutoAi](../AutoAi)** (LangGraph, граф `gen_graph`). Без него API отвечает, но шаг «Генерировать сайт» вернёт ошибку.

## Архитектура (локально)

```
Браузер :5173 (chat-ui)
    │  /api/* → Vite proxy
    ▼
API :8000 (Docker) ──► Postgres :5432, Redis :6379
    │
    └──► LangGraph :8123 (AutoAi на хосте, langgraph dev)
```

Продакшен: `api.automatoria.ru`, nginx + TLS, деплой через `.github/workflows/deploy.yml`.

## Требования

- Docker и Docker Compose v2
- Node.js 18+ и npm (для `chat-ui`)
- Python 3.11+ (для `tg-bot` и опционально API без Docker)
- Отдельно: репозиторий **AutoAi** и `langgraph-cli` для полного сценария генерации

## Быстрый старт (ревью / локальная проверка)

### 1. База данных

```bash
cd db
docker compose up -d
```

Проверка: контейнеры `db-postgres-1`, `db-redis-1` в статусе `healthy`.

> Учётные данные для dev заданы в `db/docker-compose.yml`. Для оценки безопасности: в проде их следует вынести в `.env`, не хранить в git.

### 2. API

```bash
cd api
cp .env.example .env
# Отредактировать .env при необходимости (см. раздел «Конфигурация»)

docker compose -f docker-compose.yml -f docker-compose.local.yml up -d --build
```

Проверка:

```bash
curl -s http://localhost:8000/api/v1/survey/health
# {"status":"ok","active_sessions":0}

curl -s http://localhost/api/v1/survey/health   # через nginx :80
```

Документация API: http://localhost:8000/docs (или http://localhost/docs через nginx).

`docker-compose.local.yml` — HTTP-nginx без Let's Encrypt (для локальной разработки). Прод-конфиг: `docker-compose.yml` + `nginx/nginx.conf` + сертификаты в `api/certbot/`.

### 3. AutoAi (генерация сайтов)

В **отдельном терминале**, из соседнего репозитория:

```bash
pip install "langgraph-cli[inmem]"
cd ../AutoAi   # путь к LangGraph-проекту
cp .env.example .env   # если есть; заполнить ключи LLM
langgraph dev --host 0.0.0.0 --port 8123
```

В `api/.env` должно быть:

```env
AUTOAI_URL=http://host.docker.internal:8123
AUTOAI_ASSISTANT_ID=gen_graph
```

Проверка:

```bash
curl -s http://localhost:8123/ok
# {"ok":true}
```

**Важно:** `langgraph dev` с `--host 127.0.0.1` недоступен из Docker-контейнера API — нужен `0.0.0.0`.

### 4. Веб-интерфейс

```bash
cd chat-ui
npm install
npm run dev
```

Открыть http://localhost:5173. Прокси Vite настроен на `http://localhost:8000` (`chat-ui/vite.config.ts`).

Для генерации в UI нужна **регистрация / вход** (JWT в cookie).

## Конфигурация

| Файл | В git | Описание |
|------|-------|----------|
| `api/.env.example` | да | Шаблон переменных API |
| `api/.env` | **нет** | Секреты и URL (копировать из example) |
| `tg-bot/.env.example` | да | Шаблон для бота |
| `.env` (корень) | **нет** | Прочие локальные переменные |

Основные переменные API (`api/src/config.py`):

- `DATABASE_URL`, `REDIS_URL` — хранилище
- `JWT_SECRET_KEY`, `API_KEY` — auth и bot→API
- `AUTOAI_URL`, `AUTOAI_ASSISTANT_ID` — LangGraph
- `OPENROUTER_API_KEY`, `RESEND_API_KEY`, `TOCHKA_*` — опционально для медиа, почты, платежей

Миграции: SQL в `db/migrations/`; таблицы также создаются при старте API (`init_db`).

## Тесты

```bash
# API (из каталога api, нужны зависимости Python)
pip install -r requirements.txt
pytest

# Chat UI
cd chat-ui
npm test          # Vitest
npm run e2e       # Playwright (нужен запущенный dev-сервер)
```

## Telegram-бот (опционально)

```bash
cd tg-bot
pip install -r requirements.txt
cp .env.example .env
# BOT_TOKEN, DATABASE_URL, REDIS_URL — те же Postgres/Redis, что и у API

python main.py
```

Подробнее: `tg-bot/README.md`, `tg-bot/TELEGRAM_BOT_GUIDE.md`.

## Типичные проблемы

| Симптом | Причина | Решение |
|---------|---------|---------|
| `env file api/.env not found` | Нет `.env` | `cp api/.env.example api/.env` |
| `curl localhost` пусто / connection refused :80 | nginx падает без SSL-сертов | Использовать `docker-compose.local.yml` |
| Vite: `ECONNREFUSED 127.0.0.1:8003` | Старый proxy-порт | В `vite.config.ts` target должен быть `:8000` |
| UI: **HTTP 500** при генерации | AutoAI не запущен или недоступен из Docker | `langgraph dev --host 0.0.0.0 --port 8123`, проверить `AUTOAI_URL` |
| В LangSmith нет новых threads | Запрос не дошёл до LangGraph (500 на API) | Логи: `docker logs api-api-1` |

## Безопасность (для ревьюера)

- Секреты: только в `.env` (в `.gitignore`). Шаблоны — `*.env.example`.
- `api/tmp/`, `api/certbot/` — в `.gitignore`.
- В dev-режиме `DEBUG=true` логи SQL могут содержать PII — не публиковать логи.
- Пароли в `db/docker-compose.yml` — dev-значения; для production рекомендуется вынести в env-файлы.

## CI / деплой

GitHub Actions: `.github/workflows/deploy.yml` — деплой API на сервер по push в `main`, инъекция секретов в `/opt/automatoria/api/.env`.

## Структура API (кратко)

- `src/survey/` — сессии опроса, ответы, запуск генерации
- `src/generator/` — клиент LangGraph Platform API
- `src/auth/` — регистрация, JWT, cookie
- `src/cabinet/` — личный кабинет пользователя
- `src/media/`, `src/files/` — медиа и загрузки
- `src/payments/` — интеграция Tochka

## Контакты и контекст

Проект **Automatoria** — автоматизация создания сайтов по брифу. Оценка: достаточно поднять пункты 1–4 «Быстрого старта»; полный E2E с генерацией требует AutoAi с валидными ключами LLM в `.env`.
