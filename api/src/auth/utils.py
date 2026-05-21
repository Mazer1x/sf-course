"""Auth utilities: password hashing, JWT, email sending."""
from __future__ import annotations

import hashlib
import logging
import secrets
from datetime import datetime, timedelta, timezone

import bcrypt
from jose import JWTError, jwt

from src.config import settings

logger = logging.getLogger(__name__)


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(plain: str, hashed: str) -> bool:
    return bcrypt.checkpw(plain.encode(), hashed.encode())


def create_access_token(user_id: int) -> str:
    expire = datetime.now(timezone.utc) + timedelta(minutes=settings.ACCESS_TOKEN_TTL_MINUTES)
    return jwt.encode(
        {"sub": str(user_id), "exp": expire, "type": "access"},
        settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )


def create_refresh_token(user_id: int) -> str:
    expire = datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_TTL_DAYS)
    return jwt.encode(
        {"sub": str(user_id), "exp": expire, "type": "refresh"},
        settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )


def decode_token(token: str, expected_type: str = "access") -> dict:
    """Decode and validate JWT. Raises JWTError on failure."""
    payload = jwt.decode(token, settings.JWT_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
    if payload.get("type") != expected_type:
        raise JWTError("Invalid token type")
    return payload


def generate_reset_token() -> tuple[str, str]:
    """Returns (raw_token, hashed_token). Store hash in DB, send raw to user."""
    raw = secrets.token_urlsafe(32)
    hashed = hashlib.sha256(raw.encode()).hexdigest()
    return raw, hashed


def hash_reset_token(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


async def send_reset_email(email: str, token: str) -> None:
    """Send password reset email via Resend."""
    if not settings.RESEND_API_KEY:
        logger.warning("RESEND_API_KEY not configured, skipping reset email to %s", email)
        return

    try:
        import resend

        resend.api_key = settings.RESEND_API_KEY
        reset_url = f"{settings.CHAT_BASE_URL}/reset-password?token={token}"
        resend.Emails.send({
            "from": settings.EMAIL_FROM,
            "to": [email],
            "subject": "Сброс пароля Automatoria",
            "html": f"""
<div style="font-family:sans-serif;max-width:480px;margin:0 auto;padding:32px 24px">
  <h2 style="margin:0 0 8px;font-size:22px;color:#1a1a2e">Сброс пароля</h2>
  <p style="margin:0 0 24px;color:#555;font-size:15px">
    Нажмите кнопку ниже, чтобы задать новый пароль. Ссылка действительна 1 час.
  </p>
  <a href="{reset_url}"
     style="display:inline-block;padding:14px 28px;background:#7c5cbf;color:#fff;
            text-decoration:none;border-radius:8px;font-size:15px;font-weight:600">
    Сбросить пароль
  </a>
  <p style="margin:24px 0 0;color:#999;font-size:13px">
    Если вы не запрашивали сброс — просто проигнорируйте это письмо.
  </p>
</div>
""",
        })
        logger.info("Reset email sent to %s via Resend", email)
    except Exception:
        logger.exception("Failed to send reset email to %s", email)
        raise
