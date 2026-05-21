"""Webhook stub — mock external API that receives completed survey data.

This simulates a real external service (e.g. site generator, CRM, etc.).
In production, replace WEBHOOK_URL in config with the real endpoint.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Header
from fastapi.responses import JSONResponse

from src.config import settings
from src.survey.schemas import SessionExport, WebhookResponse

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/webhook", tags=["webhook"])

# ─── In-memory log of received payloads (dev/debug only) ───
_received_payloads: list[dict] = []


@router.post(
    "/receive",
    response_model=WebhookResponse,
    summary="Stub: receive survey export data",
)
async def receive_export(
    payload: SessionExport,
    authorization: str | None = Header(default=None),
) -> WebhookResponse:
    """
    Stub endpoint that simulates an external API receiver.

    Accepts the full structured survey data, logs it, and returns success.
    In production this would be an external microservice.
    """
    # Optional auth check
    if settings.WEBHOOK_SECRET:
        expected = f"Bearer {settings.WEBHOOK_SECRET}"
        if authorization != expected:
            return JSONResponse(
                status_code=403,
                content={"status": "error", "message": "Invalid authorization token"},
            )

    # Log the received data
    entry = {
        "received_at": datetime.now(timezone.utc).isoformat(),
        "session_id": payload.session_id,
        "source": payload.source,
        "state": payload.current_state,
        "stage": payload.current_stage,
        "progress": payload.progress,
        "domain": payload.domain,
        "brand_name": payload.strategy.brand_name,
        "answers_count": len(payload.raw_answers),
    }
    _received_payloads.append(entry)

    logger.info(
        "📨 Webhook stub received export: session=%s, brand=%s, state=%s, answers=%d",
        payload.session_id,
        payload.strategy.brand_name,
        payload.current_state,
        len(payload.raw_answers),
    )

    # Pretty-print to console in debug mode
    if settings.DEBUG:
        import json
        logger.info(
            "📋 Full payload:\n%s",
            json.dumps(payload.model_dump(), indent=2, ensure_ascii=False),
        )

    return WebhookResponse(
        status="received",
        session_id=payload.session_id,
        message=f"Data received: {len(payload.raw_answers)} answers collected",
    )


@router.get(
    "/received",
    summary="Dev: list received webhook payloads",
)
async def list_received() -> list[dict]:
    """Dev endpoint: view all payloads received by the stub."""
    return _received_payloads


@router.delete(
    "/received",
    summary="Dev: clear received webhook payloads",
)
async def clear_received() -> dict:
    """Dev endpoint: clear the in-memory payload log."""
    count = len(_received_payloads)
    _received_payloads.clear()
    return {"cleared": count}
