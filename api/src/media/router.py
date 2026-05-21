"""FastAPI router for media endpoints: photo search, image generation, video generation."""
import logging

import httpx
from fastapi import APIRouter, HTTPException, status

from .schemas import (
    DescribeImageRequest,
    DescribeImageResponse,
    ImageGenerateRequest,
    ImageGenerateStartResponse,
    ImageStatusResponse,
    PhotoSearchRequest,
    PhotoSearchResponse,
    VideoGenerateRequest,
    VideoGenerateStartResponse,
    VideoStatusResponse,
)
from .service import MediaService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/media", tags=["media"])
_service = MediaService()


@router.post("/search-photos", response_model=PhotoSearchResponse)
async def search_photos(request: PhotoSearchRequest) -> PhotoSearchResponse:
    return await _service.search_photos(request.query, request.per_page, request.orientation, request.session_id)


@router.post(
    "/generate-image",
    response_model=ImageGenerateStartResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def generate_image(request: ImageGenerateRequest) -> ImageGenerateStartResponse:
    try:
        return await _service.start_image_generation(request.prompt)
    except httpx.HTTPStatusError as exc:
        raise HTTPException(status_code=502, detail=f"LangGraph returned {exc.response.status_code}")
    except httpx.RequestError as exc:
        logger.error("LangGraph unreachable: %s", exc)
        raise HTTPException(status_code=503, detail="Image generation service is unreachable")


@router.get("/image-status/{thread_id}/{run_id}", response_model=ImageStatusResponse)
async def image_status(thread_id: str, run_id: str) -> ImageStatusResponse:
    try:
        return await _service.get_image_status(thread_id, run_id)
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code == 404:
            raise HTTPException(status_code=404, detail="Run not found")
        raise HTTPException(status_code=502, detail=f"LangGraph returned {exc.response.status_code}")
    except httpx.RequestError as exc:
        logger.error("LangGraph unreachable: %s", exc)
        raise HTTPException(status_code=503, detail="Image generation service is unreachable")


@router.post(
    "/generate-video",
    response_model=VideoGenerateStartResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def generate_video(request: VideoGenerateRequest) -> VideoGenerateStartResponse:
    job_id = await _service.start_video_generation(request.prompt, request.aspect_ratio, request.duration)
    return VideoGenerateStartResponse(job_id=job_id)


@router.get("/video-status/{job_id}", response_model=VideoStatusResponse)
async def video_status(job_id: str) -> VideoStatusResponse:
    return await _service.get_video_status(job_id)


@router.post("/describe-image", response_model=DescribeImageResponse)
async def describe_image(request: DescribeImageRequest) -> DescribeImageResponse:
    return await _service.describe_image(request.url)
