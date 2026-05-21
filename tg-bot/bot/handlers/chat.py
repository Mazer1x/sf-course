"""Unified thin-client handler.

The Telegram bot is a *renderer* — all business logic lives on the API.
This handler:
  1. Creates a session on /start
  2. Forwards text / button clicks to the API
  3. Renders the API response as Telegram messages + InlineKeyboard
"""

import asyncio
import logging
import re
from typing import Any

from aiogram import Router, F
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from bot.keyboards.inline import build_keyboard
from bot.states import ChatStates
from services.api_client import ApiError, SurveyApiClient

logger = logging.getLogger(__name__)
router = Router(name="chat")

api = SurveyApiClient()


# ═══════════════════════════════════════
# SESSION HELPERS
# ═══════════════════════════════════════


async def _get_session_id(state: FSMContext) -> str | None:
    data = await state.get_data()
    return data.get("session_id")


async def _save_session_id(state: FSMContext, session_id: str) -> None:
    await state.set_state(ChatStates.active)
    await state.update_data(session_id=session_id)


async def _handle_validation_error(
    e: ApiError,
    target: Message | CallbackQuery,
    state: FSMContext,
) -> None:
    """Show the error message, then re-render the current question.

    This way the user sees what went wrong AND can retry immediately.
    """
    chat = target.message.chat if isinstance(target, CallbackQuery) else target.chat

    await chat.bot.send_message(
        chat_id=chat.id,
        text=e.message,
    )
    # Re-fetch current state from API and re-render the question
    session_id = await _get_session_id(state)
    if session_id:
        try:
            resp = await api.get_session(session_id)
            await _render(resp, target, state)
        except Exception:
            pass  # Silently fail — the error message is already shown


# ═══════════════════════════════════════
# RENDERING — API response → Telegram
# ═══════════════════════════════════════


def _md_to_tg(text: str) -> str:
    """Convert the API's lightweight markdown to Telegram HTML.

    API uses:  **bold**, _italic_, \\n line breaks, <a> links
    Telegram HTML: <b>, <i>, newlines, <a href="...">
    """
    if not text:
        return ""
    # **bold** → <b>bold</b>
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
    # _italic_ → <i>italic</i>  (but skip underscores inside URLs)
    text = re.sub(r"(?<!\w)_(.+?)_(?!\w)", r"<i>\1</i>", text)
    return text


def _format_summary(summary: list[dict[str, str]]) -> str:
    """Format summary rows as a readable block."""
    if not summary:
        return ""
    lines = ["\n<b>Ваши ответы:</b>\n"]
    for row in summary:
        label = row.get("label", "")
        value = row.get("value", "")
        lines.append(f"• <b>{label}</b>: {value}")
    return "\n".join(lines)


async def _render(
    resp: dict[str, Any],
    target: Message | CallbackQuery,
    state: FSMContext,
) -> None:
    """Render an API SessionStateResponse as a Telegram message.

    Mirrors the chat-ui's _renderState() logic.
    """
    question: dict = resp.get("question", {})
    step_type = question.get("step_type")
    text = _md_to_tg(question.get("text", ""))
    buttons = question.get("buttons", [])
    can_go_back = resp.get("can_go_back", False)
    summary = resp.get("summary")

    # Determine send target
    chat = target.message.chat if isinstance(target, CallbackQuery) else target.chat

    # ── Special step types (client-side animations) ──

    if step_type == "generate_start":
        await _render_generation(chat, resp, state)
        return

    if step_type == "deploy":
        await _render_deploy(chat, resp, state)
        return

    if step_type == "payment_process":
        await _render_payment_process(chat, resp, state)
        return

    if step_type == "edit_apply":
        await _render_edit_apply(chat, resp, state)
        return

    if step_type == "generate_done":
        await _render_generate_done(chat, resp, state)
        return

    if step_type == "done":
        await _render_done(chat, resp, state)
        return

    # ── Standard rendering ──

    # Append summary
    if summary:
        text += _format_summary(summary)

    # ── Input hint (mirrors chat-ui _setInput) ──
    input_enabled = question.get("input_enabled", False)
    hint = question.get("hint")

    if step_type == "file_upload":
        file_key = question.get("file_key", "")
        file_hints = {
            "logo": "Отправьте файл логотипа (PNG, JPG, SVG, WebP)",
            "materials": "Отправьте фото, видео или документ",
            "reviews": "Отправьте скриншот отзыва (PNG, JPG) или напишите текст",
            "cases": "Отправьте файл кейса (фото, видео, PDF, DOC)",
            "team_photo": "Отправьте фото сотрудника (PNG, JPG, WebP)",
            "certificates": "Отправьте файл сертификата (PNG, JPG, PDF)",
        }
        upload_hint = file_hints.get(file_key, "Отправьте файл")
        if text:
            text += f"\n\n<i>{upload_hint}</i>"
        else:
            text = f"<i>{upload_hint}</i>"
    elif input_enabled and hint:
        text += f"\n\n<i>{_md_to_tg(hint)}</i>"
    elif input_enabled and not hint and buttons:
        text += "\n\n<i>Введите ответ или выберите вариант</i>"

    if not text:
        text = "..."  # Telegram requires non-empty message

    markup = build_keyboard(buttons, can_go_back)

    await chat.bot.send_message(
        chat_id=chat.id,
        text=text,
        parse_mode="HTML",
        reply_markup=markup,
        disable_web_page_preview=True,
    )


# ── Animated special renderers ──


async def _render_generation(chat: Any, resp: dict, state: FSMContext) -> None:
    """Simulate generation progress (mirrors chat-ui _showGeneration)."""
    session_id = (await state.get_data()).get("session_id")

    msg = await chat.bot.send_message(
        chat_id=chat.id,
        text="<b>Генерируем 3 варианта сайта...</b>\n\nЭто займёт 2-3 минуты.",
        parse_mode="HTML",
    )
    steps = [
        ("-- Анализ стратегии...", 1.5),
        ("-- Формирование структуры...", 2.0),
        ("-- Генерация контента...", 2.5),
        ("-- Создание дизайна...", 3.0),
        ("-- Финальная сборка...", 1.5),
    ]
    progress = ""
    for step_text, delay in steps:
        progress += f"\n{step_text}"
        await msg.edit_text(
            f"<b>Генерируем 3 варианта сайта...</b>\n{progress}",
            parse_mode="HTML",
        )
        await asyncio.sleep(delay)
        progress = progress.replace("-- ", "+ ", 1)
    await msg.edit_text(
        f"<b>Генерируем 3 варианта сайта...</b>\n{progress}\n\nГотово!",
        parse_mode="HTML",
    )
    # Advance to generate_done via API
    if session_id:
        try:
            next_resp = await api.goto_state(session_id, "generate_done")
            await _render(next_resp, msg, state)
        except ApiError as e:
            await chat.bot.send_message(chat_id=chat.id, text=f"Ошибка: {e.message}")


async def _render_generate_done(chat: Any, resp: dict, state: FSMContext) -> None:
    """Show generated variants (mirrors chat-ui _showVariants)."""
    session_id = (await state.get_data()).get("session_id")

    text = (
        "<b>Готово! 3 варианта сайта:</b>\n\n"
        "1. <b>Вариант 1</b>: Минимализм и доверие\n"
        "2. <b>Вариант 2</b>: Яркость и энергия\n"
        "3. <b>Вариант 3</b>: Премиальность и статус"
    )
    buttons = [
        {"text": "Вариант 1", "action": "goto", "target": "select", "cls": None},
        {"text": "Вариант 2", "action": "goto", "target": "select", "cls": None},
        {"text": "Вариант 3", "action": "goto", "target": "select", "cls": None},
    ]
    markup = build_keyboard(buttons, can_go_back=False)
    msg = await chat.bot.send_message(
        chat_id=chat.id,
        text=text,
        parse_mode="HTML",
        reply_markup=markup,
    )
    # Override callback handling: these buttons use goto
    # The build_keyboard gives them btn:0, btn:1, btn:2
    # But we need them to call goto_state("select") instead of submit_answer
    # To handle this, we store custom mapping in FSM data
    await state.update_data(
        variant_select=True,
        variant_targets=["select", "select", "select"],
    )


async def _render_deploy(chat: Any, resp: dict, state: FSMContext) -> None:
    """Simulate deployment (mirrors chat-ui _showDeploy)."""
    session_id = (await state.get_data()).get("session_id")

    msg = await chat.bot.send_message(
        chat_id=chat.id,
        text="<b>Публикуем ваш сайт...</b>\n\nЭто займёт 1-2 минуты.",
        parse_mode="HTML",
    )
    steps = [
        ("-- Регистрация домена...", 2.0),
        ("-- Настройка хостинга...", 2.5),
        ("-- Загрузка файлов...", 3.0),
        ("-- Настройка SSL...", 1.5),
        ("-- Публикация сайта...", 2.0),
    ]
    progress = ""
    for step_text, delay in steps:
        progress += f"\n{step_text}"
        await msg.edit_text(
            f"<b>Публикуем ваш сайт...</b>\n{progress}",
            parse_mode="HTML",
        )
        await asyncio.sleep(delay)
        progress = progress.replace("-- ", "+ ", 1)
    await msg.edit_text(
        f"<b>Публикуем ваш сайт...</b>\n{progress}\n\nСайт опубликован!",
        parse_mode="HTML",
    )
    # Advance to done via API
    if session_id:
        try:
            next_resp = await api.goto_state(session_id, "done")
            await _render(next_resp, msg, state)
        except ApiError as e:
            await chat.bot.send_message(chat_id=chat.id, text=f"Ошибка: {e.message}")


async def _render_payment_process(chat: Any, resp: dict, state: FSMContext) -> None:
    """Simulate payment processing (mirrors chat-ui _showPaymentProcess)."""
    session_id = (await state.get_data()).get("session_id")

    msg = await chat.bot.send_message(
        chat_id=chat.id,
        text="Обработка платежа...",
        parse_mode="HTML",
    )
    await asyncio.sleep(3.0)
    await msg.edit_text("<b>Оплата прошла успешно!</b>", parse_mode="HTML")
    # Advance to deploy
    if session_id:
        try:
            next_resp = await api.goto_state(session_id, "deploy")
            await asyncio.sleep(1.0)
            await _render(next_resp, msg, state)
        except ApiError as e:
            await chat.bot.send_message(chat_id=chat.id, text=f"Ошибка: {e.message}")


async def _render_edit_apply(chat: Any, resp: dict, state: FSMContext) -> None:
    """Simulate applying edits (mirrors chat-ui _showEditApply)."""
    session_id = (await state.get_data()).get("session_id")

    msg = await chat.bot.send_message(
        chat_id=chat.id,
        text="Применяю изменения...",
        parse_mode="HTML",
    )
    await asyncio.sleep(2.5)
    await msg.edit_text("<b>Готово!</b> Изменения применены.", parse_mode="HTML")

    buttons = [
        {"text": "Ещё правки", "action": "goto", "target": "edits_menu", "cls": None},
        {"text": "Отлично, запускаем!", "action": "goto", "target": "rkn_type", "cls": "success"},
    ]
    markup = build_keyboard(buttons, can_go_back=False)
    await chat.bot.send_message(
        chat_id=chat.id,
        text="Что дальше?",
        parse_mode="HTML",
        reply_markup=markup,
    )
    await state.update_data(
        edit_apply_mode=True,
        edit_apply_targets=["edits_menu", "rkn_type"],
    )


async def _render_done(chat: Any, resp: dict, state: FSMContext) -> None:
    """Celebration! (mirrors chat-ui _showDone)."""
    question = resp.get("question", {})
    text = _md_to_tg(question.get("text", ""))
    buttons = question.get("buttons", [])
    if not text:
        domain = resp.get("answers", {}).get("domain", "mysite.ru")
        text = (
            f"<b>Ваш сайт опубликован!</b>\n\n"
            f"{domain}\n\n"
            "Спасибо, что выбрали <b>Automatoria</b>!"
        )
    markup = build_keyboard(buttons, can_go_back=False)
    await chat.bot.send_message(
        chat_id=chat.id,
        text=text,
        parse_mode="HTML",
        reply_markup=markup,
    )


# ═══════════════════════════════════════
# HANDLERS
# ═══════════════════════════════════════


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext) -> None:
    """Create a new API session and render the welcome state."""
    await state.clear()
    try:
        resp = await api.create_session(
            source="telegram",
            telegram_id=message.from_user.id,
        )
        session_id = resp.get("session_id")
        await _save_session_id(state, session_id)
        await _render(resp, message, state)
    except ApiError as e:
        await message.answer(
            f"Не удалось подключиться к серверу.\nОшибка: {e.message}",
        )
    except Exception as e:
        logger.exception("cmd_start error: %s", e)
        await message.answer("Сервер недоступен. Попробуйте позже.")


@router.callback_query(F.data == "restart")
async def cb_restart(callback: CallbackQuery, state: FSMContext) -> None:
    """Create a fresh session."""
    await callback.answer()
    await state.clear()
    try:
        resp = await api.create_session(
            source="telegram",
            telegram_id=callback.from_user.id,
        )
        session_id = resp.get("session_id")
        await _save_session_id(state, session_id)
        await _render(resp, callback, state)
    except ApiError as e:
        await callback.message.answer(f"Ошибка: {e.message}")


@router.callback_query(F.data == "back")
async def cb_back(callback: CallbackQuery, state: FSMContext) -> None:
    """Go to the previous step via API."""
    await callback.answer()
    session_id = await _get_session_id(state)
    if not session_id:
        await callback.message.answer("Сессия не найдена. Нажмите /start")
        return
    try:
        resp = await api.go_back(session_id)
        await _render(resp, callback, state)
    except ApiError as e:
        await callback.message.answer(f"Ошибка: {e.message}")


@router.callback_query(F.data.startswith("btn:"))
async def cb_button(callback: CallbackQuery, state: FSMContext) -> None:
    """Handle button click — forward to API as button_index."""
    await callback.answer()
    session_id = await _get_session_id(state)
    if not session_id:
        await callback.message.answer("Сессия не найдена. Нажмите /start")
        return

    idx_str = callback.data.split(":", 1)[1]
    try:
        idx = int(idx_str)
    except ValueError:
        return

    data = await state.get_data()

    # Special: variant selection (generate_done) — use goto
    if data.get("variant_select"):
        targets = data.get("variant_targets", [])
        if idx < len(targets):
            await state.update_data(variant_select=False, variant_targets=[])
            try:
                resp = await api.goto_state(session_id, targets[idx])
                await _render(resp, callback, state)
            except ApiError as e:
                await callback.message.answer(f"Ошибка: {e.message}")
            return

    # Special: edit_apply mode — use goto
    if data.get("edit_apply_mode"):
        targets = data.get("edit_apply_targets", [])
        if idx < len(targets):
            await state.update_data(edit_apply_mode=False, edit_apply_targets=[])
            try:
                resp = await api.goto_state(session_id, targets[idx])
                await _render(resp, callback, state)
            except ApiError as e:
                await callback.message.answer(f"Ошибка: {e.message}")
            return

    # Standard: submit button_index to API
    try:
        resp = await api.submit_answer(session_id, button_index=idx)
        # For toggle actions, update keyboard in-place instead of new message
        question = resp.get("question", {})
        if question.get("step_type") == "multi_select":
            buttons = question.get("buttons", [])
            can_go_back = resp.get("can_go_back", False)
            markup = build_keyboard(buttons, can_go_back)
            try:
                await callback.message.edit_reply_markup(reply_markup=markup)
            except Exception:
                # If edit fails, send a new message
                await _render(resp, callback, state)
        else:
            await _render(resp, callback, state)
    except ApiError as e:
        await callback.message.answer(f"Ошибка: {e.message}")


@router.message(ChatStates.active, F.text)
async def handle_text(message: Message, state: FSMContext) -> None:
    """Forward free-text answer to API."""
    session_id = await _get_session_id(state)
    if not session_id:
        await message.answer("Сессия не найдена. Нажмите /start")
        return
    text = (message.text or "").strip()
    if not text:
        return
    try:
        resp = await api.submit_answer(session_id, text=text)
        await _render(resp, message, state)
    except ApiError as e:
        await _handle_validation_error(e, message, state)


async def _upload_tg_file(
    message: Message,
    state: FSMContext,
    file_id: str,
    file_name: str,
) -> str | None:
    """Download file from Telegram and upload to media API. Returns URL or None on error."""
    session_id = await _get_session_id(state)
    if not session_id:
        return None

    # Get file_key from current session state
    try:
        session = await api.get_session(session_id)
        file_key = session.get("question", {}).get("file_key") or "materials"
    except Exception:
        file_key = "materials"

    try:
        tg_file = await message.bot.get_file(file_id)
        file_bytes = await message.bot.download_file(tg_file.file_path)
        content = file_bytes.read() if hasattr(file_bytes, "read") else bytes(file_bytes)
    except Exception as exc:
        logger.error("Failed to download Telegram file %s: %s", file_id, exc)
        await message.answer("Не удалось скачать файл из Telegram. Попробуйте ещё раз.")
        return None

    try:
        result = await api.upload_file(file_name, content, file_key)
        return result.get("url")
    except ApiError as exc:
        logger.error("Failed to upload file to media API: %s", exc)
        await message.answer(f"Ошибка загрузки файла: {exc.message}")
        return None


@router.message(ChatStates.active, F.photo)
async def handle_photo(message: Message, state: FSMContext) -> None:
    """Handle photo upload — download from Telegram and upload to media API."""
    session_id = await _get_session_id(state)
    if not session_id:
        await message.answer("Сессия не найдена. Нажмите /start")
        return

    photo = message.photo[-1]  # largest size
    file_name = f"photo_{photo.file_unique_id}.jpg"
    url = await _upload_tg_file(message, state, photo.file_id, file_name)
    if url is None:
        return

    try:
        resp = await api.submit_answer(session_id, text=url)
        await _render(resp, message, state)
    except ApiError as e:
        await _handle_validation_error(e, message, state)


@router.message(ChatStates.active, F.document)
async def handle_document(message: Message, state: FSMContext) -> None:
    """Handle document upload — download from Telegram and upload to media API."""
    session_id = await _get_session_id(state)
    if not session_id:
        await message.answer("Сессия не найдена. Нажмите /start")
        return

    doc = message.document
    file_name = doc.file_name or f"file_{doc.file_unique_id}"
    url = await _upload_tg_file(message, state, doc.file_id, file_name)
    if url is None:
        return

    try:
        resp = await api.submit_answer(session_id, text=url)
        await _render(resp, message, state)
    except ApiError as e:
        await _handle_validation_error(e, message, state)


@router.message()
async def handle_fallback(message: Message, state: FSMContext) -> None:
    """Catch-all: no active session."""
    current = await state.get_state()
    if current is None:
        await message.answer(
            "Нажмите /start чтобы начать создание сайта."
        )
