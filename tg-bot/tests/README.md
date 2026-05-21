# E2E Тестирование Telegram Бота

Автоматизированное тестирование бота с помощью Telethon (userbot).

## Как это работает

```
Тестовый скрипт (Telethon) <---> Telegram API <---> Ваш бот (aiogram)
```

Telethon создаёт "userbot" - клиент, который ведёт себя как реальный пользователь Telegram. Он отправляет сообщения вашему боту, нажимает кнопки и проверяет ответы.

## Установка

### 1. Установить зависимости

```bash
cd tg-bot
pip install -r requirements-test.txt
```

### 2. Получить API credentials

1. Зайти на https://my.telegram.org/apps
2. Войти через номер телефона
3. Создать приложение (App title, Short name - любые)
4. Скопировать `api_id` и `api_hash`

### 3. Создать конфигурацию

```bash
cp tests/.env.test.example tests/.env.test
```

Заполнить `tests/.env.test`:

```env
API_ID=12345678
API_HASH=your_api_hash_here
PHONE_NUMBER=+79001234567
BOT_USERNAME=your_bot_username
```

### 4. Первый запуск (авторизация)

```bash
python tests/run_tests.py --setup
```

При первом запуске попросит:
1. Код подтверждения из Telegram
2. Пароль 2FA (если включён)

После авторизации скопировать `SESSION_STRING` из консоли в `.env.test`.

## Запуск тестов

### Все тесты
```bash
pytest tests/ -v -s
```

### Конкретный тест
```bash
pytest tests/test_survey_flow.py::TestSurveyStart::test_start_command -v -s
```

### Тесты по сценариям
```bash
pytest tests/test_scenarios.py -v -s
```

### Интерактивный режим
```bash
python tests/run_tests.py --interactive
```

Команды в интерактивном режиме:
- `/start` - отправить /start
- `text <сообщение>` - отправить текст
- `click <текст кнопки>` - нажать кнопку
- `buttons` - показать доступные кнопки
- `scenario` - запустить сценарий
- `quit` - выйти

## Структура тестов

```
tests/
├── __init__.py
├── conftest.py          # Pytest fixtures
├── config.py            # Настройки тестов
├── bot_client.py        # Клиент для взаимодействия с ботом
├── scenarios.py         # Предопределённые сценарии
├── test_survey_flow.py  # Тесты survey flow
├── test_scenarios.py    # Запуск сценариев
├── run_tests.py         # CLI runner
├── .env.test.example    # Пример конфигурации
└── README.md
```

## Написание тестов

### Базовый тест

```python
@pytest.mark.asyncio
async def test_start_command(self, bot: BotTestClient):
    """Test /start command."""
    response = await bot.send_and_wait("/start")
    
    assert "Соберём сайт" in response.text
    
    buttons = await bot.get_inline_buttons(response)
    assert len(buttons) > 0
```

### Клик по кнопке

```python
@pytest.mark.asyncio
async def test_button_click(self, bot: BotTestClient):
    await bot.reset()  # /start
    
    # Клик по тексту кнопки
    response = await bot.click_button("Начать")
    
    # Клик по callback_data
    response = await bot.click_button_by_data("survey:ans:geo:Россия")
```

### Сценарий (последовательность шагов)

```python
from tests.scenarios import TestScenario, TestStep

SCENARIO = TestScenario(
    name="my_test",
    description="My test scenario",
    steps=[
        TestStep(action="send", value="/start", expect_contains="Соберём"),
        TestStep(action="click", value="Начать", expect_contains="бренд"),
        TestStep(action="send", value="Тест", expect_contains="занимаетесь"),
    ],
)
```

## BotTestClient API

### Основные методы

| Метод | Описание |
|-------|----------|
| `send_and_wait(text)` | Отправить сообщение и дождаться ответа |
| `click_button(text)` | Нажать inline кнопку по тексту |
| `click_button_by_data(data)` | Нажать inline кнопку по callback_data |
| `get_inline_buttons(message)` | Получить список кнопок из сообщения |
| `reset()` | Сбросить состояние (/start) |
| `send_photo(path)` | Отправить фото |
| `send_voice(path)` | Отправить голосовое |

## Советы

### Тестовый аккаунт

Лучше использовать отдельный Telegram аккаунт для тестов, чтобы:
- Не мешать основному аккаунту
- Избежать rate limits
- Иметь чистую историю с ботом

### Параллельные тесты

Тесты НЕ запускаются параллельно по умолчанию, т.к. используют один аккаунт. Для параллельного запуска нужны разные аккаунты.

### Отладка

Если тест падает, используйте интерактивный режим:

```bash
python tests/run_tests.py -i
```

### Rate Limits

Telegram может ограничивать частые запросы. Если видите `FloodWaitError`:
1. Увеличьте `BUTTON_CLICK_DELAY` в `.env.test`
2. Подождите указанное время
3. Используйте тестовый аккаунт
