"""Schemas for Tochka payment links."""

from typing import Literal

from pydantic import BaseModel, Field


class PaymentLinkCreateRequest(BaseModel):
    """Create link payload for payment operation."""

    purpose: str = Field(
        default="Тестовая оплата Automatoria",
        max_length=255,
    )
    telegram_id: int | None = Field(
        default=None,
        description="Optional Telegram user id for metadata.",
    )
    amount_rub: Literal[5000] = Field(
        default=5000,
        description="Fixed amount for test payment gateway.",
    )


class PaymentLinkResponse(BaseModel):
    """Unified response for created payment link."""

    provider: str
    mode: str
    operation_id: str
    amount_rub: int
    payment_url: str
    status: str


class PaymentOperationStatusResponse(BaseModel):
    """Mock payment operation status."""

    operation_id: str
    amount_rub: int
    status: str
