"""Periodic flush: Redis → PostgreSQL (normalized tables).

Every FLUSH_INTERVAL_SECONDS (default 15 min), dirty sessions are
written to PostgreSQL as survey_sessions + individual answer rows.
Redis is the cache; PG is the source of truth.
"""

import asyncio
import json
import logging
from datetime import datetime, timezone

from sqlalchemy import delete, select

from src.config import settings
from src.database import async_session_factory, get_redis
from src.survey.models import AnswerRecord, SurveySessionRecord, UserRecord

logger = logging.getLogger(__name__)

_DIRTY_SET = "dirty_sessions"
_SESSION_PREFIX = "session:"

# ─── Stage mapping for analytics ───

_STRATEGY_KEYS = frozenset({
    "brand_name", "activity", "audience", "geo", "positioning",
    "exclude_clients", "competitors", "offer", "usp", "guarantees",
    "price", "work_hours", "address", "objections", "site_goal",
    "cta_telegram", "cta_whatsapp", "cta_phone", "cta_form",
    "cta_telegram_link", "cta_whatsapp_link", "cta_phone_link", "cta_form_link",
})

_DESIGN_KEYS = frozenset({
    "style", "logo", "materials", "materials_desc", "social_proof",
    "reviews", "reviews_desc", "cases", "cases_desc", "achievements",
    "team", "team_name", "team_photo", "team_desc", "certificates",
    "faq", "typography", "animations",
})

_RKN_KEYS = frozenset({
    "rkn_type", "rkn_name", "rkn_inn", "rkn_ogrn", "rkn_ogrnip",
    "rkn_kpp", "rkn_address", "rkn_email", "rkn_phone", "rkn_city",
})

_DOMAIN_KEYS = frozenset({"domain", "_domains"})

_PAYMENT_KEYS = frozenset({"promo"})


def _get_stage(key: str) -> str:
    """Determine survey stage for a given answer key."""
    if key in _STRATEGY_KEYS:
        return "strategy"
    if key in _DESIGN_KEYS:
        return "design"
    if key in _RKN_KEYS:
        return "rkn"
    if key in _DOMAIN_KEYS:
        return "domain"
    if key in _PAYMENT_KEYS:
        return "payment"
    if key.startswith("clarification_"):
        return "strategy"
    return "other"


async def _get_or_create_user(
    db, telegram_id: int, source: str = "telegram"
) -> UserRecord:
    """Find existing user by telegram_id or create a new one."""
    result = await db.execute(
        select(UserRecord).where(UserRecord.telegram_id == telegram_id)
    )
    user = result.scalar_one_or_none()
    if user is None:
        now = datetime.now(timezone.utc)
        user = UserRecord(
            telegram_id=telegram_id,
            source=source,
            created_at=now,
            updated_at=now,
        )
        db.add(user)
        await db.flush()
    return user


async def flush_dirty_sessions() -> int:
    """Flush all dirty sessions from Redis to PostgreSQL.

    For each session:
    - Upsert survey_sessions row
    - Replace all answer rows (delete + bulk insert)
    - Link to user if telegram_id is present

    Returns the number of sessions flushed.
    """
    r = get_redis()
    dirty_ids: set[str] = await r.smembers(_DIRTY_SET)
    if not dirty_ids:
        return 0

    flushed = 0
    now = datetime.now(timezone.utc)

    async with async_session_factory() as db:
        for sid in dirty_ids:
            raw = await r.get(f"{_SESSION_PREFIX}{sid}")
            if raw is None:
                await r.srem(_DIRTY_SET, sid)
                continue

            try:
                data = json.loads(raw)
            except json.JSONDecodeError:
                logger.warning("Invalid JSON for session %s, skipping", sid)
                await r.srem(_DIRTY_SET, sid)
                continue

            created_at = (
                datetime.fromisoformat(data["created_at"])
                if isinstance(data.get("created_at"), str)
                else now
            )
            updated_at = (
                datetime.fromisoformat(data["updated_at"])
                if isinstance(data.get("updated_at"), str)
                else now
            )

            source = data.get("source", "web")
            telegram_id = data.get("telegram_id")

            # Prefer user_id from session data (web auth); fallback to telegram lookup
            user_id: int | None = data.get("user_id")
            if user_id is None and telegram_id is not None:
                user = await _get_or_create_user(db, telegram_id, source)
                user_id = user.id

            # Determine current stage from flow (best-effort)
            current_state = data.get("current_state", "welcome")
            current_stage = "strategy"
            try:
                from src.survey.flow import FLOW
                step = FLOW.get(current_state)
                if step:
                    current_stage = step.stage.value
            except Exception:
                pass

            # ── Upsert session ──
            result = await db.execute(
                select(SurveySessionRecord).where(
                    SurveySessionRecord.id == sid
                )
            )
            record = result.scalar_one_or_none()

            if record:
                # Only update user_id if we have a new value; don't clear existing
                if user_id is not None:
                    record.user_id = user_id
                record.source = source
                record.telegram_id = telegram_id
                record.status = "in_progress"
                record.current_stage = current_stage
                record.current_state = current_state
                record.selected_variant = data.get("selected_variant")
                record.return_to_summary = data.get("return_to_summary")
                record.updated_at = updated_at
                record.flushed_at = now
            else:
                record = SurveySessionRecord(
                    id=sid,
                    user_id=user_id,
                    source=source,
                    telegram_id=telegram_id,
                    status="in_progress",
                    current_stage=current_stage,
                    current_state=current_state,
                    selected_variant=data.get("selected_variant"),
                    return_to_summary=data.get("return_to_summary"),
                    created_at=created_at,
                    updated_at=updated_at,
                    flushed_at=now,
                )
                db.add(record)

            # ── Replace answers (delete old + insert new) ──
            await db.execute(
                delete(AnswerRecord).where(AnswerRecord.session_id == sid)
            )

            answers: dict = data.get("answers", {})
            for key, value in answers.items():
                value_str = value if isinstance(value, str) else json.dumps(
                    value, ensure_ascii=False
                )
                is_skipped = value_str in ("Пропустить", "")
                db.add(AnswerRecord(
                    session_id=sid,
                    stage=_get_stage(key),
                    question_key=key,
                    answer_value=value_str,
                    answer_type="text",
                    is_skipped=is_skipped,
                    answered_at=updated_at,
                    updated_at=updated_at,
                ))

            await r.srem(_DIRTY_SET, sid)
            flushed += 1

        await db.commit()

    if flushed:
        logger.info("Flushed %d dirty sessions to PostgreSQL", flushed)
    return flushed


async def periodic_flush_loop(
    interval: int = settings.FLUSH_INTERVAL_SECONDS,
) -> None:
    """Background loop: flush dirty sessions every `interval` seconds."""
    logger.info("Flush loop started (interval=%ds)", interval)
    while True:
        await asyncio.sleep(interval)
        try:
            await flush_dirty_sessions()
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Flush loop iteration failed")
