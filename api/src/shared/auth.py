"""API key authentication dependency.

Used to protect admin/export endpoints.
Survey flow endpoints stay public (web client needs them).
"""

from fastapi import Header, HTTPException, status

from src.config import settings


async def verify_api_key(
    x_api_key: str = Header(..., alias="X-API-Key"),
) -> str:
    """Validate API key from request header.

    Raises 403 if key is missing or invalid.
    Returns the key on success.
    """
    if not settings.API_KEY:
        # No key configured — allow all (development mode)
        return x_api_key

    if x_api_key != settings.API_KEY:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid API key",
        )
    return x_api_key
