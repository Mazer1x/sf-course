"""Automatoria API — shared backend for Telegram bot and web client.

Serves:
- REST API at /api/v1/survey/*
- Static chat-ui files at /
"""

import asyncio
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from src.config import settings
from src.database import close_db, close_redis, init_db, init_redis
from src.auth.router import router as auth_router
from src.cabinet.router import router as cabinet_router
from src.files.router import router as files_router
from src.shared.exceptions import ApplicationError
from src.survey.flush import flush_dirty_sessions, periodic_flush_loop
from src.speech.router import router as speech_router
from src.survey.router import router as survey_router
from src.webhook.stub import router as webhook_router
from src.generator.router import router as generator_router
from src.versioning.router import router as versioning_router
from src.media.router import router as media_router

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup and shutdown."""
    # Startup
    await init_redis()
    await init_db()
    flush_task = asyncio.create_task(
        periodic_flush_loop(settings.FLUSH_INTERVAL_SECONDS)
    )
    logger.info("Automatoria API started")
    yield
    # Shutdown — final flush + cleanup
    flush_task.cancel()
    try:
        await flush_task
    except asyncio.CancelledError:
        pass
    # Final flush to ensure no data loss
    try:
        count = await flush_dirty_sessions()
        if count:
            logger.info("Final flush: %d sessions saved to PG", count)
    except Exception:
        logger.exception("Final flush failed")
    await close_redis()
    await close_db()
    logger.info("Automatoria API stopped")


app = FastAPI(
    title=settings.APP_NAME,
    version="0.2.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# ─── CORS ───
# Credentials=True required for cookies; explicit origins required (not "*")
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ─── Exception handlers ───


@app.exception_handler(ApplicationError)
async def application_error_handler(
    request: Request, exc: ApplicationError
) -> JSONResponse:
    """Handle all custom application errors with proper status codes."""
    logger.warning(
        "ApplicationError %s %s -> %s [%s]: %s | details=%s",
        request.method,
        request.url.path,
        exc.status_code,
        exc.code,
        str(exc),
        exc.details,
    )
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "code": exc.code,
            "message": str(exc),
            "details": exc.details,
        },
    )


# ─── API routes ───

app.include_router(survey_router, prefix=settings.API_V1_PREFIX)
app.include_router(generator_router, prefix=settings.API_V1_PREFIX)
app.include_router(speech_router, prefix=settings.API_V1_PREFIX)
app.include_router(webhook_router, prefix=settings.API_V1_PREFIX)
app.include_router(files_router, prefix=settings.API_V1_PREFIX)
app.include_router(auth_router, prefix=settings.API_V1_PREFIX)
app.include_router(cabinet_router, prefix=settings.API_V1_PREFIX)
app.include_router(versioning_router, prefix=settings.API_V1_PREFIX)
app.include_router(media_router, prefix=settings.API_V1_PREFIX)


# ─── Static files (chat-ui) ───

chat_ui_dist = Path(__file__).resolve().parent.parent.parent / "chat-ui" / "dist"
chat_ui_root = Path(__file__).resolve().parent.parent.parent / "chat-ui"
_chat_ui_dir = chat_ui_dist if chat_ui_dist.exists() else chat_ui_root
if _chat_ui_dir.exists():
    app.mount(
        "/chat-ui",
        StaticFiles(directory=str(_chat_ui_dir), html=True),
        name="chat-ui",
    )
