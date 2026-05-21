"""Pydantic schemas for file upload and image description."""

from pydantic import BaseModel, ConfigDict


class ImgPayload(BaseModel):
    """Structured image payload stored in answers/export."""

    source: str
    description: str | None = None


class UploadFileResponse(BaseModel):
    """Upload response for web client."""

    file_name: str
    file_key: str
    url: str
    img: ImgPayload | None = None

    model_config = ConfigDict(from_attributes=True)

