"""Survey session management and state machine logic.

Handles:
- Session creation and retrieval (Redis cache + PostgreSQL fallback)
- State transitions (forward, back, goto)
- Answer storage
- Summary generation
- Domain generation
- Dirty tracking for periodic flush to PostgreSQL
"""

from __future__ import annotations

import json
import logging
import re
import uuid
from typing import Any
from datetime import datetime, timezone

from sqlalchemy import select

from src.config import settings
from src.database import async_session_factory, get_redis
from src.shared.exceptions import (
    InvalidTransitionError,
    NotFoundError,
    ValidationError,
)
from src.survey.flow import (
    DESIGN_LABELS,
    FLOW,
    STRATEGY_LABELS,
    Button,
    StepDef,
)
from src.survey.schemas import (
    AnswerSubmit,
    ButtonResponse,
    QuestionResponse,
    SessionStateResponse,
    SummaryRow,
)

logger = logging.getLogger(__name__)

# ─── Redis key prefixes ───
_SESSION_PREFIX = "session:"
_DIRTY_SET = "dirty_sessions"
_USER_TG_PREFIX = "user_session:tg:"

_FILE_UPLOAD_KEYS = {"logo", "materials", "reviews", "cases", "team_photo", "certificates"}


class Session:
    """Survey session — cached in Redis, persisted to PostgreSQL."""

    __slots__ = (
        "session_id",
        "source",
        "telegram_id",
        "user_id",
        "current_state",
        "answers",
        "selected_variant",
        "return_to_summary",
        "created_at",
        "updated_at",
    )

    def __init__(self, source: str = "web", telegram_id: int | None = None):
        self.session_id: str = uuid.uuid4().hex
        self.source: str = source
        self.telegram_id: int | None = telegram_id
        self.user_id: int | None = None
        self.current_state: str = "welcome"
        self.answers: dict[str, str] = {}
        self.selected_variant: int | None = None
        self.return_to_summary: str | None = None
        now = datetime.now(timezone.utc)
        self.created_at: datetime = now
        self.updated_at: datetime = now

    def touch(self) -> None:
        self.updated_at = datetime.now(timezone.utc)

    # ── Serialization ──

    def to_dict(self) -> dict:
        return {
            "session_id": self.session_id,
            "source": self.source,
            "telegram_id": self.telegram_id,
            "user_id": self.user_id,
            "current_state": self.current_state,
            "answers": self.answers,
            "selected_variant": self.selected_variant,
            "return_to_summary": self.return_to_summary,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
        }

    @classmethod
    def from_dict(cls, data: dict) -> Session:
        obj = cls.__new__(cls)
        obj.session_id = data["session_id"]
        obj.source = data.get("source", "web")
        obj.telegram_id = data.get("telegram_id")
        obj.user_id = data.get("user_id")
        obj.current_state = data.get("current_state", "welcome")
        obj.answers = data.get("answers", {})
        obj.selected_variant = data.get("selected_variant")
        obj.return_to_summary = data.get("return_to_summary")
        obj.created_at = (
            datetime.fromisoformat(data["created_at"])
            if isinstance(data.get("created_at"), str)
            else data.get("created_at", datetime.now(timezone.utc))
        )
        obj.updated_at = (
            datetime.fromisoformat(data["updated_at"])
            if isinstance(data.get("updated_at"), str)
            else data.get("updated_at", datetime.now(timezone.utc))
        )
        return obj


# ═══════════════════════════════════════
# STORAGE LAYER: Redis (cache) + PG (source of truth)
# ═══════════════════════════════════════


async def _save_session(session: Session) -> None:
    """Save session to Redis cache and mark as dirty for PG flush."""
    r = get_redis()
    data = json.dumps(session.to_dict(), ensure_ascii=False)
    ttl = settings.SESSION_TTL_MINUTES * 60
    pipe = r.pipeline()
    pipe.set(f"{_SESSION_PREFIX}{session.session_id}", data, ex=ttl)
    pipe.sadd(_DIRTY_SET, session.session_id)
    # User-session mapping for session resumption
    if session.telegram_id is not None:
        pipe.set(
            f"{_USER_TG_PREFIX}{session.telegram_id}",
            session.session_id,
            ex=ttl,
        )
    await pipe.execute()


async def _load_session(session_id: str) -> Session:
    """Load session: Redis first (cache), then PG (source of truth)."""
    r = get_redis()
    data = await r.get(f"{_SESSION_PREFIX}{session_id}")
    if data is not None:
        return Session.from_dict(json.loads(data))

    # Cache miss → read-through from PostgreSQL
    session = await _load_from_pg(session_id)
    if session is None:
        raise NotFoundError("Session", session_id)
    # Re-cache in Redis
    await _save_session(session)
    logger.info("Session %s re-cached from PG", session_id)
    return session


async def _load_from_pg(session_id: str) -> Session | None:
    """Load session from PostgreSQL (fallback when Redis TTL expired).

    Reconstructs the flat answers dict from normalized AnswerRecord rows.
    """
    from src.survey.models import AnswerRecord, SurveySessionRecord

    async with async_session_factory() as db:
        result = await db.execute(
            select(SurveySessionRecord).where(
                SurveySessionRecord.id == session_id
            )
        )
        record = result.scalar_one_or_none()
        if record is None:
            return None

        # Load normalized answers and rebuild flat dict
        ans_result = await db.execute(
            select(AnswerRecord).where(AnswerRecord.session_id == session_id)
        )
        answers_dict: dict[str, str] = {}
        for ans in ans_result.scalars():
            answers_dict[ans.question_key] = ans.answer_value or ""

        return Session.from_dict(
            {
                "session_id": record.id,
                "source": record.source,
                "telegram_id": record.telegram_id,
                "current_state": record.current_state,
                "answers": answers_dict,
                "selected_variant": record.selected_variant,
                "return_to_summary": record.return_to_summary,
                "created_at": record.created_at.isoformat()
                if record.created_at
                else None,
                "updated_at": record.updated_at.isoformat()
                if record.updated_at
                else None,
            }
        )


def _get_step(state_name: str) -> StepDef:
    step = FLOW.get(state_name)
    if step is None:
        raise ValidationError(f"Unknown state: {state_name}", details={"state": state_name})
    return step


def _button_to_response(btn: Button) -> ButtonResponse:
    return ButtonResponse(
        text=btn.text,
        action=btn.action,
        target=btn.target,
        key=btn.key,
        value=btn.value,
        cls=btn.cls,
    )


def _build_strategy_summary(answers: dict[str, str]) -> list[SummaryRow]:
    rows: list[SummaryRow] = []
    for key, label in STRATEGY_LABELS.items():
        val = answers.get(key)
        if val and val != "Пропустить":
            rows.append(SummaryRow(label=label, key=key, value=_display_value(key, val)))
    return rows


def _build_design_summary(answers: dict[str, str]) -> list[SummaryRow]:
    rows: list[SummaryRow] = []
    for key, label in DESIGN_LABELS.items():
        val = answers.get(key)
        if val and val != "Пропустить":
            rows.append(SummaryRow(label=label, key=key, value=_display_value(key, val)))
    return rows


def _build_rkn_summary(answers: dict[str, str]) -> list[SummaryRow]:
    rkn_type = answers.get("rkn_type", "Физлицо")
    if rkn_type == "Физлицо":
        fields = [
            ("rkn_type", "Статус"),
            ("rkn_name", "ФИО"),
            ("rkn_email", "Email"),
            ("rkn_phone", "Телефон"),
            ("rkn_city", "Город"),
        ]
    elif rkn_type == "ИП":
        fields = [
            ("rkn_type", "Статус"),
            ("rkn_name", "ФИО ИП"),
            ("rkn_ogrnip", "ОГРНИП"),
            ("rkn_inn", "ИНН"),
            ("rkn_address", "Адрес регистрации"),
            ("rkn_email", "Email"),
        ]
    else:  # ООО
        fields = [
            ("rkn_type", "Статус"),
            ("rkn_name", "Наименование"),
            ("rkn_ogrn", "ОГРН"),
            ("rkn_inn", "ИНН"),
            ("rkn_kpp", "КПП"),
            ("rkn_address", "Юр. адрес"),
            ("rkn_email", "Email"),
        ]
    return [
        SummaryRow(label=label, key=key, value=answers.get(key, "—"))
        for key, label in fields
        if answers.get(key)
    ]


def _generate_domains(brand_name: str) -> list[str]:
    """Generate domain suggestions based on brand name."""
    clean = re.sub(r"[^a-zа-яё0-9]", "", brand_name.lower())
    if not clean:
        clean = "mysite"
    # Transliterate basic Cyrillic
    translit_map = {
        "а": "a", "б": "b", "в": "v", "г": "g", "д": "d",
        "е": "e", "ё": "yo", "ж": "zh", "з": "z", "и": "i",
        "й": "y", "к": "k", "л": "l", "м": "m", "н": "n",
        "о": "o", "п": "p", "р": "r", "с": "s", "т": "t",
        "у": "u", "ф": "f", "х": "kh", "ц": "ts", "ч": "ch",
        "ш": "sh", "щ": "shch", "ъ": "", "ы": "y", "ь": "",
        "э": "e", "ю": "yu", "я": "ya",
    }
    latin = "".join(translit_map.get(c, c) for c in clean)
    if not latin:
        latin = "mysite"
    return [
        f"{latin}.ru",
        f"{latin}-pro.ru",
        f"{latin}-studio.com",
        f"get{latin}.ru",
        f"{latin}-online.ru",
    ]


def _truncate(text: str, max_len: int = 60) -> str:
    if len(text) <= max_len:
        return text
    return text[: max_len - 3].rstrip() + "..."


# Keys whose answers are file URLs — display filename instead of raw URL
_FILE_URL_KEYS = frozenset({"logo", "materials", "reviews", "cases", "team_photo", "certificates"})


def _display_value(key: str, val: str) -> str:
    """Return a human-readable display value for a summary row."""
    if key in _FILE_URL_KEYS and "http" in val:
        return "Загружено ✓"
    return _truncate(val)


def _get_pending_contact_channels(session: Session) -> list[str]:
    """Return list of selected contact channels that don't have details yet."""
    pending = []
    channel_to_link = {
        "cta_telegram": "cta_telegram_link",
        "cta_whatsapp": "cta_whatsapp_link",
        "cta_phone": "cta_phone_link",
        "cta_form": "cta_form_link",
    }
    for channel, link_key in channel_to_link.items():
        if session.answers.get(channel) == "1" and not session.answers.get(link_key):
            pending.append(channel)
    return pending


# File type rules per file_key
FILE_TYPE_RULES: dict[str, tuple[tuple[str, ...], str]] = {
    "logo": (
        ('.png', '.jpg', '.jpeg', '.svg', '.webp'),
        "Логотип: PNG, JPG, SVG или WebP",
    ),
    "materials": (
        ('.png', '.jpg', '.jpeg', '.svg', '.webp', '.mp4', '.mov', '.avi',
         '.pdf', '.doc', '.docx', '.txt', '.pptx', '.xls', '.xlsx'),
        "Материалы: изображения, видео, PDF, DOC, TXT, PPTX, XLS",
    ),
    "reviews": (
        ('.png', '.jpg', '.jpeg', '.webp', '.pdf'),
        "Отзывы: скриншоты (PNG, JPG, WebP) или PDF",
    ),
    "cases": (
        ('.png', '.jpg', '.jpeg', '.webp', '.mp4', '.mov',
         '.pdf', '.doc', '.docx', '.pptx'),
        "Кейсы: изображения, видео, PDF, DOC, PPTX",
    ),
    "team_photo": (
        ('.png', '.jpg', '.jpeg', '.webp'),
        "Фото: PNG, JPG или WebP",
    ),
    "certificates": (
        ('.png', '.jpg', '.jpeg', '.webp', '.pdf'),
        "Сертификаты: PNG, JPG, WebP или PDF",
    ),
}


def _extract_file_url_and_desc(text: str) -> tuple[str, str | None]:
    """Parse URL and optional AI description from any file submission format.

    Handles:
    - Plain URL: "https://media.automatoria.ru/file/abc"
    - New chat-ui: "https://...\\t<description>"
    - Old chat-ui: "Изображение загружено: https://... Описание: <description>"
    """
    import re

    # New format: url\tdescription (tab-separated)
    if "\t" in text:
        url_part, desc_part = text.split("\t", 1)
        return url_part.strip(), desc_part.strip() or None

    # Old format: "Изображение загружено: <url> Описание: <desc>"
    url_match = re.search(r"https?://\S+", text)
    if url_match:
        url = url_match.group().rstrip(".")
        desc_match = re.search(r"Описание:\s*(.+)$", text, re.DOTALL)
        desc = desc_match.group(1).strip() if desc_match else None
        return url, desc

    # Plain — return as-is (will fail validation if not a URL)
    return text, None


def _validate_file_type(file_key: str, filename: str) -> None:
    """Validate file extension for a given upload context."""
    lowered_input = filename.lower().strip()

    # URLs returned by media API do not include file extensions:
    # https://media.automatoria.ru/file/<id>
    # They are trusted outputs from our upload pipeline and should pass validation.
    if lowered_input.startswith(("http://", "https://")) and "/file/" in lowered_input:
        return

    rules = FILE_TYPE_RULES.get(file_key)
    if not rules:
        return  # No rules for this key — allow anything
    valid_ext, hint = rules
    if not any(lowered_input.endswith(ext) for ext in valid_ext):
        raise ValidationError(
            f"Неподходящий формат файла. {hint}",
            details={"filename": filename, "allowed_extensions": list(valid_ext)},
        )


def _is_case_text_description(value: str) -> bool:
    """Return True when case input looks like plain text, not a file reference."""
    lowered = value.lower().strip()
    case_ext = FILE_TYPE_RULES["cases"][0]
    return not any(lowered.endswith(ext) for ext in case_ext)


def _is_reviews_text_description(value: str) -> bool:
    """Return True when review input is plain text, not a file reference."""
    lowered = value.lower().strip()
    review_ext = FILE_TYPE_RULES["reviews"][0]
    return not any(lowered.endswith(ext) for ext in review_ext)


def _is_materials_text_description(value: str) -> bool:
    """Return True when materials input is plain text, not a file reference."""
    lowered = value.lower().strip()
    material_ext = FILE_TYPE_RULES["materials"][0]
    return not any(lowered.endswith(ext) for ext in material_ext)


def _extract_file_source(value: str) -> str:
    """Extract file source URL from plain URL or JSON payload.

    Supported payload format:
    {"img":{"source":"https://...","description":"..."}}
    """
    parsed = _parse_img_answer(value)
    if parsed:
        img = parsed.get("img")
        if isinstance(img, dict):
            source = img.get("source")
            if isinstance(source, str) and source.strip():
                return source.strip()
    return value.strip()


def _parse_files_answer(value: str) -> dict[str, Any] | None:
    """Parse multiple-file answer payload.

    Supported payload format:
    {"files":[{"source":"https://...","description":"..."}, ...]}
    """
    value = value.strip()
    if not value.startswith("{"):
        return None

    try:
        parsed = json.loads(value)
    except json.JSONDecodeError:
        return None

    if not isinstance(parsed, dict):
        return None

    files = parsed.get("files")
    if not isinstance(files, list) or not files:
        return None

    normalized: list[dict[str, Any]] = []
    for item in files:
        if not isinstance(item, dict):
            continue
        source = item.get("source")
        if not isinstance(source, str) or not source.strip():
            continue
        row: dict[str, Any] = {"source": source.strip()}
        description = item.get("description")
        if isinstance(description, str) and description.strip():
            row["description"] = description.strip()
        normalized.append(row)

    if not normalized:
        return None

    return {"files": normalized}


def _parse_img_answer(value: str) -> dict[str, Any] | None:
    """Parse image answer payload from text if it is valid JSON."""
    value = value.strip()
    if not value.startswith("{"):
        return None

    try:
        parsed = json.loads(value)
    except json.JSONDecodeError:
        return None

    if not isinstance(parsed, dict):
        return None
    img_obj = parsed.get("img")
    if not isinstance(img_obj, dict):
        return None
    source = img_obj.get("source")
    if not isinstance(source, str) or not source.strip():
        return None

    normalized_img: dict[str, Any] = {"source": source.strip()}
    description = img_obj.get("description")
    if isinstance(description, str) and description.strip():
        normalized_img["description"] = description.strip()

    return {"img": normalized_img}


def _to_export_answer(value: str) -> Any:
    """Convert stored answer string into export-friendly typed value."""
    files_parsed = _parse_files_answer(value)
    if files_parsed is not None:
        return files_parsed
    parsed = _parse_img_answer(value)
    return parsed if parsed is not None else value


def _extract_file_sources(value: str) -> list[str]:
    """Extract one or more file sources from plain/JSON payload."""
    files_parsed = _parse_files_answer(value)
    if files_parsed is not None:
        return [str(row["source"]).strip() for row in files_parsed["files"]]

    img_parsed = _parse_img_answer(value)
    if img_parsed is not None:
        img = img_parsed.get("img")
        if isinstance(img, dict) and isinstance(img.get("source"), str):
            return [img["source"].strip()]

    return [value.strip()]


def _validate_input(validation_type: str, value: str) -> None:
    """Validate input based on validation type. Raises ValidationError if invalid."""
    if validation_type == "inn":
        # INN should be 10 or 12 digits
        digits = re.sub(r"\D", "", value)
        if len(digits) not in (10, 12):
            raise ValidationError(
                "ИНН должен содержать 10 (для ООО) или 12 (для ИП/физлица) цифр",
                details={"field": "inn", "value": value},
            )
    elif validation_type == "phone":
        # Phone should have at least 10-11 digits
        digits = re.sub(r"\D", "", value)
        if len(digits) < 10 or len(digits) > 15:
            raise ValidationError(
                "Введите корректный номер телефона (например: +7 999 123 45 67)",
                details={"field": "phone", "value": value},
            )
    elif validation_type == "email":
        # Basic email validation
        email_pattern = r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$"
        if not re.match(email_pattern, value):
            raise ValidationError(
                "Введите корректный email (например: name@example.com)",
                details={"field": "email", "value": value},
            )
    elif validation_type == "ogrn":
        digits = re.sub(r"\D", "", value)
        if len(digits) != 13:
            raise ValidationError(
                "ОГРН должен содержать 13 цифр",
                details={"field": "ogrn", "value": value},
            )
    elif validation_type == "ogrnip":
        digits = re.sub(r"\D", "", value)
        if len(digits) != 15:
            raise ValidationError(
                "ОГРНИП должен содержать 15 цифр",
                details={"field": "ogrnip", "value": value},
            )
    elif validation_type == "kpp":
        digits = re.sub(r"\D", "", value)
        if len(digits) != 9:
            raise ValidationError(
                "КПП должен содержать 9 цифр",
                details={"field": "kpp", "value": value},
            )
    elif validation_type == "fio":
        words = value.strip().split()
        if len(words) < 3:
            raise ValidationError(
                "Введите ФИО полностью (Фамилия Имя Отчество)",
                details={"field": "fio", "value": value},
            )
        for w in words:
            if not w[0].isupper():
                raise ValidationError(
                    "Каждое слово ФИО должно начинаться с заглавной буквы",
                    details={"field": "fio", "value": value},
                )


def _build_question(step: StepDef, session: Session) -> QuestionResponse:
    """Build the question response for a step, handling dynamic content."""
    text = step.text
    buttons = [_button_to_response(b) for b in step.buttons]

    # Handle dynamic types
    if step.step_type == "strategy_summary":
        text = "📋 **Саммари стратегии**\n\nВсё верно?"
    elif step.step_type == "design_summary":
        text = "🎨 **Подтверждение контента и дизайна**\n\nВсё верно?"
    elif step.step_type == "domain_gen":
        brand = session.answers.get("brand_name", "mysite")
        domains = _generate_domains(brand)
        session.answers["_domains"] = ",".join(domains)
        text = "🌐 **Варианты доменов:**\n\n"
        text += "\n".join(f"{i + 1}. **{d}**" for i, d in enumerate(domains))
        buttons = [
            ButtonResponse(text=d, action="answer", key="domain", value=d, target="domain_confirm")
            for d in domains
        ]
        buttons.append(ButtonResponse(text="Ещё варианты", action="goto", target="domain_gen", cls="secondary"))
        buttons.append(ButtonResponse(text="Ввести свой", action="goto", target="domain_user", cls="secondary"))
    elif step.step_type == "domain_confirm":
        domain = session.answers.get("domain", "example.ru")
        text = f"Домен **{domain}** свободен!\n\nПодтвердите выбор домена."
    elif step.step_type == "select_variant":
        v = session.selected_variant or 1
        text = f"Вы выбрали **Вариант {v}**. Что дальше?"
    elif step.step_type == "rkn_summary":
        text = "📋 **Проверьте данные**"
    elif step.step_type == "rkn_edit":
        text = "Какие данные хотите изменить?"
        rkn_type = session.answers.get("rkn_type", "Физлицо")
        if rkn_type == "Физлицо":
            buttons = [
                ButtonResponse(text="ФИО", action="goto", target="rkn_fiz_name"),
                ButtonResponse(text="Email", action="goto", target="rkn_fiz_email"),
                ButtonResponse(text="Телефон", action="goto", target="rkn_fiz_phone"),
                ButtonResponse(text="Город", action="goto", target="rkn_fiz_city"),
                ButtonResponse(text="Изменить статус", action="goto", target="rkn_type", cls="secondary"),
                ButtonResponse(text="Назад к данным", action="goto", target="rkn_summary", cls="back"),
            ]
        elif rkn_type == "ИП":
            buttons = [
                ButtonResponse(text="ФИО ИП", action="goto", target="rkn_ip_name"),
                ButtonResponse(text="ОГРНИП", action="goto", target="rkn_ip_ogrnip"),
                ButtonResponse(text="ИНН", action="goto", target="rkn_ip_inn"),
                ButtonResponse(text="Адрес", action="goto", target="rkn_ip_address"),
                ButtonResponse(text="Email", action="goto", target="rkn_ip_email"),
                ButtonResponse(text="Изменить статус", action="goto", target="rkn_type", cls="secondary"),
                ButtonResponse(text="Назад к данным", action="goto", target="rkn_summary", cls="back"),
            ]
        else:  # ООО
            buttons = [
                ButtonResponse(text="Наименование", action="goto", target="rkn_ooo_name"),
                ButtonResponse(text="ОГРН", action="goto", target="rkn_ooo_ogrn"),
                ButtonResponse(text="ИНН", action="goto", target="rkn_ooo_inn"),
                ButtonResponse(text="КПП", action="goto", target="rkn_ooo_kpp"),
                ButtonResponse(text="Адрес", action="goto", target="rkn_ooo_address"),
                ButtonResponse(text="Email", action="goto", target="rkn_ooo_email"),
                ButtonResponse(text="Изменить статус", action="goto", target="rkn_type", cls="secondary"),
                ButtonResponse(text="Назад к данным", action="goto", target="rkn_summary", cls="back"),
            ]
    elif step.step_type == "payment":
        promo = session.answers.get("promo")
        price = 5000
        discount_text = ""
        if promo:
            price = 4500  # 10% discount for any promo
            discount_text = f"\n_Промокод применён: -{500} ₽_"
        text = (
            "💳 **Итого к оплате**\n\n"
            f"Создание сайта: {price:,} ₽\n"
            "Домен: включён\n"
            f"Хостинг 1 мес: включён{discount_text}\n\n"
            f"**Итого: {price:,} ₽**"
        )
        # Hidden promo: users can type promo code in chat field
        buttons = [
            ButtonResponse(text="Перейти к оплате", action="goto", target="payment_method", cls="success"),
        ]
    elif step.step_type == "generate_done":
        deploy_url = session.answers.get("_deploy_url")
        error = session.answers.get("_generate_error")
        if error:
            text = f"⚠️ **Ошибка при генерации**\n\n{error}\n\nПопробуйте запустить снова."
            buttons = [ButtonResponse(text="Попробовать снова", action="goto", target="generate_start", cls="secondary")]
        elif deploy_url:
            text = f"✅ **Ваш сайт готов!**\n\nПредпросмотр сайта отображается справа."
        else:
            text = "⏳ **Генерация завершена, ссылка формируется...**"
    elif step.step_type == "done":
        domain = session.answers.get("domain", "mysite.ru")
        text = (
            f"🎉 **Ваш сайт опубликован!**\n\n"
            f'🌐 <a href="https://{domain}" target="_blank">{domain}</a>\n\n'
            f"Спасибо, что выбрали **Automatoria**!"
        )
        buttons = [
            ButtonResponse(text="Оставить отзыв", action="goto", target="feedback", cls="success"),
        ]
    elif step.step_type == "feedback":
        text = (
            "Мы только в начале своего пути и будем очень благодарны за обратную связь!\n\n"
            'Напишите нам: <a href="https://t.me/Pan_V_O" target="_blank">@Pan_V_O</a> в Telegram\n\n'
            "_Ваши предложения помогут сделать сервис лучше._"
        )
    elif step.step_type == "multi_select":
        # Show which items are selected with checkmarks
        new_buttons = []
        for b in step.buttons:
            if b.action == "toggle" and b.key:
                is_selected = session.answers.get(b.key) == "1"
                prefix = "✓ " if is_selected else ""
                new_buttons.append(ButtonResponse(
                    text=prefix + b.text,
                    action=b.action,
                    target=b.target,
                    key=b.key,
                    value=b.value,
                    cls="selected" if is_selected else None,
                ))
            else:
                new_buttons.append(_button_to_response(b))
        buttons = new_buttons
    # Dynamic "same number" button for phone/whatsapp
    if session.current_state == "contact_phone" and session.answers.get("cta_whatsapp_link"):
        wa_num = session.answers["cta_whatsapp_link"]
        buttons.append(ButtonResponse(
            text=f"Тот же номер ({wa_num})",
            action="answer", key="cta_phone_link", value=wa_num,
            target="contact_details", cls="secondary",
        ))
    elif session.current_state == "contact_whatsapp" and session.answers.get("cta_phone_link"):
        ph_num = session.answers["cta_phone_link"]
        buttons.append(ButtonResponse(
            text=f"Тот же номер ({ph_num})",
            action="answer", key="cta_whatsapp_link", value=ph_num,
            target="contact_details", cls="secondary",
        ))

    if step.step_type == "contact_details":
        # Determine which contact details to collect based on selections
        pending_channels = _get_pending_contact_channels(session)
        if pending_channels:
            # Redirect to first pending channel
            channel = pending_channels[0]
            target_map = {
                "cta_telegram": "contact_telegram",
                "cta_whatsapp": "contact_whatsapp",
                "cta_phone": "contact_phone",
                "cta_form": "contact_form",
            }
            channel_names = {
                "cta_telegram": "Telegram",
                "cta_whatsapp": "WhatsApp",
                "cta_phone": "Звонок",
                "cta_form": "Форма",
            }
            text = f"Укажите данные для **{channel_names.get(channel, channel)}**:"
            buttons = []
        else:
            # All details collected, go to summary
            text = "Все контактные данные собраны!"
            buttons = [
                ButtonResponse(text="Продолжить", action="goto", target="strategy_summary", cls="success"),
            ]

    return QuestionResponse(
        text=text,
        hint=step.hint,
        input_enabled=step.input_enabled,
        input_key=step.input_key,
        buttons=buttons,
        step_type=step.step_type,
        file_key=step.file_key,
    )


def _build_summary(step: StepDef, session: Session) -> list[SummaryRow] | None:
    if step.step_type == "strategy_summary":
        return _build_strategy_summary(session.answers)
    if step.step_type == "design_summary":
        return _build_design_summary(session.answers)
    if step.step_type == "rkn_summary":
        return _build_rkn_summary(session.answers)
    return None


def _session_to_response(session: Session) -> SessionStateResponse:
    step = _get_step(session.current_state)
    question = _build_question(step, session)
    summary = _build_summary(step, session)

    # Filter out internal keys from answers, but keep ones needed by frontend
    _PUBLIC_INTERNAL_KEYS = {"_deploy_url", "_edit_count"}
    public_answers = {
        k: v for k, v in session.answers.items()
        if not k.startswith("_") or k in _PUBLIC_INTERNAL_KEYS
    }

    requires_auth = (
        session.current_state == "generate_start"
        and session.user_id is None
    )

    return SessionStateResponse(
        session_id=session.session_id,
        state=session.current_state,
        stage=step.stage.value,
        progress=step.progress,
        question=question,
        can_go_back=step.prev_state is not None,
        prev_state=step.prev_state,
        answers=public_answers,
        summary=summary,
        requires_auth=requires_auth,
    )


# ═══════════════════════════════════════
# PUBLIC API
# ═══════════════════════════════════════


async def create_session(
    source: str = "web",
    telegram_id: int | None = None,
    user_id: int | None = None,
) -> SessionStateResponse:
    """Create a new survey session and return the welcome state."""
    session = Session(source=source, telegram_id=telegram_id)
    session.user_id = user_id
    await _save_session(session)
    return _session_to_response(session)


async def get_session(session_id: str) -> SessionStateResponse:
    """Get the current state of a session."""
    session = await _load_session(session_id)
    return _session_to_response(session)


async def get_active_by_telegram_id(telegram_id: int) -> SessionStateResponse:
    """Find active session for a Telegram user (for session resumption)."""
    r = get_redis()
    # Check Redis mapping first
    session_id = await r.get(f"{_USER_TG_PREFIX}{telegram_id}")
    if session_id:
        try:
            return await get_session(session_id)
        except NotFoundError:
            pass  # Mapping stale, try PG

    # Fallback: search PG by telegram_id
    from src.survey.models import SurveySessionRecord

    async with async_session_factory() as db:
        result = await db.execute(
            select(SurveySessionRecord)
            .where(SurveySessionRecord.telegram_id == telegram_id)
            .order_by(SurveySessionRecord.updated_at.desc())
            .limit(1)
        )
        record = result.scalar_one_or_none()
        if record is None:
            raise NotFoundError("Session", f"telegram_id={telegram_id}")
        return await get_session(record.id)


async def submit_answer(session_id: str, answer: AnswerSubmit) -> SessionStateResponse:
    """Submit an answer and advance to the next state."""
    session = await _load_session(session_id)
    step = _get_step(session.current_state)

    next_state: str | None = None

    if answer.button_index is not None:
        # Button click — always use built question to include dynamic buttons
        question = _build_question(step, session)
        all_buttons_resp = question.buttons
        if answer.button_index >= len(all_buttons_resp):
            raise ValidationError(
                "Invalid button index",
                details={"max_index": len(all_buttons_resp) - 1},
            )
        btn = all_buttons_resp[answer.button_index]

        # Handle toggle action for multi-select
        if btn.action == "toggle" and btn.key:
            current = session.answers.get(btn.key)
            if current == "1":
                del session.answers[btn.key]  # Unselect
            else:
                session.answers[btn.key] = "1"  # Select
            # Stay on same state for toggle
            session.touch()
            await _save_session(session)
            return _session_to_response(session)

        # Store answer if button has key/value
        if btn.key and btn.value and btn.action != "toggle":
            session.answers[btn.key] = btn.value

        # Track variant selection
        if btn.key == "_variant" and btn.value:
            try:
                session.selected_variant = int(btn.value)
            except ValueError:
                pass

        next_state = btn.target

        # Set return_to_summary when leaving edit menus
        _EDIT_TO_SUMMARY = {
            "strategy_edit": "strategy_summary",
            "design_edit": "design_summary",
            "rkn_edit": "rkn_summary",
        }
        if session.current_state in _EDIT_TO_SUMMARY:
            session.return_to_summary = _EDIT_TO_SUMMARY[session.current_state]
        elif btn.target in ("strategy_summary", "design_summary", "rkn_summary"):
            session.return_to_summary = None

        # If editing from summary, return there after answer-type buttons
        if session.return_to_summary and btn.action == "answer":
            next_state = session.return_to_summary
            session.return_to_summary = None

        # Increment product index when looping back to add another product
        if session.current_state == "product_more" and next_state == "product_name":
            idx = int(session.answers.get("_product_idx", 0))
            session.answers["_product_idx"] = str(idx + 1)

        # Increment review index when looping back to add another review
        if session.current_state == "reviews_more" and next_state == "reviews_input":
            idx = int(session.answers.get("_review_idx", 0))
            session.answers["_review_idx"] = str(idx + 1)

        # Increment case index when looping back to add another case (not same-case extra files)
        if session.current_state == "cases_more" and next_state == "cases_input":
            idx = int(session.answers.get("_case_idx", 0))
            session.answers["_case_idx"] = str(idx + 1)

    elif answer.text is not None:
        # Free text input
        if not step.input_enabled:
            raise ValidationError("Text input is not enabled for this step")
        
        text_val = answer.text.strip()
        
        # Validation
        if step.validation:
            _validate_input(step.validation, text_val)
        
        # File upload step: extract clean URL + auto-generated description
        auto_desc: str | None = None
        if step.file_key:
            skip_prefixes = ("Нет ", "Пропустить", "Без ")
            stripped = text_val.strip()
            # Tab-separated URL+description or legacy "Изображение загружено:" (not JSON payloads)
            if not stripped.startswith("{") and (
                "\t" in text_val or "Изображение загружено:" in text_val
            ):
                text_val, extracted_desc = _extract_file_url_and_desc(text_val)
                if extracted_desc:
                    auto_desc = extracted_desc
            if not any(text_val.startswith(p) for p in skip_prefixes):
                file_sources = _extract_file_sources(text_val)
                # cases_input also allows plain text description in addition to files
                is_cases_text = (
                    step.file_key == "cases"
                    and len(file_sources) == 1
                    and _is_case_text_description(file_sources[0])
                )
                # reviews_input allows either screenshot/pdf OR plain review text
                is_reviews_text = (
                    step.file_key == "reviews"
                    and len(file_sources) == 1
                    and _is_reviews_text_description(file_sources[0])
                )
                # materials step also accepts plain text in addition to file uploads
                is_materials_text = (
                    step.file_key == "materials"
                    and len(file_sources) == 1
                    and _is_materials_text_description(file_sources[0])
                )
                if not (is_cases_text or is_reviews_text or is_materials_text):
                    for file_source in file_sources:
                        _validate_file_type(step.file_key, file_source)

        if step.input_key:
            _PRODUCT_STATES = {"product_name", "product_photo", "product_desc", "product_price"}
            if session.current_state in _PRODUCT_STATES:
                idx = int(session.answers.get("_product_idx", 0))
                session.answers[f"product_{idx}_{step.input_key}"] = text_val
            elif session.current_state == "reviews_input":
                idx = int(session.answers.get("_review_idx", 0))
                session.answers[f"review_{idx}_text"] = text_val
            elif session.current_state == "reviews_desc":
                idx = int(session.answers.get("_review_idx", 0))
                session.answers[f"review_{idx}_desc"] = text_val
            elif session.current_state == "cases_input":
                idx = int(session.answers.get("_case_idx", 0))
                session.answers[f"case_{idx}_file"] = text_val
            elif session.current_state == "cases_desc":
                idx = int(session.answers.get("_case_idx", 0))
                session.answers[f"case_{idx}_desc"] = text_val
            else:
                session.answers[step.input_key] = text_val

        # Check for return_to_summary (edit flow returns to summary)
        if session.return_to_summary:
            next_state = session.return_to_summary
            session.return_to_summary = None  # Clear after use
        elif step.return_to:
            next_state = step.return_to
        else:
            next_state = step.next_state

        # Always persist AI-generated file description under indexed or flat key.
        if auto_desc and step.file_key:
            if session.current_state == "reviews_input":
                idx = int(session.answers.get("_review_idx", 0))
                session.answers[f"review_{idx}_desc"] = auto_desc
            elif session.current_state == "cases_input":
                idx = int(session.answers.get("_case_idx", 0))
                session.answers[f"case_{idx}_desc"] = auto_desc
            else:
                session.answers[f"{step.file_key}_desc"] = auto_desc

        # Auto-skip description step: if next step is a *_desc companion,
        # store the auto-generated description and advance past it
        if answer.attachments:
            session.answers["edit_attachments"] = json.dumps(
                [a.model_dump() for a in answer.attachments]
            )

        if next_state and next_state in FLOW and not session.return_to_summary:
            next_step = FLOW[next_state]
            is_desc_step = (
                next_step.step_type is None
                and next_step.input_key
                and next_step.input_key.endswith("_desc")
                and next_step.next_state is not None
            )
            if is_desc_step:
                if auto_desc and next_step.input_key:
                    if session.current_state == "reviews_input":
                        idx = int(session.answers.get("_review_idx", 0))
                        session.answers[f"review_{idx}_desc"] = auto_desc
                    elif session.current_state == "cases_input":
                        idx = int(session.answers.get("_case_idx", 0))
                        session.answers[f"case_{idx}_desc"] = auto_desc
                    else:
                        session.answers[next_step.input_key] = auto_desc
                next_state = next_step.next_state

    else:
        raise ValidationError("Either text or button_index must be provided")

    if next_state is None:
        raise InvalidTransitionError(
            session.current_state,
            "none",
            "No target state for this action",
        )

    # Handle contact_details redirect - check for more pending channels
    if next_state == "contact_details":
        pending = _get_pending_contact_channels(session)
        if pending:
            target_map = {
                "cta_telegram": "contact_telegram",
                "cta_whatsapp": "contact_whatsapp",
                "cta_phone": "contact_phone",
                "cta_form": "contact_form",
            }
            next_state = target_map.get(pending[0], next_state)
        else:
            # All filled - go to summary
            next_state = "strategy_summary"

    # Validate target state exists
    if next_state not in FLOW:
        raise InvalidTransitionError(session.current_state, next_state)

    session.current_state = next_state
    session.touch()
    await _save_session(session)
    return _session_to_response(session)


async def go_back(session_id: str) -> SessionStateResponse:
    """Go back to the previous state."""
    session = await _load_session(session_id)
    step = _get_step(session.current_state)

    if step.prev_state is None:
        raise InvalidTransitionError(
            session.current_state,
            "none",
            "Cannot go back from this state",
        )

    session.current_state = step.prev_state
    session.touch()
    await _save_session(session)
    return _session_to_response(session)


async def goto_state(session_id: str, target_state: str) -> SessionStateResponse:
    """Navigate directly to a specific state (for edit flows)."""
    session = await _load_session(session_id)

    if target_state not in FLOW:
        raise ValidationError(
            f"Unknown target state: {target_state}",
            details={"target_state": target_state},
        )

    # Track if user is editing from summary - set return destination
    current = session.current_state
    if current == "strategy_edit":
        # User is editing from strategy summary - should return there after answer
        session.return_to_summary = "strategy_summary"
    elif current == "design_edit":
        # User is editing from design summary - should return there after answer
        session.return_to_summary = "design_summary"
    elif current == "rkn_edit":
        # User is editing from RKN summary - should return there after answer
        session.return_to_summary = "rkn_summary"
    elif target_state in ("strategy_summary", "design_summary", "rkn_summary"):
        # User navigated back to summary - clear the return flag
        session.return_to_summary = None

    # Handle contact_details redirect
    if target_state == "contact_details":
        pending = _get_pending_contact_channels(session)
        if pending:
            target_map = {
                "cta_telegram": "contact_telegram",
                "cta_whatsapp": "contact_whatsapp",
                "cta_phone": "contact_phone",
                "cta_form": "contact_form",
            }
            target_state = target_map.get(pending[0], target_state)
        else:
            # No contacts selected or all filled - go to summary
            target_state = "strategy_summary"

    session.current_state = target_state
    session.touch()
    await _save_session(session)
    return _session_to_response(session)


async def get_all_sessions_count() -> int:
    """Return the number of active sessions cached in Redis."""
    r = get_redis()
    keys = await r.keys(f"{_SESSION_PREFIX}*")
    return len(keys)


async def link_session_to_user(session_id: str, user_id: int) -> None:
    """Attach an anonymous session to an authenticated user (in Redis + PG)."""
    try:
        session = await _load_session(session_id)
    except NotFoundError:
        return
    updated = Session.from_dict({**session.to_dict(), "user_id": user_id})
    await _save_session(updated)


# ═══════════════════════════════════════
# EXPORT / WEBHOOK FORWARDING
# ═══════════════════════════════════════


async def export_session(session_id: str) -> "SessionExport":
    """Build a structured export of all collected data for a session."""
    from src.survey.schemas import (
        ContactData,
        DesignData,
        PaymentData,
        RknData,
        SessionExport,
        StrategyData,
    )

    session = await _load_session(session_id)
    step = _get_step(session.current_state)
    a = session.answers  # shorthand

    raw_export_answers: dict[str, Any] = {}
    for key, val in a.items():
        if key.startswith("_"):
            continue
        if key in _FILE_UPLOAD_KEYS:
            raw_export_answers[key] = _to_export_answer(val)
        else:
            raw_export_answers[key] = val

    strategy = StrategyData(
        brand_name=a.get("brand_name"),
        activity=a.get("activity"),
        audience=a.get("audience"),
        geo=a.get("geo"),
        positioning=a.get("positioning"),
        exclude_clients=a.get("exclude_clients"),
        competitors=a.get("competitors"),
        offer=a.get("offer"),
        usp=a.get("usp"),
        guarantees=a.get("guarantees"),
        price=a.get("price"),
        work_hours=a.get("work_hours"),
        address=a.get("address"),
        objections=a.get("objections"),
        site_goal=a.get("site_goal"),
        contacts=ContactData(
            telegram=a.get("cta_telegram"),
            telegram_link=a.get("cta_telegram_link"),
            whatsapp=a.get("cta_whatsapp"),
            whatsapp_link=a.get("cta_whatsapp_link"),
            phone=a.get("cta_phone"),
            phone_link=a.get("cta_phone_link"),
            form=a.get("cta_form"),
            form_link=a.get("cta_form_link"),
        ),
    )

    design = DesignData(
        style=a.get("style"),
        logo=raw_export_answers.get("logo"),
        materials=raw_export_answers.get("materials"),
        materials_desc=a.get("materials_desc"),
        social_proof=a.get("social_proof"),
        reviews=raw_export_answers.get("reviews"),
        reviews_desc=a.get("reviews_desc"),
        cases=raw_export_answers.get("cases"),
        cases_desc=a.get("cases_desc"),
        achievements=a.get("achievements"),
        team=a.get("team"),
        team_name=a.get("team_name"),
        team_photo=raw_export_answers.get("team_photo"),
        team_desc=a.get("team_desc"),
        certificates=raw_export_answers.get("certificates"),
        faq=a.get("faq"),
        typography=a.get("typography"),
        animations=a.get("animations"),
    )

    rkn = RknData(
        rkn_type=a.get("rkn_type"),
        name=a.get("rkn_name"),
        inn=a.get("rkn_inn"),
        ogrn=a.get("rkn_ogrn"),
        ogrnip=a.get("rkn_ogrnip"),
        kpp=a.get("rkn_kpp"),
        address=a.get("rkn_address"),
        email=a.get("rkn_email"),
        phone=a.get("rkn_phone"),
        city=a.get("rkn_city"),
    )

    payment = PaymentData(
        promo=a.get("promo"),
        amount=5000 if not a.get("promo") else 4500,
    )

    return SessionExport(
        session_id=session.session_id,
        source=session.source,
        current_state=session.current_state,
        current_stage=step.stage.value,
        progress=step.progress,
        domain=a.get("domain"),
        selected_variant=session.selected_variant,
        strategy=strategy,
        design=design,
        rkn=rkn,
        payment=payment,
        raw_answers=raw_export_answers,
        created_at=session.created_at.isoformat(),
        updated_at=session.updated_at.isoformat(),
    )


async def forward_to_webhook(session_id: str) -> dict | None:
    """Forward session export data to the configured external webhook URL.

    Returns the response JSON from the webhook, or None if disabled/failed.
    """
    import logging

    import httpx

    from src.config import settings

    logger = logging.getLogger(__name__)

    if not settings.WEBHOOK_ENABLED:
        logger.debug("Webhook disabled, skipping forward for session %s", session_id)
        return None

    export = await export_session(session_id)
    payload = export.model_dump()

    headers = {"Content-Type": "application/json"}
    if settings.WEBHOOK_SECRET:
        headers["Authorization"] = f"Bearer {settings.WEBHOOK_SECRET}"

    try:
        async with httpx.AsyncClient(timeout=settings.WEBHOOK_TIMEOUT_SECONDS) as client:
            resp = await client.post(
                settings.WEBHOOK_URL,
                json=payload,
                headers=headers,
            )
            resp.raise_for_status()
            result = resp.json()
            logger.info(
                "✅ Webhook forwarded: session=%s -> %s (status=%d)",
                session_id,
                settings.WEBHOOK_URL,
                resp.status_code,
            )
            return result
    except Exception as exc:
        logger.error(
            "❌ Webhook forward failed: session=%s, url=%s, error=%s",
            session_id,
            settings.WEBHOOK_URL,
            str(exc),
        )
        return None


# ═══════════════════════════════════════
# GENERATION
# ═══════════════════════════════════════


async def start_generation_for_session(session_id: str) -> dict:
    """
    Start site generation for the given session.

    Launches 3 parallel LangGraph runs. Stores their thread/run IDs in session answers.
    Returns immediately. Poll /generate-status to track progress.
    """
    import asyncio
    import json as _json
    from src.generator.mapper import survey_answers_to_json_data
    from src.generator.schemas import GenerateRequest
    from src.generator.service import GeneratorService

    session = await _load_session(session_id)

    brand = session.answers.get("brand_name", "site")
    _translit = {
        "а": "a", "б": "b", "в": "v", "г": "g", "д": "d",
        "е": "e", "ё": "yo", "ж": "zh", "з": "z", "и": "i",
        "й": "y", "к": "k", "л": "l", "м": "m", "н": "n",
        "о": "o", "п": "p", "р": "r", "с": "s", "т": "t",
        "у": "u", "ф": "f", "х": "kh", "ц": "ts", "ч": "ch",
        "ш": "sh", "щ": "shch", "ъ": "", "ы": "y", "ь": "",
        "э": "e", "ю": "yu", "я": "ya",
    }
    _brand_clean = "".join(_translit.get(c, c) for c in brand.lower().strip())
    repo_name = re.sub(r"[^a-z0-9-]", "-", _brand_clean).strip("-")[:20] or "site"

    json_data = survey_answers_to_json_data(dict(session.answers))

    gen_service = GeneratorService()
    single_mode = session.answers.get("_generate_count", "3") == "1"
    variant_count = 1 if single_mode else 3

    async def _start_one(variant_num: int):
        name = repo_name if single_mode else f"{repo_name}-v{variant_num + 1}"
        request = GenerateRequest(json_data=json_data, repo_name=name)
        return await gen_service.start_generation(request)

    responses = await asyncio.gather(*[_start_one(i) for i in range(variant_count)], return_exceptions=True)

    # If all failed — raise so the caller gets a proper error
    errors = [r for r in responses if isinstance(r, BaseException)]
    if len(errors) == variant_count:
        raise errors[0]

    # Replace exceptions with None so zip below can proceed; we only store successful starts
    responses = [None if isinstance(r, BaseException) else r for r in responses]

    thread_ids = [r.thread_id if r else "" for r in responses]
    run_ids = [r.run_id if r else "" for r in responses]

    updated = {**session.to_dict()}
    updated["answers"] = {
        **session.answers,
        "_variant_thread_ids": _json.dumps(thread_ids),
        "_variant_run_ids": _json.dumps(run_ids),
    }
    await _save_session(Session.from_dict(updated))

    return {"thread_ids": thread_ids, "run_ids": run_ids, "status": "pending"}


async def get_generation_status_for_session(session_id: str) -> dict:
    """
    Check generation status for all 3 variant runs.

    While any run is still running → returns {status: "running"}.
    When all done → advances session to variant_select, stores variant deploy_urls/project_paths,
    and returns {status: "all_done", variants: [{deploy_url, project_path}, ...]}.
    If all variants errored → returns {status: "error"}.
    """
    import asyncio
    import json as _json
    from src.generator.service import GeneratorService

    session = await _load_session(session_id)

    variant_thread_ids_raw = session.answers.get("_variant_thread_ids")
    variant_run_ids_raw = session.answers.get("_variant_run_ids")

    if not variant_thread_ids_raw or not variant_run_ids_raw:
        return {"status": "not_started", "current_state": session.current_state}

    # Already in variant_select or beyond — return cached state
    if session.current_state in ("variant_select", "generate_done"):
        variants_raw = session.answers.get("_variant_deploy_urls")
        if variants_raw:
            variants = _json.loads(variants_raw)
            return {
                "status": "all_done",
                "current_state": session.current_state,
                "variants": variants,
            }

    thread_ids = _json.loads(variant_thread_ids_raw)
    run_ids = _json.loads(variant_run_ids_raw)

    gen_service = GeneratorService()

    async def _check_one(thread_id: str, run_id: str):
        return await gen_service.get_generation_status(thread_id, run_id)

    statuses = await asyncio.gather(
        *[_check_one(t, r) for t, r in zip(thread_ids, run_ids) if t and r],
        return_exceptions=True,
    )

    running_indices = [
        i for i, s in enumerate(statuses)
        if not isinstance(s, BaseException) and s.status in ("running", "pending")
    ]
    if running_indices:
        current_node: str | None = None
        try:
            first_thread_id = thread_ids[running_indices[0]]
            if first_thread_id:
                current_node = await gen_service.get_current_node(first_thread_id)
        except Exception:
            pass
        return {"status": "running", "current_state": session.current_state, "current_node": current_node}

    variants = []
    for s in statuses:
        if isinstance(s, BaseException):
            variants.append({"deploy_url": "", "project_path": "", "error": str(s)})
        elif s.status == "success":
            variants.append({"deploy_url": s.deploy_url or "", "project_path": s.project_path or ""})
        else:
            variants.append({"deploy_url": "", "project_path": "", "error": s.error or "Generation failed"})

    successful = [v for v in variants if v["deploy_url"]]
    if not successful:
        return {"status": "error", "current_state": session.current_state, "error": "All variants failed"}

    single_mode = session.answers.get("_generate_count", "3") == "1"
    updated = {**session.to_dict()}

    if single_mode:
        # Skip variant_select — go straight to generate_done with the single result
        v = successful[0]
        updated["current_state"] = "generate_done"
        updated["answers"] = {
            **session.answers,
            "_variant_deploy_urls": _json.dumps(variants),
            "_deploy_url": v["deploy_url"],
            "_project_path": v.get("project_path", ""),
        }
        await _save_session(Session.from_dict(updated))
        return {
            "status": "all_done",
            "current_state": "generate_done",
            "variants": variants,
        }

    updated["current_state"] = "variant_select"
    updated["answers"] = {
        **session.answers,
        "_variant_deploy_urls": _json.dumps(variants),
    }
    await _save_session(Session.from_dict(updated))

    return {
        "status": "all_done",
        "current_state": "variant_select",
        "variants": variants,
    }


async def select_variant_for_session(session_id: str, variant_index: int) -> dict:
    """
    User selects one of the 3 generated variants.

    Copies that variant's deploy_url/project_path to _deploy_url/_project_path and
    advances session to generate_done.
    """
    import json as _json

    session = await _load_session(session_id)

    variants_raw = session.answers.get("_variant_deploy_urls")
    if not variants_raw:
        return {"status": "error", "error": "No variants available"}

    variants = _json.loads(variants_raw)
    if variant_index < 0 or variant_index >= len(variants):
        return {"status": "error", "error": f"Invalid variant index: {variant_index}"}

    chosen = variants[variant_index]
    if not chosen.get("deploy_url"):
        return {"status": "error", "error": "Selected variant has no deploy URL"}

    updated = {**session.to_dict()}
    updated["current_state"] = "generate_done"
    updated["answers"] = {
        **session.answers,
        "_deploy_url": chosen["deploy_url"],
        "_project_path": chosen["project_path"],
    }
    await _save_session(Session.from_dict(updated))

    return {
        "status": "success",
        "current_state": "generate_done",
        "deploy_url": chosen["deploy_url"],
    }


_MAX_EDITS = 20


def _derive_git_remote_url(deploy_url: str) -> str | None:
    """Derive git remote URL from deploy_url: https://automatoria.ru/{hash}/ → git@178.72.171.111:sites/{hash}.git"""
    if not deploy_url:
        return None
    page_hash = deploy_url.rstrip("/").split("/")[-1]
    if not page_hash:
        return None
    return f"git@{settings.SITES_GIT_HOST}:sites/{page_hash}.git"


async def start_edit_for_session(session_id: str) -> dict:
    """
    Start a validate_agent edit run for the session.
    Reads edit_description from session answers, derives git_remote_url from _deploy_url.
    """
    from src.generator.schemas import EditRequest
    from src.generator.service import GeneratorService

    session = await _load_session(session_id)

    edit_count = int(session.answers.get("_edit_count") or 0)
    if edit_count >= _MAX_EDITS:
        return {"status": "limit_reached", "edit_count": edit_count}

    project_path = session.answers.get("_project_path") or ""
    deploy_url = session.answers.get("_deploy_url") or ""
    edit_description = session.answers.get("edit_description") or ""
    edit_attachments_raw = session.answers.get("edit_attachments")
    edit_attachments: list[dict] | None = None
    if edit_attachments_raw:
        try:
            edit_attachments = json.loads(edit_attachments_raw)
        except Exception:
            edit_attachments = None

    if not project_path:
        return {"status": "error", "error": "project_path not found — site was not generated yet"}

    git_remote_url = _derive_git_remote_url(deploy_url)

    request = EditRequest(
        project_path=project_path,
        deploy_url=deploy_url or None,
        git_remote_url=git_remote_url,
        edit_description=edit_description or None,
        edit_attachments=edit_attachments,
    )

    existing_thread_id = session.answers.get("_edit_thread_id") or None

    gen_service = GeneratorService()
    try:
        response = await gen_service.start_edit(request, thread_id=existing_thread_id)
    except Exception:
        # Existing thread may have an active/stuck run (e.g. user cancelled client-side
        # while LangGraph was still processing). Retry with a fresh thread.
        if existing_thread_id:
            logger.warning("start_edit failed on thread %s, retrying with new thread", existing_thread_id)
            response = await gen_service.start_edit(request, thread_id=None)
        else:
            raise

    updated = {**session.to_dict()}
    updated["answers"] = {
        **session.answers,
        "_edit_thread_id": response.thread_id,
        "_edit_run_id": response.run_id,
    }
    await _save_session(Session.from_dict(updated))

    return {"thread_id": response.thread_id, "run_id": response.run_id, "status": response.status}


async def cancel_edit_for_session(session_id: str) -> dict:
    from src.generator.service import GeneratorService
    session = await _load_session(session_id)
    thread_id = session.answers.get("_edit_thread_id")
    run_id = session.answers.get("_edit_run_id")
    if not thread_id or not run_id:
        logger.info("cancel_edit: no active run in session %s", session_id)
        return {"status": "ok"}
    logger.info("cancel_edit: cancelling run %s on thread %s", run_id, thread_id)
    try:
        await GeneratorService().cancel_edit(thread_id, run_id)
        logger.info("cancel_edit: LangGraph accepted cancel for run %s", run_id)
    except Exception as exc:
        logger.warning("cancel_edit: LangGraph cancel failed for run %s: %s", run_id, exc)
    await clear_edit_thread_for_session(session_id)
    return {"status": "ok"}


async def clear_edit_thread_for_session(session_id: str) -> None:
    """Clear edit thread state so next edit starts on a fresh LangGraph thread."""
    session = await _load_session(session_id)
    updated = {**session.to_dict()}
    updated["answers"] = {
        **session.answers,
        "_edit_thread_id": None,
        "_edit_run_id": None,
    }
    await _save_session(Session.from_dict(updated))


async def get_edit_status_for_session(session_id: str) -> dict:
    """
    Poll edit run status. On success: advance to select state, increment _edit_count.
    """
    from src.generator.service import GeneratorService

    session = await _load_session(session_id)

    thread_id = session.answers.get("_edit_thread_id")
    run_id = session.answers.get("_edit_run_id")

    if not thread_id or not run_id:
        return {"status": "not_started", "current_state": session.current_state}

    gen_service = GeneratorService()

    status_resp = await gen_service.get_generation_status(thread_id, run_id)

    if status_resp.status == "success":
        # Check if edit_graph is waiting for user clarification before applying edits.
        # prepare_edit_node sets needs_user_clarification=True when the request is too vague,
        # and ends the graph — so the run succeeds but no edit was applied yet.
        values = await gen_service.get_thread_values(thread_id)
        if values.get("needs_user_clarification"):
            clarification_question = (
                values.get("clarification_question")
                or "Уточни, пожалуйста, что именно нужно изменить."
            )
            # Keep _edit_thread_id/_edit_run_id — they'll be reused when user replies
            return {
                "status": "clarification_required",
                "clarification_question": clarification_question,
                "current_state": session.current_state,
            }

        edit_count = int(session.answers.get("_edit_count") or 0) + 1
        updated = {**session.to_dict()}
        updated["current_state"] = "generate_done"
        updated["answers"] = {
            **session.answers,
            "_edit_count": str(edit_count),
            "_edit_run_id": "",
            # _edit_thread_id preserved — reused on next edit to carry edit_history
        }
        await _save_session(Session.from_dict(updated))
        return {
            "status": "success",
            "current_state": "generate_done",
            "edit_count": edit_count,
            "deploy_url": session.answers.get("_deploy_url"),
        }

    if status_resp.status == "error":
        updated = {**session.to_dict()}
        updated["current_state"] = "generate_done"
        updated["answers"] = {
            **session.answers,
            "_edit_thread_id": "",  # reset on error — state may be inconsistent
            "_edit_run_id": "",
        }
        await _save_session(Session.from_dict(updated))
        return {"status": "error", "current_state": "generate_done", "error": status_resp.error}

    if status_resp.status == "interrupted":
        return {"status": "interrupted", "current_state": session.current_state}

    current_node: str | None = None
    if status_resp.status in ("running", "pending"):
        current_node = await gen_service.get_current_node(thread_id)
    return {
        "status": status_resp.status,
        "current_state": session.current_state,
        "current_node": current_node,
    }


async def resume_edit_for_session(session_id: str) -> dict:
    """Resume an edit run paused at interrupt_before checkpoint."""
    from src.generator.service import GeneratorService

    session = await _load_session(session_id)
    thread_id = session.answers.get("_edit_thread_id")
    if not thread_id:
        return {"status": "error", "error": "no edit thread to resume"}

    gen_service = GeneratorService()
    try:
        response = await gen_service.resume_interrupted_edit(thread_id)
    except Exception as exc:
        logger.warning("resume_edit: failed for thread %s: %s", thread_id, exc)
        return {"status": "error", "error": str(exc)}

    updated = {**session.to_dict()}
    updated["answers"] = {**session.answers, "_edit_run_id": response.run_id}
    await _save_session(Session.from_dict(updated))
    return {"thread_id": thread_id, "run_id": response.run_id, "status": response.status}


async def submit_clarification_for_session(session_id: str, clarification_text: str) -> dict:
    """
    Submit user clarification for a pending edit.
    Starts a new run on the SAME LangGraph thread with the enriched description.
    Thread state (project_path, deploy_url, git_remote_url) is preserved from the first run.
    """
    from src.generator.service import GeneratorService

    session = await _load_session(session_id)

    thread_id = session.answers.get("_edit_thread_id")
    if not thread_id:
        return {"status": "error", "error": "no pending edit thread"}

    edit_description = session.answers.get("edit_description") or ""
    combined = (
        f"{edit_description}\n\nУточнение: {clarification_text}"
        if edit_description
        else clarification_text
    )

    gen_service = GeneratorService()
    response = await gen_service.resume_edit(thread_id, combined)

    # Update only run_id — thread_id stays the same
    updated = {**session.to_dict()}
    updated["answers"] = {
        **session.answers,
        "_edit_run_id": response.run_id,
    }
    await _save_session(Session.from_dict(updated))

    return {"thread_id": thread_id, "run_id": response.run_id, "status": response.status}


async def cancel_generation_for_session(session_id: str) -> dict:
    """Cancel all in-progress generation LangGraph runs; leave session state untouched.

    The caller is responsible for navigating the session back (e.g. via gotoState).
    """
    import asyncio
    import json as _json
    from src.generator.service import GeneratorService

    session = await _load_session(session_id)
    thread_ids_raw = session.answers.get("_variant_thread_ids")
    run_ids_raw = session.answers.get("_variant_run_ids")

    if thread_ids_raw and run_ids_raw:
        thread_ids = _json.loads(thread_ids_raw)
        run_ids = _json.loads(run_ids_raw)
        gen_service = GeneratorService()

        async def _cancel_one(thread_id: str, run_id: str) -> None:
            if not thread_id or not run_id:
                return
            try:
                await gen_service.cancel_edit(thread_id, run_id)
            except Exception as exc:
                logger.warning("cancel_generation: failed to cancel run %s: %s", run_id, exc)

        await asyncio.gather(*[_cancel_one(t, r) for t, r in zip(thread_ids, run_ids)])

    return {"status": "cancelled"}
