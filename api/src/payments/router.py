"""API routes for Tochka payment links."""

from fastapi import APIRouter
from fastapi.responses import PlainTextResponse, RedirectResponse

from src.config import settings
from src.payments import schemas, service

router = APIRouter(prefix="/payments/tochka", tags=["payments"])


@router.post(
    "/link",
    response_model=schemas.PaymentLinkResponse,
    summary="Create test Tochka payment link (default amount: 5000 RUB)",
)
async def create_link(
    body: schemas.PaymentLinkCreateRequest,
) -> schemas.PaymentLinkResponse:
    """Create payment link via Tochka API or mock mode."""
    return await service.create_payment_link(body)


@router.get(
    "/mock/pay/{operation_id}",
    summary="Mock payment page that marks operation as paid",
)
async def mock_pay(operation_id: str) -> RedirectResponse:
    """Simulate payment and redirect to callback returning 'ok'."""
    service.mark_mock_paid(operation_id)
    return RedirectResponse(
        url=(
            f"{settings.API_V1_PREFIX}/payments/tochka/mock/callback/success"
            f"?operation_id={operation_id}"
        ),
        status_code=307,
    )


@router.get(
    "/mock/callback/success",
    summary="Mock success callback (returns ok)",
)
async def mock_callback_success() -> PlainTextResponse:
    """Final callback endpoint required by the task."""
    return PlainTextResponse("ok")


@router.get(
    "/mock/callback/fail",
    summary="Mock fail callback",
)
async def mock_callback_fail() -> PlainTextResponse:
    """Mock failed payment callback."""
    return PlainTextResponse("fail")


@router.get(
    "/mock/status/{operation_id}",
    response_model=schemas.PaymentOperationStatusResponse,
    summary="Get mock payment operation status",
)
async def mock_status(
    operation_id: str,
) -> schemas.PaymentOperationStatusResponse:
    """Get current status for mock operation."""
    return service.get_mock_status(operation_id)
