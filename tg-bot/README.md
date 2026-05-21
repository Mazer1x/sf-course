# Telegram Survey Bot

Бот-опросник по карте диалога (conversation_map.uml): стратегический бриф → дизайн → домен и завершение. Ответы хранятся в Redis, при 5 мин простоя или в конце диалога переносятся в PostgreSQL (сущность Answer: вопрос — ответ). В конце диалога ответы отправляются на API.

## Структура

- **main.py** — порядок хендлеров (`include_router`), polling, фоновая задача 5 мин (Redis → PostgreSQL).
- **db/connections.py** — подключение и инициализация SQL и Redis.
- **db/migrations.py** — миграции БД (создание таблиц).
- **models/** — сущности SQL (User, SurveySession, **Answer**: вопрос, ответ).
- **bot/handlers/** — хендлеры: start, common, **inline_buttons** (inline-кнопки), **keyboard_buttons** (reply-клавиатура), **survey/** (три папки: strategy, design, domain_finish).
- **services/** — survey_service (Redis + flush в SQL), api_client (заглушка отправки на API), заглушка доп. вопросов в domain_finish.

## Запуск

1. Установить зависимости:
   ```bash
   cd tg-bot
   pip install -r requirements.txt
   ```

2. Создать `.env` (скопировать из `.env.example`):
   - `BOT_TOKEN` или `TELEGRAM_BOT_TOKEN`
   - `REDIS_URL`, `DATABASE_URL` (PostgreSQL с asyncpg)

3. Запустить Redis и PostgreSQL, затем бота:
   ```bash
   python main.py
   ```

Запуск только из каталога `tg-bot` (импорты относительно этого каталога).
