"""Common payment provider interface and data structures."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass(frozen=True)
class ProviderCredentials:
    provider: str
    mode: str  # "test" | "live"
    merchant_or_client_id: str
    secret: str
    webhook_secret: str
    supported_currencies: list[str]
    settings_json: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ValidationResult:
    valid: bool
    message: str


@dataclass(frozen=True)
class CheckoutSessionResult:
    provider_order_id: str
    checkout_url: str | None
    client_payload: dict[str, Any]


@dataclass(frozen=True)
class WebhookEventResult:
    event_id: str
    event_type: str
    outcome: str  # "paid" | "failed" | "cancelled" | "refunded" | "disputed" | "ignored"
    order_id: str | None
    provider_order_id: str | None
    provider_payment_id: str | None
    amount_minor: int | None
    currency: str | None
    fee_minor: int | None
    summary: dict[str, Any]


class PaymentProviderAdapter(Protocol):
    provider_name: str

    async def validate_configuration(self, creds: ProviderCredentials) -> ValidationResult: ...

    async def create_order(
        self,
        creds: ProviderCredentials,
        *,
        internal_order_id: str,
        amount_minor: int,
        currency: str,
        description: str,
        customer_email: str | None,
        return_url: str,
    ) -> CheckoutSessionResult: ...

    async def verify_and_parse_webhook(
        self,
        creds: ProviderCredentials,
        *,
        headers: dict[str, str],
        raw_body: bytes,
    ) -> WebhookEventResult: ...
