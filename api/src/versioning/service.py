"""Versioning service — proxy к deploy_api на деплой-сервере.

Извлекает slug сайта из сессии (_deploy_url) и проксирует
rollback/forward/status запросы на deploy_api (178.72.171.111:5061).
"""
import logging

import httpx

from src.config import settings
from src.shared.exceptions import NotFoundError

logger = logging.getLogger(__name__)


def _slug_from_deploy_url(deploy_url: str) -> str | None:
    """
    Извлекает slug из deploy_url.

    https://automatoria.ru/barbershop-lysinka-29a7160d/ → barbershop-lysinka-29a7160d
    """
    if not deploy_url:
        return None
    slug = deploy_url.rstrip("/").split("/")[-1]
    return slug if slug else None


def _deploy_api_headers() -> dict[str, str]:
    return {"X-API-Key": settings.DEPLOY_API_KEY, "Content-Type": "application/json"}


async def _get_slug(session_answers: dict) -> str:
    """Получает slug сайта из ответов сессии. Бросает NotFoundError если нет."""
    deploy_url = session_answers.get("_deploy_url") or ""
    slug = _slug_from_deploy_url(deploy_url)
    if not slug:
        raise NotFoundError("site", "deploy_url not found — site was not generated yet")
    return slug


async def get_version_status(session_answers: dict) -> dict:
    """Возвращает статус версионирования: can_go_back, can_go_forward, is_generation_locked."""
    slug = await _get_slug(session_answers)
    url = f"{settings.DEPLOY_API_URL}/api/deploy/status"

    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.post(url, json={"site_path": slug}, headers=_deploy_api_headers())

    if resp.status_code == 404:
        raise NotFoundError("site", slug)

    return resp.json()


async def rollback_site(session_answers: dict) -> tuple[dict, int]:
    """Откатывает сайт на один коммит назад. Возвращает (body, http_status)."""
    slug = await _get_slug(session_answers)
    url = f"{settings.DEPLOY_API_URL}/api/deploy/rollback"

    logger.info("Rolling back site: %s", slug)
    async with httpx.AsyncClient(timeout=settings.DEPLOY_ROLLBACK_TIMEOUT_SECONDS) as client:
        resp = await client.post(url, json={"site_path": slug}, headers=_deploy_api_headers())

    body = resp.json()
    if not resp.is_success and resp.status_code not in (400, 409):
        logger.error("Rollback failed for %s: %s", slug, body)

    return body, resp.status_code


async def forward_site(session_answers: dict) -> tuple[dict, int]:
    """Движение вперёд по истории версий. Возвращает (body, http_status)."""
    slug = await _get_slug(session_answers)
    url = f"{settings.DEPLOY_API_URL}/api/deploy/forward"

    logger.info("Moving forward site: %s", slug)
    async with httpx.AsyncClient(timeout=settings.DEPLOY_ROLLBACK_TIMEOUT_SECONDS) as client:
        resp = await client.post(url, json={"site_path": slug}, headers=_deploy_api_headers())

    body = resp.json()
    if not resp.is_success and resp.status_code not in (400, 409):
        logger.error("Forward failed for %s: %s", slug, body)

    return body, resp.status_code
