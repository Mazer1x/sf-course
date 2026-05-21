"""Versioning router — proxy-эндпоинты для rollback/forward сайтов.

Все эндпоинты требуют валидной сессии с задеплоенным сайтом (_deploy_url).
"""
import logging

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from src.shared.exceptions import NotFoundError
from src.survey import service as survey_service
from src.versioning import service as versioning_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/versioning", tags=["versioning"])


async def _load_answers(session_id: str) -> dict:
    """Загружает ответы сессии. Пробрасывает NotFoundError из get_session если сессия не найдена."""
    session = await survey_service.get_session(session_id)
    return session.answers or {}


@router.post(
    "/sessions/{session_id}/status",
    summary="Получить статус версионирования сайта",
)
async def get_version_status(session_id: str) -> JSONResponse:
    """
    Возвращает текущее состояние:
    - can_go_back: можно ли откатиться
    - can_go_forward: есть ли отменённые откаты
    - is_generation_locked: идёт ли сейчас генерация
    - pointer: текущий SHA
    - stack_size: глубина стека вперёд
    """
    answers = await _load_answers(session_id)
    result = await versioning_service.get_version_status(answers)
    return JSONResponse(content=result)


@router.post(
    "/sessions/{session_id}/rollback",
    summary="Откатить сайт на предыдущую версию",
)
async def rollback(session_id: str) -> JSONResponse:
    """
    Откатывает сайт на один коммит назад.
    Если образ Docker для целевого коммита закеширован — мгновенно.

    Возможные ошибки:
    - 400 FIRST_COMMIT — уже на самой первой версии
    - 409 LOCKED — идёт генерация или другой rollback
    - 404 NOT_FOUND — сайт не найден
    """
    answers = await _load_answers(session_id)
    body, status_code = await versioning_service.rollback_site(answers)
    if status_code < 300:
        try:
            await survey_service.clear_edit_thread_for_session(session_id)
        except Exception:
            pass
    return JSONResponse(content=body, status_code=status_code)


@router.post(
    "/sessions/{session_id}/forward",
    summary="Вернуться к следующей версии (отмена rollback)",
)
async def forward(session_id: str) -> JSONResponse:
    """
    Движение вперёд по истории (отменяет последний rollback).

    Возможные ошибки:
    - 400 STACK_EMPTY — нет версий вперёд
    - 409 LOCKED — идёт генерация или другой rollback
    - 404 NOT_FOUND — сайт не найден
    """
    answers = await _load_answers(session_id)
    body, status_code = await versioning_service.forward_site(answers)
    if status_code < 300:
        try:
            await survey_service.clear_edit_thread_for_session(session_id)
        except Exception:
            pass
    return JSONResponse(content=body, status_code=status_code)
