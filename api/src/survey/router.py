"""Survey API router.

Provides REST endpoints for both Telegram bot and web client
to interact with the survey flow.
"""

from fastapi import APIRouter, Depends, Request, status
from pydantic import BaseModel
from fastapi.responses import JSONResponse

from src.auth.dependencies import get_current_user_optional
from src.config import settings
from src.shared.exceptions import NotFoundError
from src.survey import schemas, service
from src.survey.models import UserRecord

router = APIRouter(prefix="/survey", tags=["survey"])


@router.post(
    "/sessions",
    response_model=schemas.SessionStateResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new survey session",
)
async def create_session(
    body: schemas.SessionCreate,
    user: UserRecord | None = Depends(get_current_user_optional),
) -> JSONResponse:
    """Start a new survey session. Returns the welcome state.

    Sets an `automatoria_sid` cookie for web client session resumption.
    If the user is authenticated, the session is linked to their account.
    """
    result = await service.create_session(
        source=body.source,
        telegram_id=body.telegram_id,
        user_id=user.id if user else None,
    )
    response = JSONResponse(
        content=result.model_dump(),
        status_code=status.HTTP_201_CREATED,
    )
    response.set_cookie(
        key="automatoria_sid",
        value=result.session_id,
        max_age=settings.COOKIE_MAX_AGE,
        samesite="lax",
        path="/",
        httponly=False,  # JS needs to read it for display purposes
    )
    return response


@router.get(
    "/sessions/active",
    response_model=schemas.SessionStateResponse,
    summary="Find active session for returning user",
)
async def get_active_session(
    request: Request,
    telegram_id: int | None = None,
) -> schemas.SessionStateResponse:
    """Look up an active session for session resumption.

    - Telegram bot: pass `?telegram_id=123`
    - Web client: `automatoria_sid` cookie is sent automatically
    """
    if telegram_id is not None:
        return await service.get_active_by_telegram_id(telegram_id)

    # Web client: read session_id from cookie
    sid = request.cookies.get("automatoria_sid")
    if not sid:
        raise NotFoundError("Session", "no cookie")
    return await service.get_session(sid)


@router.get(
    "/sessions/{session_id}",
    response_model=schemas.SessionStateResponse,
    summary="Get current session state",
)
async def get_session(session_id: str) -> schemas.SessionStateResponse:
    """Get the current state and question for a session."""
    return await service.get_session(session_id)


@router.post(
    "/sessions/{session_id}/switch",
    response_model=schemas.SessionStateResponse,
    summary="Switch active session cookie",
)
async def switch_session(session_id: str) -> JSONResponse:
    """Set automatoria_sid cookie to the given session so page refresh keeps it."""
    result = await service.get_session(session_id)
    response = JSONResponse(content=result.model_dump())
    response.set_cookie(
        key="automatoria_sid",
        value=session_id,
        max_age=settings.COOKIE_MAX_AGE,
        samesite="lax",
        path="/",
        httponly=False,
    )
    return response


@router.post(
    "/sessions/{session_id}/answer",
    response_model=schemas.SessionStateResponse,
    summary="Submit an answer",
)
async def submit_answer(
    session_id: str,
    body: schemas.AnswerSubmit,
) -> schemas.SessionStateResponse:
    """Submit a text answer or button click. Returns the next state."""
    return await service.submit_answer(session_id, body)


@router.post(
    "/sessions/{session_id}/back",
    response_model=schemas.SessionStateResponse,
    summary="Go to previous step",
)
async def go_back(session_id: str) -> schemas.SessionStateResponse:
    """Navigate back to the previous step."""
    return await service.go_back(session_id)


@router.post(
    "/sessions/{session_id}/goto",
    response_model=schemas.SessionStateResponse,
    summary="Navigate to a specific state",
)
async def goto_state(
    session_id: str,
    body: schemas.GotoRequest,
) -> schemas.SessionStateResponse:
    """Navigate directly to a specific state (for editing flows)."""
    return await service.goto_state(session_id, body.target_state)


@router.get(
    "/sessions/{session_id}/export",
    response_model=schemas.SessionExport,
    summary="Export session data as structured JSON",
)
async def export_session(session_id: str) -> schemas.SessionExport:
    """Export all collected data for a session as structured JSON."""
    return await service.export_session(session_id)


@router.post(
    "/sessions/{session_id}/forward",
    summary="Forward session data to external webhook",
)
async def forward_session(session_id: str) -> dict:
    """Export session data and forward it to the configured webhook URL."""
    result = await service.forward_to_webhook(session_id)
    if result is None:
        return {"status": "skipped", "message": "Webhook disabled or unreachable"}
    return result


@router.post(
    "/sessions/{session_id}/generate",
    summary="Start site generation for this session",
)
async def start_generation(session_id: str) -> dict:
    """
    Trigger AutoAi site generation using this session's answers.
    Returns thread_id + run_id immediately. Poll /generate-status to track progress.
    """
    return await service.start_generation_for_session(session_id)


@router.get(
    "/sessions/{session_id}/generate-status",
    summary="Check generation status for this session",
)
async def get_generation_status(session_id: str) -> dict:
    """
    Check if generation is done. When status=success, session advances to generate_done
    and deploy_url is available. Poll until status != running/pending.
    """
    return await service.get_generation_status_for_session(session_id)


@router.post(
    "/sessions/{session_id}/cancel-generation",
    summary="Cancel all in-progress generation runs",
)
async def cancel_generation(session_id: str) -> dict:
    """Cancel all LangGraph generation runs for this session."""
    return await service.cancel_generation_for_session(session_id)


class SelectVariantBody(BaseModel):
    variant_index: int


@router.post(
    "/sessions/{session_id}/select-variant",
    summary="Select one of the generated site variants",
)
async def select_variant(session_id: str, body: SelectVariantBody) -> dict:
    """
    User picks one of the 3 generated variants.
    Copies that variant's deploy_url/project_path to the session and advances to generate_done.
    """
    return await service.select_variant_for_session(session_id, body.variant_index)



@router.post(
    "/sessions/{session_id}/start-edit",
    summary="Start applying user edits to the generated site",
)
async def start_edit(session_id: str) -> dict:
    """
    Trigger validate_agent edit run using edit_type/edit_description from session answers.
    Returns thread_id + run_id. Poll /edit-status to track progress.
    If the edit request is ambiguous, edit_graph will ask for clarification:
    poll /edit-status until status=clarification_required, then POST /submit-edit-clarification.
    """
    return await service.start_edit_for_session(session_id)


@router.get(
    "/sessions/{session_id}/edit-status",
    summary="Check edit run status for this session",
)
async def get_edit_status(session_id: str) -> dict:
    """
    Poll edit run status.
    - status=running/pending: still in progress
    - status=clarification_required: edit_graph needs more detail; show clarification_question to user
    - status=success: edits applied, deploy_url updated
    - status=error: something went wrong
    """
    return await service.get_edit_status_for_session(session_id)


class SubmitClarificationBody(BaseModel):
    clarification_text: str


@router.post(
    "/sessions/{session_id}/submit-edit-clarification",
    summary="Submit user clarification for a pending edit",
)
async def submit_edit_clarification(session_id: str, body: SubmitClarificationBody) -> dict:
    """
    After receiving status=clarification_required from /edit-status,
    submit the user's clarification. Resumes the edit on the same LangGraph thread.
    Returns thread_id + run_id. Continue polling /edit-status.
    """
    return await service.submit_clarification_for_session(session_id, body.clarification_text)


@router.post(
    "/sessions/{session_id}/cancel-edit",
    summary="Cancel an in-progress edit run",
)
async def cancel_edit(session_id: str) -> dict:
    return await service.cancel_edit_for_session(session_id)


@router.post(
    "/sessions/{session_id}/resume-edit",
    summary="Resume edit from interrupt_before checkpoint",
)
async def resume_edit(session_id: str) -> dict:
    return await service.resume_edit_for_session(session_id)


@router.get(
    "/health",
    summary="Health check",
)
async def health_check() -> dict:
    """Health check with active sessions count."""
    return {
        "status": "ok",
        "active_sessions": await service.get_all_sessions_count(),
    }
