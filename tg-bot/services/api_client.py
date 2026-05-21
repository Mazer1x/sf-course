"""Thin HTTP client for the Survey API (FastAPI backend).

Mirrors the same endpoints the chat-ui uses:
  POST /sessions
  GET  /sessions/{id}
  POST /sessions/{id}/answer
  POST /sessions/{id}/back
  POST /sessions/{id}/goto
"""

import logging
from typing import Any

import httpx

from config import settings

logger = logging.getLogger(__name__)

_BASE = settings.SURVEY_API_BASE


class SurveyApiClient:
    """Async wrapper around the unified survey API."""

    def __init__(self, base_url: str = _BASE, timeout: float = 30.0) -> None:
        self._base = base_url.rstrip("/")
        self._timeout = timeout

    async def _request(
        self,
        method: str,
        path: str,
        body: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        url = f"{self._base}{path}"
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            resp = await client.request(method, url, json=body)
            if not resp.is_success:
                detail = resp.text[:300]
                logger.error("API %s %s -> %s: %s", method, url, resp.status_code, detail)
                # Try to extract error message from JSON
                try:
                    data = resp.json()
                    msg = data.get("detail") or data.get("message") or detail
                except Exception:
                    msg = detail
                raise ApiError(resp.status_code, str(msg))
            return resp.json()

    # ── Public methods (identical to chat-ui ApiClient) ──

    async def create_session(
        self,
        source: str = "telegram",
        telegram_id: int | None = None,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {"source": source}
        if telegram_id is not None:
            body["telegram_id"] = telegram_id
        return await self._request("POST", "/sessions", body)

    async def get_session(self, session_id: str) -> dict[str, Any]:
        return await self._request("GET", f"/sessions/{session_id}")

    async def submit_answer(
        self,
        session_id: str,
        *,
        text: str | None = None,
        button_index: int | None = None,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {}
        if text is not None:
            body["text"] = text
        if button_index is not None:
            body["button_index"] = button_index
        return await self._request("POST", f"/sessions/{session_id}/answer", body)

    async def go_back(self, session_id: str) -> dict[str, Any]:
        return await self._request("POST", f"/sessions/{session_id}/back", {})

    async def goto_state(self, session_id: str, target: str) -> dict[str, Any]:
        return await self._request("POST", f"/sessions/{session_id}/goto", {"target_state": target})

    async def upload_file(
        self,
        file_name: str,
        file_bytes: bytes,
        file_key: str,
    ) -> dict[str, Any]:
        """Upload file bytes to /api/v1/files/upload, return response with url."""
        files_base = self._base.replace("/api/v1/survey", "/api/v1/files")
        url = f"{files_base}/upload"
        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(
                url,
                files={"file": (file_name, file_bytes)},
                data={"file_key": file_key},
            )
            if not resp.is_success:
                detail = resp.text[:300]
                logger.error("files/upload %s -> %s: %s", url, resp.status_code, detail)
                try:
                    data = resp.json()
                    msg = data.get("detail") or data.get("message") or detail
                except Exception:
                    msg = detail
                raise ApiError(resp.status_code, str(msg))
            return resp.json()


class ApiError(Exception):
    """Raised when the API returns a non-2xx response."""

    def __init__(self, status_code: int, message: str) -> None:
        self.status_code = status_code
        self.message = message
        super().__init__(f"API {status_code}: {message}")
