# Полное руководство по созданию Telegram-ботов с FSM, Redis и SQL

Руководство охватывает создание опросника с нуля: хранение ответов в Redis, авточекпоинты в SQL при прерывании диалога, теорию FSM и структуру проекта.

---

## Содержание

1. [Введение и архитектура](#1-введение-и-архитектура)
2. [Теория FSM (конечные автоматы)](#2-теория-fsm-конечные-автоматы)
3. [Выбор библиотеки и окружение](#3-выбор-библиотеки-и-окружение)
4. [Структура проекта](#4-структура-проекта)
5. [Подключение к базам данных](#5-подключение-к-базам-данных)
6. [Реализация FSM в aiogram](#6-реализация-fsm-в-aiogram)
7. [Опросник: Redis для ответов](#7-опросник-redis-для-ответов)
8. [Чекпоинты в SQL при прерывании](#8-чекпоинты-в-sql-при-прерывании)
9. [Сборка бота от начала до конца](#9-сборка-бота-от-начала-до-конца)
10. [Деплой и запуск](#10-деплой-и-запуск)

---

## 1. Введение и архитектура

### 1.1 Как устроен Telegram Bot API

- Бот общается с пользователями через **HTTP long polling** или **Webhook**.
- Каждое сообщение — объект **Update** с полями: `message`, `callback_query`, `inline_query` и т.д.
- У каждого пользователя есть уникальный `user_id`; у чата — `chat_id`. Для личных чатов `chat_id == user_id`.

### 1.2 Типичная архитектура бота с опросником

```
┌─────────────┐     ┌──────────────┐     ┌─────────────┐
│  Telegram   │────▶│  Bot (Python)│────▶│   Redis     │  ← текущие ответы, сессия
│   API      │◀────│  aiogram     │     │   (ответы)   │
└─────────────┘     └──────┬───────┘     └─────────────┘
                           │
                           ▼
                    ┌──────────────┐
                    │  PostgreSQL  │  ← чекпоинты, завершённые опросы
                    │  (SQL)       │
                    └──────────────┘
```

- **Redis**: быстрые данные сессии (текущий вопрос, накопленные ответы), TTL при необходимости.
- **SQL**: постоянное хранение чекпоинтов (на каком шаге остановился пользователь, сырые ответы) и финальных результатов опроса.

---

## 2. Теория FSM (конечные автоматы)

### 2.1 Что такое FSM

**Конечный автомат (Finite State Machine)** — модель, в которой:

- Есть конечное множество **состояний** (states).
- В каждый момент автомат находится ровно в одном состоянии.
- **Переходы** между состояниями происходят по **событиям** (ввод пользователя, таймаут, внешнее событие).

Для опросника:

- **Состояния** = шаги опроса (приветствие, вопрос 1, вопрос 2, …, завершение).
- **События** = ответ пользователя (текст, кнопка) или команда «отмена».
- **Данные** = накопленные ответы (в Redis) и последнее сохранённое состояние (в SQL для чекпоинтов).

### 2.2 Граф состояний опросника (пример)

```
     [START]
        │
        ▼
   ┌─────────┐
   │ Greeting│ ─── /cancel ──▶ [END]
   └────┬────┘
        │ ответ
        ▼
   ┌─────────┐     ответ      ┌─────────┐            ┌─────────┐
   │Question1│ ──────────────▶│Question2│ ── ... ──▶ │QuestionN│
   └────┬────┘                └────┬────┘            └────┬────┘
        │ /cancel                   │ /cancel              │
        ▼                           ▼                      ▼
     [END]                        [END]                  [END]
                                                                  │
                                                                  ▼
                                                            ┌──────────┐
                                                            │ Complete │
                                                            └──────────┘
```

### 2.3 Зачем FSM в опроснике

- Понятная логика: один обработчик на одно состояние (один вопрос).
- Защита от «прыжков»: пользователь не может случайно ответить на вопрос 5, находясь на вопросе 2.
- Восстановление: зная состояние (чекпоинт в SQL), можно продолжить с нужного шага.
- Масштабируемость: добавление нового вопроса = новое состояние и переходы.

---

## 3. Выбор библиотеки и окружение

### 3.1 aiogram 3.x (рекомендуется)

- Асинхронная библиотека (async/await).
- Встроенная поддержка FSM: `StatesGroup`, `State`, декораторы `@router.message(StateFilter(...))`.
- Хорошая документация и сообщество.
- Удобная работа с клавиатурами и callback-кнопками.

### 3.2 Окружение

- Python 3.10+.
- Пакеты: `aiogram`, `redis`, драйвер БД (`asyncpg` для PostgreSQL или `aiosqlite` для SQLite).

### 3.3 Переменные окружения

```env
BOT_TOKEN=123456:ABC-DEF...
REDIS_URL=redis://localhost:6379/0
DATABASE_URL=postgresql+asyncpg://user:pass@localhost:5432/survey_db
```

---

## 4. Структура проекта

Рекомендуемая структура для опросника с Redis и SQL:

```
survey_bot/
├── .env                    # Токен, REDIS_URL, DATABASE_URL (не коммитить)
├── .env.example
├── requirements.txt
├── README.md
│
├── config.py               # Загрузка настроек из .env
├── main.py                 # Точка входа: запуск polling/webhook
│
├── bot/
│   ├── __init__.py
│   ├── handlers/
│   │   ├── __init__.py
│   │   ├── start.py        # /start, приветствие
│   │   ├── survey.py       # Обработчики шагов опроса (FSM)
│   │   └── common.py       # /cancel, /help, неизвестные команды
│   ├── keyboards/
│   │   ├── __init__.py
│   │   └── survey.py       # Клавиатуры для вопросов
│   ├── middlewares/
│   │   ├── __init__.py
│   │   └── checkpoint.py   # Авто-чекпоинт при каждом переходе состояния
│   └── states/
│       ├── __init__.py
│       └── survey.py       # StatesGroup для опроса
│
├── storage/
│   ├── __init__.py
│   ├── redis_storage.py    # Работа с Redis: ответы, текущая сессия
│   └── db.py               # Подключение к SQL, миграции
│
├── models/
│   ├── __init__.py
│   └── survey.py           # SQLAlchemy модели: User, SurveySession, Checkpoint, Answer
│
├── services/
│   ├── __init__.py
│   ├── survey_service.py   # Бизнес-логика: сохранение ответа, чекпоинт, восстановление
│   └── checkpoint_service.py
│
└── migrations/             # Alembic (опционально)
    └── versions/
```

Кратко по ролям:

- **handlers** — только приём апдейтов и вызов сервисов.
- **storage** — низкоуровневый доступ к Redis и SQL.
- **services** — правила опроса, чекпоинты, восстановление.
- **models** — схема БД.
- **states** — объявление FSM-состояний.

---

## 5. Подключение к базам данных

### 5.1 Redis

**Назначение**: хранить текущие ответы опроса и служебные данные сессии (текущий шаг можно дублировать из FSM или хранить только в FSM, а в Redis — только ответы).

Установка:

```bash
pip install redis
```

Инициализация (один экземпляр на приложение):

```python
# storage/redis_storage.py
import json
from typing import Any, Optional
import redis.asyncio as redis
from config import settings

class RedisStorage:
    def __init__(self):
        self.client: Optional[redis.Redis] = None
        self.key_prefix = "survey"

    async def connect(self) -> None:
        self.client = redis.from_url(
            settings.REDIS_URL,
            encoding="utf-8",
            decode_responses=True,
        )

    async def disconnect(self) -> None:
        if self.client:
            await self.client.aclose()

    def _key(self, user_id: int, *parts: str) -> str:
        return ":".join([self.key_prefix, str(user_id)] + list(parts))

    async def set_answer(self, user_id: int, question_id: str, value: Any) -> None:
        if not self.client:
            return
        key = self._key(user_id, "answers")
        await self.client.hset(key, question_id, json.dumps(value, ensure_ascii=False))

    async def get_answers(self, user_id: int) -> dict[str, Any]:
        if not self.client:
            return {}
        key = self._key(user_id, "answers")
        raw = await self.client.hgetall(key)
        return {k: json.loads(v) for k, v in raw.items()} if raw else {}

    async def clear_answers(self, user_id: int) -> None:
        if not self.client:
            return
        key = self._key(user_id, "answers")
        await self.client.delete(key)
```

В опроснике: после каждого ответа сохраняем его в Redis; при завершении или восстановлении — читаем из Redis и при необходимости переносим в SQL.

### 5.2 SQL (PostgreSQL / SQLite)

**Назначение**: чекпоинты (user_id, state, step, payload), завершённые сессии опроса, итоговые ответы.

Установка (PostgreSQL):

```bash
pip install sqlalchemy[asyncio] asyncpg
```

Модели (пример):

```python
# models/survey.py
from datetime import datetime
from sqlalchemy import String, Integer, DateTime, Text, ForeignKey, JSON
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

class Base(DeclarativeBase):
    pass

class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    telegram_id: Mapped[int] = mapped_column(Integer, unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

class SurveyCheckpoint(Base):
    """Чекпоинт: на каком шаге остановился пользователь."""
    __tablename__ = "survey_checkpoints"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    telegram_id: Mapped[int] = mapped_column(Integer, index=True)
    state: Mapped[str] = mapped_column(String(64))   # имя состояния FSM
    step: Mapped[int] = mapped_column(Integer, default=0)
    payload: Mapped[dict] = mapped_column(JSON, nullable=True)  # доп. данные
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class SurveySession(Base):
    """Завершённая или прерванная сессия опроса (итоговый снимок)."""
    __tablename__ = "survey_sessions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    telegram_id: Mapped[int] = mapped_column(Integer, index=True)
    answers: Mapped[dict] = mapped_column(JSON, default=dict)  # {question_id: value}
    completed: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
```

Подключение (async):

```python
# storage/db.py
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from config import settings
from models.survey import Base

engine = create_async_engine(
    settings.DATABASE_URL,
    echo=False,
)
async_session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

async def init_db() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

async def get_session() -> AsyncSession:
    async with async_session() as session:
        yield session
```

Для SQLite URL будет вида: `sqlite+aiosqlite:///survey.db`. Пакет: `aiosqlite`.

---

## 6. Реализация FSM в aiogram

### 6.1 StatesGroup

Состояния объявляются как класс, наследующий `StatesGroup`; каждое состояние — экземпляр `State()`.

```python
# bot/states/survey.py
from aiogram.fsm.state import State, StatesGroup

class SurveyStates(StatesGroup):
    greeting = State()
    question_1 = State()
    question_2 = State()
    question_3 = State()
    complete = State()
```

Имена состояний (`greeting`, `question_1`, …) потом сохраняем в чекпоинте в SQL.

### 6.2 Регистрация FSM и хранение состояния

По умолчанию aiogram хранит FSM-состояние в памяти. Для бота с перезапусками и возможным восстановлением нужно хранить состояние в Redis.

Установка:

```bash
pip install aiogram redis
```

Подключение FSM storage в Redis:

```python
# main.py (фрагмент)
from aiogram.fsm.storage.redis import RedisStorage as FSMRedisStorage
import redis.asyncio as redis

redis_client = redis.from_url(settings.REDIS_URL, decode_responses=True)
storage = FSMRedisStorage(redis=redis_client)

bot = Bot(token=settings.BOT_TOKEN)
dp = Dispatcher(storage=storage)
```

Тогда состояние FSM будет сохраняться в Redis и переживёт перезапуск бота.

### 6.3 Обработчики по состояниям

Переход в состояние: `await state.set_state(SurveyStates.question_1)`.  
Очистка: `await state.clear()`.

Пример обработчика для одного шага:

```python
# bot/handlers/survey.py
from aiogram import Router, F
from aiogram.filters import Command
from aiogram.types import Message
from aiogram.fsm.context import FSMContext

from bot.states.survey import SurveyStates

router = Router()

@router.message(Command("start"))
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()
    await state.set_state(SurveyStates.greeting)
    await message.answer("Добро пожаловать в опрос. Ответьте на несколько вопросов.")
    # переход к первому вопросу можно сделать здесь или в отдельном хендлере
    await state.set_state(SurveyStates.question_1)
    await message.answer("Вопрос 1: Как вас зовут?")

@router.message(SurveyStates.question_1, F.text)
async def answer_question_1(message: Message, state: FSMContext):
    name = message.text.strip()
    # сохраняем ответ в Redis через сервис (см. ниже)
    # await survey_service.save_answer(message.from_user.id, "q1_name", name)
    await state.set_state(SurveyStates.question_2)
    await message.answer("Вопрос 2: Ваш email?")
```

Фильтр по состоянию: `SurveyStates.question_1` — только в этом состоянии будет вызван обработчик. Так реализуется FSM: один вопрос — одно состояние.

---

## 7. Опросник: Redis для ответов

### 7.1 Сервис опроса

Сервис объединяет: сохранение ответа в Redis, переход состояния, при необходимости — запись чекпоинта в SQL (лучше вынести в middleware или отдельный сервис чекпоинтов).

```python
# services/survey_service.py
from typing import Any
from storage.redis_storage import RedisStorage
from bot.states.survey import SurveyStates

# Маппинг: состояние -> идентификатор вопроса (для ключа в Redis)
STATE_TO_QUESTION = {
    SurveyStates.question_1.state: "q1_name",
    SurveyStates.question_2.state: "q2_email",
    SurveyStates.question_3.state: "q3_comment",
}

class SurveyService:
    def __init__(self, redis_storage: RedisStorage):
        self.redis = redis_storage

    async def save_answer(self, user_id: int, question_id: str, value: Any) -> None:
        await self.redis.set_answer(user_id, question_id, value)

    async def get_answers(self, user_id: int) -> dict[str, Any]:
        return await self.redis.get_answers(user_id)

    async def clear_answers(self, user_id: int) -> None:
        await self.redis.clear_answers(user_id)

    def get_question_id_by_state(self, state: str) -> str | None:
        return STATE_TO_QUESTION.get(state)
```

В обработчиках после валидации ответа вызываем `survey_service.save_answer(telegram_id, question_id, value)` и затем переходим в следующее состояние.

### 7.2 Валидация и повтор вопроса

Если ответ не подходит — не вызываем `save_answer`, не меняем состояние, просим ввести снова:

```python
@router.message(SurveyStates.question_2, F.text)
async def answer_question_2(message: Message, state: FSMContext):
    email = message.text.strip()
    if "@" not in email:
        await message.answer("Введите корректный email.")
        return
    await survey_service.save_answer(message.from_user.id, "q2_email", email)
    await state.set_state(SurveyStates.question_3)
    await message.answer("Вопрос 3: Комментарий (или /skip).")
```

---

## 8. Чекпоинты в SQL при прерывании

Идея: при каждом переходе состояния (или после каждого сохранённого ответа) записываем в SQL чекпоинт: `telegram_id`, текущее состояние, шаг, опционально payload. Если пользователь прервал диалог (закрыл чат, перезапустил бота), при следующем `/start` мы читаем последний чекпоинт и восстанавливаем состояние и, при необходимости, данные из Redis.

### 8.1 Сервис чекпоинтов

```python
# services/checkpoint_service.py
from datetime import datetime
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from models.survey import User, SurveyCheckpoint

class CheckpointService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_or_create_user(self, telegram_id: int) -> User:
        result = await self.session.execute(select(User).where(User.telegram_id == telegram_id))
        user = result.scalar_one_or_none()
        if not user:
            user = User(telegram_id=telegram_id)
            self.session.add(user)
            await self.session.commit()
            await self.session.refresh(user)
        return user

    async def save_checkpoint(self, telegram_id: int, state: str, step: int, payload: dict | None = None) -> None:
        user = await self.get_or_create_user(telegram_id)
        checkpoint = SurveyCheckpoint(
            user_id=user.id,
            telegram_id=telegram_id,
            state=state,
            step=step,
            payload=payload or {},
        )
        self.session.add(checkpoint)
        await self.session.commit()

    async def get_last_checkpoint(self, telegram_id: int) -> SurveyCheckpoint | None:
        result = await self.session.execute(
            select(SurveyCheckpoint)
            .where(SurveyCheckpoint.telegram_id == telegram_id)
            .order_by(SurveyCheckpoint.updated_at.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()
```

### 8.2 Middleware для авто-чекпоинта

После каждого успешного перехода состояния сохраняем чекпоинт. Удобно сделать это в middleware, который срабатывает после обработчика и смотрит на обновлённое состояние.

Вариант: в каждом обработчике опроса в конце вызывать `checkpoint_service.save_checkpoint(telegram_id, state, step)`. Альтернатива — middleware, который по факту смены состояния пишет в БД (тогда нужно передать в контекст сервис или сессию БД).

Пример вызова из обработчика (проще для старта):

```python
# В конце каждого обработчика опроса:
await checkpoint_service.save_checkpoint(
    message.from_user.id,
    state.state,  # текущее состояние после перехода
    step=current_step,
)
```

Чтобы не дублировать код, можно общий хелпер: «сохранить ответ, перейти в следующее состояние, записать чекпоинт».

### 8.3 Восстановление при /start

При команде `/start` проверяем, есть ли чекпоинт для этого `telegram_id`. Если есть — восстанавливаем состояние и предлагаем продолжить.

```python
@router.message(Command("start"))
async def cmd_start(message: Message, state: FSMContext):
    telegram_id = message.from_user.id
    async with async_session() as session:
        cp_service = CheckpointService(session)
        checkpoint = await cp_service.get_last_checkpoint(telegram_id)

    if checkpoint:
        # Восстанавливаем состояние FSM. В aiogram 3 state хранится как "SurveyStates:question_1".
        # Вариант 1: хранить в чекпоинте имя состояния (например "question_1") и маппить на State:
        state_map = {
            "greeting": SurveyStates.greeting,
            "question_1": SurveyStates.question_1,
            "question_2": SurveyStates.question_2,
            "question_3": SurveyStates.question_3,
        }
        restored = state_map.get(checkpoint.state.split(":")[-1] if ":" in checkpoint.state else checkpoint.state)
        if restored:
            await state.set_state(restored)
        await message.answer(
            "Вы прервали опрос ранее. Продолжаем с того места?\n"
            "Да — продолжаем, /cancel — начать заново."
        )
        # Можно отправить следующий вопрос по checkpoint.step
        return

    await state.clear()
    await state.set_state(SurveyStates.greeting)
    await message.answer("Добро пожаловать в опрос...")
    await state.set_state(SurveyStates.question_1)
    await message.answer("Вопрос 1: Как вас зовут?")
```

Важно: имена состояний в БД должны совпадать с именами в `SurveyStates` (например, `SurveyStates.question_1.state`).

### 8.4 Сохранение итоговой сессии в SQL

При переходе в состояние «опрос завершён» (или по кнопке «Отправить»):

1. Читаем все ответы из Redis через `survey_service.get_answers(telegram_id)`.
2. Создаём запись `SurveySession` с `answers` и `completed=True`.
3. Очищаем Redis для этого пользователя и при желании — чекпоинты (или помечаем сессию как завершённую).
4. Вызываем `state.clear()`.

Так у вас будет и быстрая работа во время опроса (Redis), и постоянная копия в SQL для анализа и восстановления.

---

## 9. Сборка бота от начала до конца

### 9.1 config.py

```python
# config.py
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    BOT_TOKEN: str
    REDIS_URL: str = "redis://localhost:6379/0"
    DATABASE_URL: str = "sqlite+aiosqlite:///survey.db"
    class Config:
        env_file = ".env"

settings = Settings()
```

### 9.2 main.py

```python
# main.py
import asyncio
import logging
from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.redis import RedisStorage
import redis.asyncio as redis

from config import settings
from storage.redis_storage import RedisStorage as AppRedisStorage
from storage.db import init_db
from bot.handlers import start, survey, common
from bot.states.survey import SurveyStates

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def on_startup(storage: AppRedisStorage):
    await init_db()
    await storage.connect()

async def main():
    redis_client = redis.from_url(settings.REDIS_URL, decode_responses=True)
    fsm_storage = RedisStorage(redis=redis_client)
    app_redis = AppRedisStorage()

    bot = Bot(token=settings.BOT_TOKEN)
    dp = Dispatcher(storage=fsm_storage)

    dp.include_router(start.router, prefix="/", tags=["start"])
    dp.include_router(survey.router, prefix="/", tags=["survey"])
    dp.include_router(common.router, tags=["common"])

    await on_startup(app_redis)
    try:
        await dp.start_polling(bot)
    finally:
        await app_redis.disconnect()

if __name__ == "__main__":
    asyncio.run(main())
```

### 9.3 Зависимости (requirements.txt)

```text
aiogram>=3.4.0
redis>=5.0.0
sqlalchemy[asyncio]>=2.0.0
asyncpg>=0.29.0
# или для SQLite: aiosqlite>=0.19.0
pydantic-settings>=2.0.0
```

### 9.4 Передача сервисов в обработчики

Сервисы (SurveyService, CheckpointService) нужно как-то передавать в хендлеры. Варианты:

1. **Простой**: глобальные объекты (создать при старте `app_redis`, `survey_service` и импортировать в handlers).
2. **Чище**: dependency injection через middleware — в `data` положить `survey_service` и `get_db_session`, в хендлере брать из `message.conf["survey_service"]` или через `HandlerArg` (в aiogram 3 можно передать зависимости в `router.message.register(..., survey_service=...)` или через фильтр/мидлварь).

Пример через простой глобальный сервис:

```python
# bot/handlers/survey.py
from services.survey_service import SurveyService
from storage.redis_storage import RedisStorage

app_redis = RedisStorage()  # инициализировать в main после connect
survey_service = SurveyService(app_redis)
```

В обработчиках вызывать `survey_service.save_answer(...)` и т.д.

---

## 10. Деплой и запуск

### 10.1 Локально

- Запустить Redis: `redis-server`.
- Создать БД и таблицы: в коде при первом запуске вызывается `init_db()` (create_all).
- Заполнить `.env` и запустить: `python main.py`.

### 10.2 Docker (пример)

```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
CMD ["python", "main.py"]
```

```yaml
# docker-compose.yml
services:
  bot:
    build: .
    env_file: .env
    depends_on:
      - redis
      - db
  redis:
    image: redis:7-alpine
  db:
    image: postgres:15-alpine
    environment:
      POSTGRES_USER: user
      POSTGRES_PASSWORD: pass
      POSTGRES_DB: survey_db
```

### 10.3 Webhook вместо long poll

Для продакшена часто используют webhook. В main вместо `start_polling` настраиваете `webhook` и запускаете aiohttp/Starlette на нужном URL; в настройках Bot API указываете этот URL. Детали см. в документации aiogram (Registering webhook, running app).

---

## Краткий чек-лист

| Задача | Где |
|--------|-----|
| Объявление шагов опроса | `bot/states/survey.py` (StatesGroup) |
| Хранение ответов во время опроса | Redis через `storage/redis_storage.py` и `services/survey_service.py` |
| Авто-чекпоинт при смене шага | `services/checkpoint_service.py` + вызов из обработчиков или middleware |
| Восстановление после прерывания | При `/start` — чтение последнего чекпоинта из SQL, set_state, предложение продолжить |
| Итоговое сохранение | При завершении опроса — чтение ответов из Redis, запись в `SurveySession`, очистка Redis |
| FSM storage при перезапуске бота | `RedisStorage` из aiogram для Dispatcher |

---

## 11. Дополнительные сценарии

### 11.1 Команда /cancel

При отмене очищаем FSM, опционально сохраняем прерванную сессию в SQL (без `completed`) и очищаем Redis.

```python
# bot/handlers/common.py
@router.message(Command("cancel"))
async def cmd_cancel(message: Message, state: FSMContext):
    current = await state.get_state()
    if not current:
        await message.answer("Нечего отменять.")
        return
    # Опционально: сохранить текущие ответы в SQL как прерванную сессию
    answers = await survey_service.get_answers(message.from_user.id)
    if answers:
        async with async_session() as session:
            session.add(SurveySession(
                telegram_id=message.from_user.id,
                answers=answers,
                completed=False,
            ))
            await session.commit()
    await survey_service.clear_answers(message.from_user.id)
    await state.clear()
    await message.answer("Опрос отменён. Нажмите /start, чтобы начать заново.")
```

### 11.2 Обработка ошибок и таймауты

- **Повтор при ошибке Redis/SQL**: обернуть вызовы в `try/except`, логировать и отправить пользователю «Временная ошибка, попробуйте позже».
- **Таймаут неактивности**: можно хранить в Redis время последнего сообщения и по cron или по следующему сообщению проверять: если прошло N часов — очистить FSM и Redis для этого пользователя или оставить чекпоинт как есть для восстановления.

### 11.3 Сохранение сессии в SQL при любом прерывании

Чтобы не терять данные при закрытии чата или падении бота:

1. **Авто-чекпоинт** уже сохраняет состояние и шаг в SQL при каждом переходе.
2. **Ответы** во время опроса лежат в Redis. При следующем заходе пользователя мы восстанавливаем состояние из чекпоинта; ответы за текущую «сессию» можно подгружать из Redis (если ключ ещё не истёк) или дублировать последние N ответов в `SurveyCheckpoint.payload`.
3. При **завершении** опроса (состояние `Complete`) или по **/cancel** — сохраняем полный снимок в `SurveySession` и очищаем Redis.

Так вы получаете: быстрые ответы в Redis, возможность продолжить с последнего шага по чекпоинту в SQL и финальный/прерванный снимок в `SurveySession`.

---

## 12. Краткая шпаргалка по aiogram FSM

| Действие | Код |
|----------|-----|
| Установить состояние | `await state.set_state(SurveyStates.question_1)` |
| Узнать текущее состояние | `current = await state.get_state()` |
| Очистить состояние и data | `await state.clear()` |
| Сохранить данные в state | `await state.update_data(key=value)` |
| Прочитать данные | `data = await state.get_data()` |
| Фильтр по состоянию в хендлере | `@router.message(SurveyStates.question_1, F.text)` |

### 12.1 Примеры обработки сообщений

**Команды (например `/start`, `/help`):**

```python
from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

router = Router()

@router.message(Command("start"))
async def cmd_start(message: Message):
    await message.answer("Привет! Отправь /help для справки.")

@router.message(Command("help"))
async def cmd_help(message: Message):
    await message.answer("Доступные команды: /start, /help, /cancel")
```

**Только текстовые сообщения:**

```python
from aiogram import Router, F
from aiogram.types import Message

router = Router()

@router.message(F.text)
async def handle_text(message: Message):
    text = message.text.strip()
    await message.answer(f"Вы написали: {text}")
```

**Текст с фильтром (например, только числа или конкретная строка):**

```python
@router.message(F.text.regexp(r"^\d+$"))
async def handle_number(message: Message):
    await message.answer("Вы ввели число.")

@router.message(F.text == "Да")
async def handle_yes(message: Message):
    await message.answer("Вы выбрали «Да».")
```

**Сообщение в определённом FSM-состоянии:**

```python
from aiogram.fsm.context import FSMContext
from bot.states.survey import SurveyStates

@router.message(SurveyStates.question_1, F.text)
async def answer_question_1(message: Message, state: FSMContext):
    name = message.text.strip()
    await state.update_data(name=name)
    await state.set_state(SurveyStates.question_2)
    await message.answer("Вопрос 2: Ваш email?")
```

**Фото, документы, голосовые:**

```python
@router.message(F.photo)
async def handle_photo(message: Message):
    file_id = message.photo[-1].file_id  # самое большое разрешение
    await message.answer("Фото получено.")

@router.message(F.document)
async def handle_document(message: Message):
    await message.answer(f"Документ: {message.document.file_name}")

@router.message(F.voice)
async def handle_voice(message: Message):
    await message.answer("Голосовое сообщение получено.")
```

**Callback от нажатия на кнопку (Inline Keyboard):**

```python
from aiogram.types import CallbackQuery

@router.callback_query(F.data == "confirm")
async def process_confirm(callback: CallbackQuery, state: FSMContext):
    await callback.answer("Принято.")
    await callback.message.edit_text("Вы подтвердили действие.")
    await state.clear()
```

**Несколько типов в одном роутере (приоритет по порядку регистрации):**

```python
# Сначала обрабатываются команды, потом текст в состоянии, потом любой текст
router.message.register(cmd_start, Command("start"))
router.message.register(answer_question_1, SurveyStates.question_1, F.text)
router.message.register(handle_text, F.text)
```

**Ответ пользователю и вспомогательные методы:**

```python
await message.answer("Текст")                    # отправить сообщение
await message.answer("Текст", reply_markup=kb)  # с клавиатурой
await message.reply("Ответ на ваше сообщение")   # ответ (reply)
await callback.answer()                          # убрать «часики» у кнопки
await callback.message.edit_text("Новый текст") # изменить сообщение с кнопками
```

---

Этого достаточно, чтобы написать опросник с нуля с сохранением ответов в Redis и авточекпоинтами в SQL при прерывании диалога. Структуру файлов и вызовы можно адаптировать под существующий код в `src/telegram_bot.py`.
