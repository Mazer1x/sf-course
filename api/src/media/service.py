"""Media service: Unsplash search, AI image generation, AI video generation."""
from __future__ import annotations

import asyncio
import json
import logging
import re
from uuid import uuid4

from src.database import get_redis
from src.generator.client import LangGraphClient
from .schemas import (
    DescribeImageResponse,
    ImageGenerateStartResponse,
    ImageStatusResponse,
    PhotoResult,
    PhotoSearchResponse,
    VideoStatusResponse,
)

logger = logging.getLogger(__name__)

_VIDEO_JOB_TTL = 3600
_VIDEO_JOB_PREFIX = "media:video:"
_VIDEO_URL_RE = re.compile(r"URL:\s*(https?://\S+)")
_SEARCH_POLL_INTERVAL = 0.5
_SEARCH_TIMEOUT = 20.0


class MediaService:
    def __init__(self) -> None:
        self._langgraph = LangGraphClient()

    # ── Photo search via photo_search LangGraph graph on generator ────────

    async def search_photos(
        self,
        query: str,
        per_page: int = 10,
        orientation: str | None = None,
        session_id: str | None = None,
    ) -> PhotoSearchResponse:
        brand_context = await _get_brand_context(session_id) if session_id else None
        try:
            thread = await self._langgraph.create_thread()
            thread_id: str = thread["thread_id"]
            input_data: dict = {"query": query, "per_page": per_page, "orientation": orientation or "landscape"}
            if brand_context:
                input_data["brand_context"] = brand_context
            run = await self._langgraph.start_run(
                thread_id,
                input_data,
                graph_id="img_search_prod_func",
            )
            run_id: str = run["run_id"]

            elapsed = 0.0
            while elapsed < _SEARCH_TIMEOUT:
                await asyncio.sleep(_SEARCH_POLL_INTERVAL)
                elapsed += _SEARCH_POLL_INTERVAL
                data = await self._langgraph.get_run(thread_id, run_id)
                status = data.get("status", "")
                if status == "success":
                    thread_state = await self._langgraph.get_thread_state(thread_id)
                    values: dict = thread_state.get("values") or {}
                    return _extract_photo_results(values, query)
                if status == "error":
                    logger.error("photo_search run error for query=%r: %s", query, data.get("error"))
                    return PhotoSearchResponse(photos=[])

            logger.warning("photo_search timed out for query=%r", query)
            return PhotoSearchResponse(photos=[])

        except Exception as exc:
            logger.error("photo_search failed for query=%r: %s", query, exc)
            return PhotoSearchResponse(photos=[])

    # ── Image generation via img_gen LangGraph graph ──────────────────────

    async def start_image_generation(self, prompt: str) -> ImageGenerateStartResponse:
        thread = await self._langgraph.create_thread()
        thread_id: str = thread["thread_id"]
        run = await self._langgraph.start_run(
            thread_id,
            {"image_prompt": prompt},
            graph_id="img_gen_prod_func",
        )
        run_id: str = run["run_id"]
        logger.info("Started img_gen_prod_func run %s on thread %s", run_id, thread_id)
        return ImageGenerateStartResponse(thread_id=thread_id, run_id=run_id, status=run.get("status", "pending"))

    async def get_image_status(self, thread_id: str, run_id: str) -> ImageStatusResponse:
        data = await self._langgraph.get_run(thread_id, run_id)
        status: str = data.get("status", "unknown")

        if status == "success":
            thread_state = await self._langgraph.get_thread_state(thread_id)
            values: dict = thread_state.get("values") or {}
            image_url: str | None = values.get("generated_image_url")
            return ImageStatusResponse(status="success", image_url=image_url)

        if status == "error":
            error_msg = (data.get("error") or {}).get("message") or "Generation failed"
            return ImageStatusResponse(status="error", error=error_msg)

        return ImageStatusResponse(status=status)

    # ── Video generation via vid_gen LangGraph graph ──────────────────────

    async def start_video_generation(self, prompt: str, aspect_ratio: str = "16:9", duration: int = 6) -> str:
        """Start vid_gen via LangGraph. Returns job_id (stored in Redis with thread/run IDs)."""
        if aspect_ratio not in ("16:9", "9:16"):
            aspect_ratio = "16:9"
        if duration not in (4, 6, 8):
            duration = 6

        # Temp project_path on AutoAi server — vid_gen creates subdirs automatically
        project_path = f"/tmp/mediagen_{uuid4().hex}"

        input_data = {
            "project_path": project_path,
            "media_slots": [
                {
                    "slot_id": "vid_0",
                    "section_id": "generated",
                    "kind": "video",
                    "source": "ai_video",
                    "video_prompt": prompt,
                    "video_aspect_ratio": aspect_ratio,
                    "video_duration": duration,
                    "resolution": "1080p",
                }
            ],
        }

        thread = await self._langgraph.create_thread()
        thread_id: str = thread["thread_id"]
        run = await self._langgraph.start_run(thread_id, input_data, graph_id="vid_gen_prod_func")
        run_id: str = run["run_id"]
        logger.info("Started vid_gen_prod_func run %s on thread %s", run_id, thread_id)

        job_id = uuid4().hex
        redis = get_redis()
        await redis.setex(
            f"{_VIDEO_JOB_PREFIX}{job_id}",
            _VIDEO_JOB_TTL,
            json.dumps({"status": "running", "thread_id": thread_id, "run_id": run_id}),
        )
        return job_id

    async def get_video_status(self, job_id: str) -> VideoStatusResponse:
        redis = get_redis()
        raw = await redis.get(f"{_VIDEO_JOB_PREFIX}{job_id}")
        if raw is None:
            return VideoStatusResponse(status="error", error="Job not found or expired")

        stored: dict = json.loads(raw)
        thread_id: str | None = stored.get("thread_id")
        run_id: str | None = stored.get("run_id")

        if not thread_id or not run_id:
            return VideoStatusResponse(
                status=stored.get("status", "unknown"),
                video_url=stored.get("video_url"),
                error=stored.get("error"),
            )

        try:
            data = await self._langgraph.get_run(thread_id, run_id)
        except Exception as exc:
            logger.error("LangGraph get_run failed for vid_gen: %s", exc)
            return VideoStatusResponse(status="error", error=str(exc))

        lg_status: str = data.get("status", "unknown")

        if lg_status == "success":
            thread_state = await self._langgraph.get_thread_state(thread_id)
            values: dict = thread_state.get("values") or {}
            video_url = _extract_video_url(values)
            return VideoStatusResponse(status="done", video_url=video_url)

        if lg_status == "error":
            error_msg = (data.get("error") or {}).get("message") or "Video generation failed"
            return VideoStatusResponse(status="error", error=error_msg)

        # Map LangGraph statuses to our statuses
        status_map = {"pending": "pending", "running": "running", "success": "done"}
        return VideoStatusResponse(status=status_map.get(lg_status, "running"))


    # ── Image description via OpenRouter Gemini vision ────────────────────

    async def describe_image(self, url: str) -> DescribeImageResponse:
        from src.files.service import _describe_image_with_openrouter
        try:
            description = await _describe_image_with_openrouter(url)
        except Exception as exc:
            logger.warning("describe_image failed for %s: %s", url, exc)
            description = None
        return DescribeImageResponse(description=description)



def _extract_photo_results(values: dict, query: str) -> PhotoSearchResponse:
    photos: list[PhotoResult] = []
    for img in (values.get("photos") or []):
        if not isinstance(img, dict):
            continue
        url = img.get("url_full") or img.get("url") or ""
        if not url:
            continue
        photos.append(PhotoResult(
            url=url,
            thumb_url=img.get("url") or url,
            alt=img.get("alt") or query,
            author=img.get("photographer") or "",
            author_url=img.get("page_url") or "",
        ))
    return PhotoSearchResponse(photos=photos)


def _extract_video_url(values: dict) -> str | None:
    """Parse CDN video URL from vid_gen thread state."""
    video_data = values.get("media_parallel_video") or {}
    hints: dict = video_data.get("hints") or {}
    for hint_text in hints.values():
        if not isinstance(hint_text, str):
            continue
        m = _VIDEO_URL_RE.search(hint_text)
        if m:
            url = m.group(1).strip()
            if url.startswith("https://"):
                return url
    return None


async def _get_brand_context(session_id: str) -> str | None:
    """Build brand context string from session answers for LLM query refinement.

    Tries Redis first; falls back to PostgreSQL if the session has expired from cache.
    """
    answers = await _answers_from_redis(session_id) or await _answers_from_pg(session_id)
    if not answers:
        return None
    parts: list[str] = []
    if brand_name := (answers.get("brand_name") or "").strip():
        parts.append(f"Brand: {brand_name}")
    if activity := (answers.get("activity") or "").strip():
        parts.append(f"Industry/activity: {activity}")
    if offer := (answers.get("offer") or "").strip():
        parts.append(f"Offer: {offer}")
    return "; ".join(parts) if parts else None


async def _answers_from_redis(session_id: str) -> dict | None:
    try:
        redis = get_redis()
        raw = await redis.get(f"session:{session_id}")
        if raw:
            return json.loads(raw).get("answers") or {}
    except Exception as exc:
        logger.debug("_answers_from_redis failed for %s: %s", session_id, exc)
    return None


async def _answers_from_pg(session_id: str) -> dict | None:
    try:
        from src.database import async_session_factory
        from src.survey.models import AnswerRecord
        from sqlalchemy import select
        async with async_session_factory() as db:
            rows = await db.execute(
                select(AnswerRecord).where(AnswerRecord.session_id == session_id)
            )
            answers = {r.question_key: r.answer_value or "" for r in rows.scalars()}
            return answers if answers else None
    except Exception as exc:
        logger.warning("_answers_from_pg failed for %s: %s", session_id, exc)
    return None
