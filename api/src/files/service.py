"""File upload service: media API proxy + optional image captioning."""

from __future__ import annotations

import logging
import mimetypes
from pathlib import Path

import httpx

from src.config import settings
from src.files.schemas import ImgPayload, UploadFileResponse
from src.shared.exceptions import ApplicationError

logger = logging.getLogger(__name__)


class MediaApiError(ApplicationError):
    def __init__(self, message: str, details: dict | None = None):
        super().__init__(message, code="MEDIA_API_ERROR", status_code=502, details=details)


class OpenRouterError(ApplicationError):
    def __init__(self, message: str, details: dict | None = None):
        super().__init__(message, code="OPENROUTER_ERROR", status_code=502, details=details)


def _extract_file_url(media_payload: dict) -> str:
    data = media_payload.get("data")
    if not isinstance(data, dict):
        raise MediaApiError("Некорректный ответ media API: отсутствует data")

    media_type = data.get("type")
    if media_type == "image":
        url = data.get("url")
        if isinstance(url, str) and url:
            return url
        raise MediaApiError("Media API не вернул URL изображения")

    if media_type == "document":
        url = data.get("url")
        if isinstance(url, str) and url:
            return url
        raise MediaApiError("Media API не вернул URL документа")

    if media_type == "pdf_pages":
        pages = data.get("pages")
        if isinstance(pages, list) and pages:
            first = pages[0]
            if isinstance(first, dict) and isinstance(first.get("url"), str):
                return first["url"]
        raise MediaApiError("Media API не вернул страницы PDF")

    if media_type == "video":
        url = data.get("url")
        if isinstance(url, str) and url:
            return url
        raise MediaApiError("Media API не вернул URL видео")

    raise MediaApiError(f"Неподдерживаемый media type: {media_type}")


def _is_image_url(url: str) -> bool:
    lowered = url.lower()
    return lowered.endswith((".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".svg"))


async def _describe_image_with_openrouter(image_url: str) -> str | None:
    if not settings.OPENROUTER_API_KEY:
        logger.warning("OPENROUTER_API_KEY is empty; skipping image description")
        return None

    payload = {
        "model": settings.OPENROUTER_GEMINI_IMAGE_MODEL,
        "messages": [
            {
                "role": "user",
                "content": [
                    {
                        "type": "text",
                        "text": (
                            "Опиши изображение для брифа сайта на русском языке. "
                            "Коротко и по делу: 1-2 предложения, без вводных фраз."
                        ),
                    },
                    {
                        "type": "image_url",
                        "image_url": {"url": image_url},
                    },
                ],
            }
        ],
        "temperature": 0.2,
    }

    headers = {
        "Authorization": f"Bearer {settings.OPENROUTER_API_KEY}",
        "Content-Type": "application/json",
    }
    if settings.OPENROUTER_SITE_URL:
        headers["HTTP-Referer"] = settings.OPENROUTER_SITE_URL
    if settings.OPENROUTER_SITE_NAME:
        headers["X-Title"] = settings.OPENROUTER_SITE_NAME

    try:
        async with httpx.AsyncClient(timeout=settings.OPENROUTER_TIMEOUT_SECONDS) as client:
            resp = await client.post(
                f"{settings.OPENROUTER_BASE_URL.rstrip('/')}/chat/completions",
                json=payload,
                headers=headers,
            )
            resp.raise_for_status()
            body = resp.json()
    except Exception as exc:  # pragma: no cover - network branch
        raise OpenRouterError("Не удалось получить описание изображения", details={"error": str(exc)}) from exc

    choices = body.get("choices")
    if not isinstance(choices, list) or not choices:
        raise OpenRouterError("OpenRouter вернул пустой ответ")

    message = choices[0].get("message") if isinstance(choices[0], dict) else None
    if not isinstance(message, dict):
        raise OpenRouterError("OpenRouter вернул некорректный формат ответа")

    content = message.get("content")
    if isinstance(content, str):
        text = content.strip()
        return text or None

    if isinstance(content, list):
        chunks: list[str] = []
        for item in content:
            if isinstance(item, dict) and item.get("type") == "text":
                item_text = item.get("text")
                if isinstance(item_text, str):
                    chunks.append(item_text.strip())
        merged = " ".join(part for part in chunks if part)
        return merged or None

    return None


async def upload_file(*, file_name: str, file_bytes: bytes, file_key: str, content_type: str = "") -> UploadFileResponse:
    """Upload file to media API and enrich image payload with AI description."""
    if not file_name:
        raise MediaApiError("Имя файла отсутствует")
    if not file_bytes:
        raise MediaApiError("Файл пустой")

    if not settings.API_KEY:
        logger.warning("API_KEY is empty — sending request to media API without auth header")

    mime = content_type or ""
    if not mime or mime == "application/octet-stream":
        guessed, _ = mimetypes.guess_type(file_name)
        if guessed:
            mime = guessed
    if not mime:
        mime = "application/octet-stream"

    files = {"file": (file_name, file_bytes, mime)}
    headers: dict[str, str] = {}
    if settings.API_KEY:
        headers["X-API-Key"] = settings.API_KEY

    try:
        async with httpx.AsyncClient(timeout=settings.MEDIA_API_TIMEOUT_SECONDS) as client:
            resp = await client.post(
                f"{settings.MEDIA_API_BASE_URL.rstrip('/')}/api/media/upload",
                files=files,
                headers=headers,
            )
            if not resp.is_success:
                try:
                    err_body = resp.json()
                    media_message = err_body.get("error", {}).get("message", "")
                except Exception:
                    media_message = ""
                raise MediaApiError(
                    media_message or f"Media API вернул ошибку {resp.status_code}",
                    details={"status": resp.status_code, "body": resp.text[:500]},
                )
            media_payload = resp.json()
    except MediaApiError:
        raise
    except Exception as exc:
        raise MediaApiError("Не удалось подключиться к media API", details={"error": str(exc)}) from exc

    url = _extract_file_url(media_payload)
    ext = Path(file_name).suffix.lower()
    is_image = ext in {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".svg"} or _is_image_url(url)
    img_payload: ImgPayload | None = None

    if is_image:
        try:
            description = await _describe_image_with_openrouter(url)
        except OpenRouterError as exc:
            logger.warning("OpenRouter description skipped: %s", exc)
            description = None
        img_payload = ImgPayload(source=url, description=description)

    return UploadFileResponse(
        file_name=file_name,
        file_key=file_key,
        url=url,
        img=img_payload,
    )

