"""Business logic for Tochka payment links."""

from __future__ import annotations

import logging
from uuid import uuid4

import httpx

from src.config import settings
from src.payments import schemas
from src.shared.exceptions import ApplicationError, NotFoundError

logger = logging.getLogger(__name__)

_mock_operations: dict[str, dict] = {}


def _public_base_url() -> str:
    return settings.PUBLIC_BASE_URL.rstrip("/")


def _mock_payment_url(operation_id: str) -> str:
    return f"{_public_base_url()}{settings.API_V1_PREFIX}/payments/tochka/mock/pay/{operation_id}"


def _tochka_base_url() -> str:
    if settings.TOCHKA_SANDBOX:
        return settings.TOCHKA_SANDBOX_BASE_URL.rstrip("/")
    return settings.TOCHKA_API_BASE_URL.rstrip("/")


def _tochka_token() -> str:
    if settings.TOCHKA_SANDBOX:
        return settings.TOCHKA_API_TOKEN or settings.TOCHKA_SANDBOX_TOKEN
    return settings.TOCHKA_API_TOKEN


async def create_payment_link(
    request: schemas.PaymentLinkCreateRequest,
) -> schemas.PaymentLinkResponse:
    """Create Tochka payment link in mock, sandbox, or live mode."""
    if settings.TOCHKA_USE_MOCK:
        return _create_mock_link(request)
    if not _tochka_token():
        return _create_mock_link(request)
    return await _create_live_link(request)


def _create_mock_link(
    request: schemas.PaymentLinkCreateRequest,
) -> schemas.PaymentLinkResponse:
    operation_id = str(uuid4())
    _mock_operations[operation_id] = {
        "status": "created",
        "amount_rub": request.amount_rub,
        "purpose": request.purpose,
        "telegram_id": request.telegram_id,
    }
    return schemas.PaymentLinkResponse(
        provider="tochka",
        mode="mock",
        operation_id=operation_id,
        amount_rub=request.amount_rub,
        payment_url=_mock_payment_url(operation_id),
        status="created",
    )


async def _create_live_link(
    request: schemas.PaymentLinkCreateRequest,
) -> schemas.PaymentLinkResponse:
    url = f"{_tochka_base_url()}/payments"
    payload = {
        "Data": {
            "amount": request.amount_rub * 100,  # kopecks
            "purpose": request.purpose,
            "customerCode": (
                str(request.telegram_id)
                if request.telegram_id is not None
                else settings.TOCHKA_DEFAULT_CUSTOMER_CODE
            ),
            "redirectUrl": f"{_public_base_url()}{settings.API_V1_PREFIX}/payments/tochka/mock/callback/success",
            "failRedirectUrl": f"{_public_base_url()}{settings.API_V1_PREFIX}/payments/tochka/mock/callback/fail",
        }
    }
    headers = {
        "Authorization": f"Bearer {_tochka_token()}",
        "Content-Type": "application/json",
    }

    try:
        async with httpx.AsyncClient(timeout=settings.TOCHKA_TIMEOUT_SECONDS) as client:
            response = await client.post(url, headers=headers, json=payload)
            response.raise_for_status()
            body = response.json()
    except httpx.HTTPError as exc:
        logger.exception("Failed to create Tochka payment link")
        raise ApplicationError(
            message="Failed to create Tochka payment link",
            code="TOCHKA_API_ERROR",
            status_code=502,
            details={"error": str(exc)},
        ) from exc

    data = body.get("Data", {})
    operation_id = (
        data.get("operationId")
        or data.get("paymentOperationId")
        or body.get("operationId")
        or str(uuid4())
    )
    payment_url = (
        data.get("paymentUrl")
        or data.get("paymentLink")
        or data.get("url")
        or _mock_payment_url(operation_id)
    )
    status = data.get("status", "created")

    return schemas.PaymentLinkResponse(
        provider="tochka",
        mode="sandbox" if settings.TOCHKA_SANDBOX else "live",
        operation_id=operation_id,
        amount_rub=request.amount_rub,
        payment_url=payment_url,
        status=status,
    )


def mark_mock_paid(operation_id: str) -> schemas.PaymentOperationStatusResponse:
    """Mark a mock operation as paid and return status."""
    operation = _mock_operations.get(operation_id)
    if operation is None:
        raise NotFoundError("Payment operation", operation_id)

    operation["status"] = "paid"
    return schemas.PaymentOperationStatusResponse(
        operation_id=operation_id,
        amount_rub=operation["amount_rub"],
        status=operation["status"],
    )


def get_mock_status(operation_id: str) -> schemas.PaymentOperationStatusResponse:
    """Return current mock operation status."""
    operation = _mock_operations.get(operation_id)
    if operation is None:
        raise NotFoundError("Payment operation", operation_id)

    return schemas.PaymentOperationStatusResponse(
        operation_id=operation_id,
        amount_rub=operation["amount_rub"],
        status=operation["status"],
    )
