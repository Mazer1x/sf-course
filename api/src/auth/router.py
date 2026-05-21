"""Auth endpoints: register, login, logout, me, forgot/reset password, refresh."""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse
from jose import JWTError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.auth.dependencies import get_current_user
from src.auth.schemas import (
    ForgotPasswordRequest,
    LoginRequest,
    RegisterRequest,
    ResetPasswordRequest,
    UserResponse,
)
from src.auth.utils import (
    create_access_token,
    create_refresh_token,
    decode_token,
    generate_reset_token,
    hash_password,
    hash_reset_token,
    send_reset_email,
    verify_password,
)
from src.config import settings
from src.database import get_db
from src.survey import service as survey_service
from src.survey.models import SurveySessionRecord, UserRecord

router = APIRouter(prefix="/auth", tags=["auth"])

_ACCESS_COOKIE = "access_token"
_REFRESH_COOKIE = "refresh_token"


def _set_auth_cookies(response: JSONResponse, user_id: int) -> None:
    access = create_access_token(user_id)
    refresh = create_refresh_token(user_id)
    response.set_cookie(
        _ACCESS_COOKIE,
        access,
        httponly=True,
        secure=True,
        samesite="lax",
        max_age=settings.ACCESS_TOKEN_TTL_MINUTES * 60,
    )
    response.set_cookie(
        _REFRESH_COOKIE,
        refresh,
        httponly=True,
        secure=True,
        samesite="lax",
        max_age=settings.REFRESH_TOKEN_TTL_DAYS * 86400,
    )


async def _link_anon_session(
    request: Request, user_id: int, db: AsyncSession
) -> None:
    """If an anonymous session cookie exists, link it to the user (PG + Redis)."""
    sid = request.cookies.get("automatoria_sid")
    if not sid:
        return
    result = await db.execute(
        select(SurveySessionRecord).where(
            SurveySessionRecord.id == sid,
            SurveySessionRecord.user_id.is_(None),
        )
    )
    record = result.scalar_one_or_none()
    if record:
        record.user_id = user_id
        await db.flush()
    # Update Redis cache regardless of PG status
    await survey_service.link_session_to_user(sid, user_id)


@router.post("/register", response_model=UserResponse, status_code=201)
async def register(
    body: RegisterRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> JSONResponse:
    existing = await db.execute(
        select(UserRecord).where(UserRecord.email == body.email)
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Email уже зарегистрирован")

    now = datetime.now(timezone.utc)
    user = UserRecord(
        email=body.email,
        password_hash=hash_password(body.password),
        source="web",
        created_at=now,
        updated_at=now,
    )
    db.add(user)
    await db.flush()  # get user.id
    await _link_anon_session(request, user.id, db)
    await db.commit()
    await db.refresh(user)

    resp = JSONResponse(
        content=UserResponse(id=user.id, email=user.email).model_dump(),
        status_code=201,
    )
    _set_auth_cookies(resp, user.id)
    return resp


@router.post("/login", response_model=UserResponse)
async def login(
    body: LoginRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> JSONResponse:
    result = await db.execute(
        select(UserRecord).where(UserRecord.email == body.email)
    )
    user = result.scalar_one_or_none()
    if not user or not user.password_hash or not verify_password(body.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Неверный email или пароль")

    await _link_anon_session(request, user.id, db)
    await db.commit()

    resp = JSONResponse(
        content=UserResponse(id=user.id, email=user.email).model_dump()
    )
    _set_auth_cookies(resp, user.id)
    return resp


@router.post("/logout")
async def logout() -> JSONResponse:
    resp = JSONResponse(content={"status": "ok"})
    resp.delete_cookie(_ACCESS_COOKIE)
    resp.delete_cookie(_REFRESH_COOKIE)
    return resp


@router.get("/me", response_model=UserResponse)
async def me(user: UserRecord = Depends(get_current_user)) -> UserResponse:
    return UserResponse(id=user.id, email=user.email)


@router.post("/refresh", response_model=UserResponse)
async def refresh_tokens(
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> JSONResponse:
    token = request.cookies.get(_REFRESH_COOKIE)
    if not token:
        raise HTTPException(status_code=401, detail="Не авторизован")
    try:
        payload = decode_token(token, expected_type="refresh")
        user_id = int(payload["sub"])
    except (JWTError, KeyError, ValueError):
        raise HTTPException(status_code=401, detail="Недействительный токен")

    result = await db.execute(select(UserRecord).where(UserRecord.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=401, detail="Пользователь не найден")

    resp = JSONResponse(
        content=UserResponse(id=user.id, email=user.email).model_dump()
    )
    _set_auth_cookies(resp, user.id)
    return resp


@router.post("/forgot-password")
async def forgot_password(
    body: ForgotPasswordRequest,
    db: AsyncSession = Depends(get_db),
) -> dict:
    result = await db.execute(
        select(UserRecord).where(UserRecord.email == body.email)
    )
    user = result.scalar_one_or_none()
    # Always return 200 to prevent email enumeration
    if not user:
        return {"status": "ok"}

    from datetime import timedelta
    raw_token, hashed = generate_reset_token()
    user.reset_token_hash = hashed
    user.reset_token_expires = datetime.now(timezone.utc) + timedelta(hours=1)
    await db.commit()

    try:
        await send_reset_email(body.email, raw_token)
    except Exception:
        pass  # logged inside send_reset_email

    return {"status": "ok"}


@router.post("/reset-password")
async def reset_password(
    body: ResetPasswordRequest,
    db: AsyncSession = Depends(get_db),
) -> dict:
    token_hash = hash_reset_token(body.token)
    now = datetime.now(timezone.utc)

    result = await db.execute(
        select(UserRecord).where(
            UserRecord.reset_token_hash == token_hash,
            UserRecord.reset_token_expires > now,
        )
    )
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=400, detail="Токен недействителен или истёк")

    user.password_hash = hash_password(body.new_password)
    user.reset_token_hash = None
    user.reset_token_expires = None
    await db.commit()

    return {"status": "ok"}
