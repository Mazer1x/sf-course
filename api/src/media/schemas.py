"""Schemas for media search and generation endpoints."""
from typing import Optional
from pydantic import BaseModel, Field


class PhotoSearchRequest(BaseModel):
    query: str = Field(description="Unsplash search query")
    per_page: int = Field(default=8, ge=1, le=20)
    orientation: Optional[str] = Field(default=None, description="landscape | portrait | squarish")
    session_id: Optional[str] = Field(default=None, description="Session ID to fetch brand context for query refinement")


class PhotoResult(BaseModel):
    url: str
    thumb_url: str
    alt: str
    author: str
    author_url: str


class PhotoSearchResponse(BaseModel):
    photos: list[PhotoResult]


class ImageGenerateRequest(BaseModel):
    prompt: str = Field(description="Text prompt for AI image generation")


class ImageGenerateStartResponse(BaseModel):
    thread_id: str
    run_id: str
    status: str


class ImageStatusResponse(BaseModel):
    status: str = Field(description="pending | running | success | error")
    image_url: Optional[str] = None
    error: Optional[str] = None


class VideoGenerateRequest(BaseModel):
    prompt: str = Field(description="Text prompt for AI video generation")
    aspect_ratio: str = Field(default="16:9", description="16:9 or 9:16")
    duration: int = Field(default=6, description="Video duration in seconds: 4, 6, or 8")


class VideoGenerateStartResponse(BaseModel):
    job_id: str


class VideoStatusResponse(BaseModel):
    status: str = Field(description="pending | running | done | error")
    video_url: Optional[str] = None
    error: Optional[str] = None


class DescribeImageRequest(BaseModel):
    url: str = Field(description="Public image URL to describe")


class DescribeImageResponse(BaseModel):
    description: Optional[str] = Field(None, description="Generated image description in Russian")
