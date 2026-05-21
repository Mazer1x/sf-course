#!/usr/bin/env python3
"""
B2B Scenario Runner - запускает сценарии для разных типов бизнеса.
"""
import asyncio
import json
import os
import sys
from datetime import datetime
from dataclasses import dataclass, field
from typing import Optional
import importlib.util

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

# Добавляем корень tg-bot в путь
_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _root not in sys.path:
    sys.path.insert(0, _root)

from telethon import TelegramClient
from telethon.sessions import StringSession
from dotenv import load_dotenv

# Загружаем переменные из tests/.env
_env_path = os.path.join(_root, "tests", ".env")
load_dotenv(_env_path)

# Импортируем после настройки путей
from tests.bot_client import BotTestClient

API_ID = int(os.getenv("API_ID", "0"))
API_HASH = os.getenv("API_HASH", "")
SESSION_STRING = os.getenv("SESSION_STRING", "")
BOT_USERNAME = os.getenv("BOT_USERNAME", "")


@dataclass
class ScenarioStep:
    """Один шаг сценария."""
    action: str  # "text", "button", "photo"
    value: str
    field_name: str = ""
    expected_contains: str = ""  # Проверка что ответ содержит текст


@dataclass
class Scenario:
    """Сценарий тестирования."""
    name: str
    business_type: str
    description: str
    steps: list[ScenarioStep] = field(default_factory=list)
    
    # Ответы на вопросы
    brand_name: str = ""
    activity: str = ""
    audience: str = ""
    geo: str = "Россия"  # кнопка
    positioning: str = ""
    exclude_clients: str = "Пропустить"  # кнопка или текст
    competitors: str = "Нет"  # кнопка
    offer: str = ""
    offer_cards: list[dict] = field(default_factory=list)  # Карточки товаров/услуг
    usp: str = ""
    guarantees: str = ""
    price: str = "Средний"  # кнопка
    location: str = "Онлайн-бизнес"  # кнопка или текст
    objections: str = "Пропустить"
    site_goal: str = "Заявки"  # кнопка
    contact_type: str = "Telegram"  # кнопка
    contact_value: str = ""
    
    # Дизайн
    style: str = "На ваше усмотрение"
    logo_url: Optional[str] = None
    materials: list[str] = field(default_factory=list)  # URLs картинок
    social_proof: list[dict] = field(default_factory=list)  # Отзывы
    cases: list[dict] = field(default_factory=list)  # Кейсы
    achievements: list[str] = field(default_factory=list)  # Достижения
    team: list[dict] = field(default_factory=list)  # Команда
    certificates: list[str] = field(default_factory=list)  # Сертификаты
    faq: list[dict] = field(default_factory=list)  # FAQ
    typography: str = "Комфортно"  # кнопка
    animations: str = "Деликатные"  # кнопка
    domain_choice: str = "Предложить варианты"  # кнопка


@dataclass
class ScenarioResult:
    """Результат выполнения сценария."""
    scenario_name: str
    business_type: str
    success: bool
    steps_completed: int
    total_steps: int
    errors: list[str] = field(default_factory=list)
    dialog: list[dict] = field(default_factory=list)
    duration_seconds: float = 0


class ScenarioExecutor:
    """Исполнитель сценариев."""
    
    def __init__(self, bot: BotTestClient):
        self.bot = bot
        self.dialog = []
        self.current_step = 0
        self.last_bot_message = None  # Храним последнее сообщение бота для кнопок
    
    def _log(self, question: str, answer: str, buttons: list = None):
        self.dialog.append({
            "step": self.current_step,
            "question": question,
            "answer": answer,
            "buttons": buttons or [],
            "timestamp": datetime.now().isoformat(),
        })
    
    async def _answer_text(self, answer: str, field_name: str) -> str:
        """Отправить текстовый ответ."""
        self.current_step += 1
        print(f"  [{self.current_step}] {field_name}: {answer[:50]}{'...' if len(answer) > 50 else ''}")
        
        # Небольшая задержка перед отправкой
        await asyncio.sleep(0.5)
        
        response = await self.bot.send_and_wait(answer, timeout=20)
        self.last_bot_message = response  # Сохраняем для следующего клика
        buttons = await self.bot.get_inline_buttons(response)
        self._log(response.text, answer, [[b['text'] for b in row] for row in buttons])
        return response.text
    
    async def _answer_button(self, button_text: str, field_name: str) -> str:
        """Нажать кнопку."""
        self.current_step += 1
        print(f"  [{self.current_step}] {field_name}: {button_text} (кнопка)")
        
        # Задержка чтобы бот успел обновить сообщение
        await asyncio.sleep(0.7)
        
        # Получаем самое свежее сообщение бота с кнопками
        messages = await self.bot.client.get_messages(self.bot.bot_username, limit=5)
        fresh_message = None
        for msg in messages:
            if not msg.out and msg.reply_markup:
                # Берём первое (самое новое) сообщение с кнопками
                fresh_message = msg
                break
        
        if not fresh_message:
            fresh_message = self.last_bot_message
        
        # Проверяем, есть ли нужная кнопка в этом сообщении
        buttons_in_msg = await self.bot.get_inline_buttons(fresh_message)
        button_texts = [b['text'] for row in buttons_in_msg for b in row]
        
        if button_text not in button_texts:
            # Кнопка не найдена - ждём и пробуем ещё раз
            await asyncio.sleep(1.0)
            messages = await self.bot.client.get_messages(self.bot.bot_username, limit=5)
            for msg in messages:
                if not msg.out and msg.reply_markup:
                    check_buttons = await self.bot.get_inline_buttons(msg)
                    check_texts = [b['text'] for row in check_buttons for b in row]
                    if button_text in check_texts:
                        fresh_message = msg
                        break
        
        response = await self.bot.click_button(button_text, message=fresh_message)
        self.last_bot_message = response
        buttons = await self.bot.get_inline_buttons(response)
        self._log(response.text, f"{button_text} (кнопка)", [[b['text'] for b in row] for row in buttons])
        return response.text
    
    async def _add_offer_cards(self, cards: list[dict]) -> None:
        """Добавить карточки товаров/услуг (рекурсивно)."""
        if not cards:
            return
        
        for i, card in enumerate(cards):
            if i == 0:
                # Первая карточка - нажимаем кнопку "Добавить карточку товара/услуги"
                await self._answer_button("Добавить карточку товара/услуги", f"offer_card_{i+1}_start")
            # Для последующих карточек после "Да" бот уже показывает экран загрузки фото
            
            # Фото (если есть) или "Без фото"
            if card.get("photo"):
                # TODO: отправить фото
                await self._answer_button("Без фото", f"offer_card_{i+1}_photo")
            else:
                await self._answer_button("Без фото", f"offer_card_{i+1}_photo")
            
            # Название
            await self._answer_text(card.get("name", "Услуга"), f"offer_card_{i+1}_name")
            
            # Цена
            await self._answer_text(card.get("price", "По запросу"), f"offer_card_{i+1}_price")
            
            # Ещё товары?
            if i < len(cards) - 1:
                # Нажимаем "Да" - бот автоматически переходит к загрузке фото следующей карточки
                await self._answer_button("Да", f"offer_card_{i+1}_more")
            else:
                await self._answer_button("Нет", f"offer_card_{i+1}_more")
    
    async def _add_faq(self, faq_items: list[dict]) -> None:
        """Добавить FAQ (рекурсивно)."""
        if not faq_items:
            await self._answer_button("Нет", "faq")
            return
        
        await self._answer_button("Да, добавить вопросы", "faq_start")
        # Дополнительная задержка для синхронизации FSM после начала FAQ
        await asyncio.sleep(1.0)
        
        for i, item in enumerate(faq_items):
            # Вопрос
            await self._answer_text(item.get("question", "Вопрос?"), f"faq_{i+1}_question")
            # Ответ
            await self._answer_text(item.get("answer", "Ответ."), f"faq_{i+1}_answer")
            
            # Ещё вопросы?
            if i < len(faq_items) - 1:
                await self._answer_button("Да", f"faq_{i+1}_more")
            else:
                await self._answer_button("Нет", f"faq_{i+1}_more")
    
    async def _add_social_proof(self, reviews: list[dict]) -> None:
        """Добавить отзывы (рекурсивно)."""
        if not reviews:
            await self._answer_button("Нет", "social_proof")
            return
        
        await self._answer_button("Да, добавить", "social_proof_start")
        
        for i, review in enumerate(reviews):
            # Фото или пропуск - здесь сложная логика, упростим
            # Текст отзыва
            await self._answer_text(review.get("text", "Отличный сервис!"), f"review_{i+1}_text")
            # Имя автора
            await self._answer_text(review.get("author", "Клиент"), f"review_{i+1}_author")
            
            # Ещё отзывы?
            if i < len(reviews) - 1:
                await self._answer_button("Да", f"review_{i+1}_more")
            else:
                await self._answer_button("Нет", f"review_{i+1}_more")
    
    async def execute(self, scenario: Scenario) -> ScenarioResult:
        """Выполнить сценарий."""
        start_time = datetime.now()
        errors = []
        
        print(f"\n{'='*60}")
        print(f"СЦЕНАРИЙ: {scenario.name}")
        print(f"Тип бизнеса: {scenario.business_type}")
        print(f"{'='*60}")
        
        # Маппинг contact_type -> кнопка
        CONTACT_BUTTON_MAP = {
            "Telegram": "Telegram",
            "WhatsApp": "WhatsApp", 
            "Телефон": "Звонок",
            "Звонок": "Звонок",
            "Форма": "Онлайн запись / форма",
        }
        
        # Допустимые кнопки для price
        PRICE_BUTTONS = ["Низкий", "Средний", "Высокий", "Индивидуально"]
        
        try:
            # Сброс состояния
            self.bot._last_message_id = None
            self.dialog = []
            self.current_step = 0
            self.last_bot_message = None
            
            # 1. /start - сбрасываем состояние бота
            self.current_step += 1
            print(f"  [{self.current_step}] /start")
            
            # Отправляем /start и ждём ответа
            response = await self.bot.send_and_wait("/start", timeout=15)
            self.last_bot_message = response
            
            # Проверяем, что бот вернулся в начальное состояние
            buttons = await self.bot.get_inline_buttons(response)
            button_texts = [b['text'] for row in buttons for b in row]
            
            # Если бот показывает "Начать опрос сначала" - нажимаем её
            if "🔄 Начать опрос сначала" in button_texts:
                print(f"  [RESET] Обнаружено незавершённое состояние, сбрасываем...")
                response = await self.bot.click_button("🔄 Начать опрос сначала", message=response)
                self.last_bot_message = response
                buttons = await self.bot.get_inline_buttons(response)
                button_texts = [b['text'] for row in buttons for b in row]
            
            # Если всё ещё нет "Начать" - повторяем /start
            if "Начать" not in button_texts:
                print(f"  [RESET] Повторный /start...")
                await asyncio.sleep(2)
                response = await self.bot.send_and_wait("/start", timeout=15)
                self.last_bot_message = response
                buttons = await self.bot.get_inline_buttons(response)
            
            self._log(response.text, "/start", [[b['text'] for b in row] for row in buttons])
            
            # 2. Начать
            await self._answer_button("Начать", "welcome")
            
            # 3. brand_name
            await self._answer_text(scenario.brand_name, "brand_name")
            
            # 4. activity
            await self._answer_text(scenario.activity, "activity")
            
            # 5. audience
            await self._answer_text(scenario.audience, "audience")
            
            # 6. geo - кнопка или текст
            if scenario.geo in ["Россия", "СНГ", "Мир"]:
                await self._answer_button(scenario.geo, "geo")
            else:
                await self._answer_text(scenario.geo, "geo")
            
            # 7. positioning
            await self._answer_text(scenario.positioning, "positioning")
            
            # 8. exclude_clients
            if scenario.exclude_clients == "Пропустить":
                await self._answer_button("Пропустить", "exclude_clients")
            else:
                await self._answer_text(scenario.exclude_clients, "exclude_clients")
            
            # 9. competitors
            if scenario.competitors in ["Нет", "Добавить ссылки"]:
                await self._answer_button(scenario.competitors, "competitors")
            else:
                await self._answer_text(scenario.competitors, "competitors")
            
            # 10. offer (с карточками если есть)
            if scenario.offer_cards:
                await self._add_offer_cards(scenario.offer_cards)
            else:
                await self._answer_text(scenario.offer, "offer")
            
            # 11. usp
            if scenario.usp == "Пропустить" or not scenario.usp:
                await self._answer_button("Пропустить", "usp")
            else:
                await self._answer_text(scenario.usp, "usp")
            
            # 12. guarantees
            if scenario.guarantees == "Пропустить" or not scenario.guarantees:
                await self._answer_button("Пропустить", "guarantees")
            else:
                await self._answer_text(scenario.guarantees, "guarantees")
            
            # 13. price - кнопка или текст
            if scenario.price in PRICE_BUTTONS:
                await self._answer_button(scenario.price, "price")
            else:
                # Для "Ниже среднего", "Выше среднего" и т.п. - текстом
                await self._answer_text(scenario.price, "price")
            
            # 14. location
            if scenario.location in ["Онлайн-бизнес", "Нет"]:
                await self._answer_button(scenario.location, "location")
            else:
                # TODO: добавить адрес через "Указать адрес и часы"
                await self._answer_button("Онлайн-бизнес", "location")
            
            # 15. objections
            if scenario.objections == "Пропустить" or not scenario.objections:
                await self._answer_button("Пропустить", "objections")
            else:
                await self._answer_text(scenario.objections, "objections")
            
            # 16. site_goal
            await self._answer_button(scenario.site_goal, "site_goal")
            
            # 17. contact_choice - маппим в правильную кнопку
            contact_button = CONTACT_BUTTON_MAP.get(scenario.contact_type, scenario.contact_type)
            await self._answer_button(contact_button, "contact_choice")
            
            # 18. contact_value
            await self._answer_text(scenario.contact_value, "contact_value")
            
            # 19. strategy_summary
            await self._answer_button("Всё верно", "strategy_summary")
            
            # 20. style
            if scenario.style == "На ваше усмотрение":
                await self._answer_button("На ваше усмотрение", "style")
            else:
                await self._answer_text(scenario.style, "style")
            
            # 21. logo
            await self._answer_button("Нет логотипа", "logo")
            
            # 22. materials
            await self._answer_button("Нет материалов", "materials")
            
            # 23. social_proof
            if scenario.social_proof:
                await self._add_social_proof(scenario.social_proof)
            else:
                await self._answer_button("Нет", "social_proof")
            
            # 24. cases
            await self._answer_button("Нет", "cases")
            
            # 25. achievements
            await self._answer_button("Нет", "achievements")
            
            # 26. team
            await self._answer_button("Нет", "team")
            
            # 27. certificates
            await self._answer_button("Нет", "certificates")
            
            # 28. faq
            if scenario.faq:
                await self._add_faq(scenario.faq)
            else:
                await self._answer_button("Нет", "faq")
            
            # 29. typography
            await self._answer_button(scenario.typography, "typography")
            
            # 30. animations
            await self._answer_button(scenario.animations, "animations")
            
            # 31. design_summary
            await self._answer_button("Всё верно", "design_summary")
            
            # 32. domain_choice
            await self._answer_button(scenario.domain_choice, "domain_choice")
            
            # 33. domain_confirm (завершение)
            # На этом шаге может быть таймаут callback, так как бот обрабатывает финальную отправку
            try:
                await self._answer_button("Да, отправить", "domain_confirm")
            except Exception as final_err:
                # Если это таймаут на последнем шаге - считаем успехом
                if "BotResponseTimeout" in str(type(final_err).__name__) or "did not answer to the callback" in str(final_err):
                    print(f"  [INFO] Финальный шаг обработан (таймаут callback - ожидаемо)")
                    # Ждём немного и проверяем последнее сообщение
                    await asyncio.sleep(3)
                    messages = await self.bot.client.get_messages(self.bot.bot_username, limit=1)
                    if messages and "завершён" in (messages[0].text or "").lower():
                        print(f"  [OK] Бот подтвердил завершение: {messages[0].text[:50]}...")
                    else:
                        raise final_err
                else:
                    raise final_err
            
            success = True
            
        except Exception as e:
            import traceback
            success = False
            errors.append(str(e))
            errors.append(traceback.format_exc())
            print(f"  [ERROR] {e}")
        
        duration = (datetime.now() - start_time).total_seconds()
        
        result = ScenarioResult(
            scenario_name=scenario.name,
            business_type=scenario.business_type,
            success=success,
            steps_completed=self.current_step,
            total_steps=33,
            errors=errors,
            dialog=self.dialog,
            duration_seconds=duration,
        )
        
        status = "[OK]" if success else "[FAIL]"
        print(f"\n{status} {scenario.name} - {self.current_step} шагов за {duration:.1f}с")
        
        return result


def save_result(result: ScenarioResult, output_dir: str):
    """Сохранить результат сценария."""
    os.makedirs(output_dir, exist_ok=True)
    
    filename = f"{result.scenario_name.replace(' ', '_').lower()}.json"
    filepath = os.path.join(output_dir, filename)
    
    data = {
        "scenario_name": result.scenario_name,
        "business_type": result.business_type,
        "success": result.success,
        "steps_completed": result.steps_completed,
        "total_steps": result.total_steps,
        "errors": result.errors,
        "duration_seconds": result.duration_seconds,
        "dialog": result.dialog,
        "timestamp": datetime.now().isoformat(),
    }
    
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    
    print(f"  Результат сохранён: {filepath}")
    return filepath


async def run_scenarios(scenarios: list[Scenario], bot: BotTestClient) -> list[ScenarioResult]:
    """Запустить список сценариев."""
    results = []
    executor = ScenarioExecutor(bot)
    
    for scenario in scenarios:
        result = await executor.execute(scenario)
        results.append(result)
        
        # Сохраняем результат
        output_dir = f"tests/b2b/{scenario.business_type}"
        save_result(result, output_dir)
        
        # Пауза между сценариями
        await asyncio.sleep(2)
    
    return results


def print_summary(results: list[ScenarioResult]):
    """Вывести сводку результатов."""
    print("\n" + "=" * 70)
    print("СВОДКА РЕЗУЛЬТАТОВ")
    print("=" * 70)
    
    passed = sum(1 for r in results if r.success)
    failed = len(results) - passed
    
    print(f"\nВсего сценариев: {len(results)}")
    print(f"Успешно: {passed}")
    print(f"Ошибки: {failed}")
    
    if failed > 0:
        print("\nОшибки:")
        for r in results:
            if not r.success:
                print(f"  - {r.scenario_name}: {r.errors}")
    
    print("\nПо типам бизнеса:")
    by_type = {}
    for r in results:
        if r.business_type not in by_type:
            by_type[r.business_type] = {"passed": 0, "failed": 0}
        if r.success:
            by_type[r.business_type]["passed"] += 1
        else:
            by_type[r.business_type]["failed"] += 1
    
    for btype, stats in by_type.items():
        status = "[OK]" if stats["failed"] == 0 else "[FAIL]"
        print(f"  {status} {btype}: {stats['passed']}/{stats['passed'] + stats['failed']}")
