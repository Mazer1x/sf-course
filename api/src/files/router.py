"""Files API router.

Provides upload endpoint used by chat-ui.
"""

import logging

from fastapi import APIRouter, File, Form, UploadFile

from src.files.schemas import UploadFileResponse
from src.files.service import upload_file

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/files", tags=["files"])


@router.post(
    "/upload",
    response_model=UploadFileResponse,
    summary="Upload file to media service",
)
async def upload_file_endpoint(
    file: UploadFile = File(...),
    file_key: str = Form(...),
) -> UploadFileResponse:
    """Upload file and optionally generate image description via OpenRouter."""
    try:
        file_bytes = await file.read()
        return await upload_file(
            file_name=file.filename or "",
            file_bytes=file_bytes,
            file_key=file_key,
            content_type=file.content_type or "",
        )
    except Exception:
        logger.exception("files/upload failed: file=%s file_key=%s", file.filename, file_key)
        raise

