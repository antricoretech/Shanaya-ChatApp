"""Razorpay payment provider adapter."""
from __future__ import annotations

import hashlib
import hmac
import json
from typing import Any

import httpx

from shanaya_api.core.errors import ApiError
from shanaya_api.payments.base import CheckoutSessionResult, ProviderCredentials, ValidationResult, WebhookEventResult


class RazorpayAdapter:
    provider_name = "razorpay"

    async def validate_configuration(self, creds: ProviderCredentials) -> ValidationResult:
        if not creds.merchant_or_client_id.strip() or not creds.secret.strip():
            return ValidationResult(False, "Razorpay Key ID and Key Secret are required.")
        if not creds.webhook_secret.strip():
            return ValidationResult(False, "Razorpay Webhook Secret is required.")
        expected_prefix = "rzp_live_" if creds.mode == "live" else "rzp_test_"
        if not creds.merchant_or_client_id.startswith(expected_prefix):
            return ValidationResult(
                False,
                f"Razorpay Key ID should start with '{expected_prefix}' for {creds.mode} mode.",
            )
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                resp = await client.get(
                    "https://api.razorpay.com/v1/orders?count=1",
                    auth=(creds.merchant_or_client_id, creds.secret),
                )
            if resp.status_code == 200:
                return ValidationResult(True, f"Razorpay {creds.mode} credentials verified.")
            if resp.status_code == 401:
                return ValidationResult(False, "Razorpay rejected the Key ID or Key Secret (401).")
            return ValidationResult(False, f"Razorpay validation returned HTTP {resp.status_code}.")
        except Exception as exc:
            return ValidationResult(False, f"Razorpay connectivity error: {exc}")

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
    ) -> CheckoutSessionResult:
        async with httpx.AsyncClient(timeout=12.0) as client:
            resp = await client.post(
                "https://api.razorpay.com/v1/orders",
                auth=(creds.merchant_or_client_id, creds.secret),
                json={
                    "amount": amount_minor,
                    "currency": currency.upper(),
                    "receipt": internal_order_id[:40],
                    "notes": {"internal_order_id": internal_order_id, "description": description[:200]},
                },
            )
        if resp.status_code not in (200, 201):
            raise ApiError(502, "provider_order_failed", f"Razorpay order creation failed ({resp.status_code}).")
        data = resp.json()
        provider_order_id = data["id"]
        return CheckoutSessionResult(
            provider_order_id=provider_order_id,
            checkout_url=None,
            client_payload={
                "provider": "razorpay",
                "key_id": creds.merchant_or_client_id,
                "order_id": provider_order_id,
                "amount": amount_minor,
                "currency": currency.upper(),
                "description": description,
                "prefill": {"email": customer_email} if customer_email else {},
                "callback_url": return_url,
            },
        )

    async def verify_and_parse_webhook(
        self,
        creds: ProviderCredentials,
        *,
        headers: dict[str, str],
        raw_body: bytes,
    ) -> WebhookEventResult:
        sig = headers.get("x-razorpay-signature", "")
        if not sig or not creds.webhook_secret:
            raise ApiError(401, "invalid_webhook_signature", "Missing Razorpay webhook signature.")
        expected = hmac.new(creds.webhook_secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected, sig):
            raise ApiError(401, "invalid_webhook_signature", "Razorpay webhook signature verification failed.")

        payload: dict[str, Any] = json.loads(raw_body.decode("utf-8"))
        event_type = payload.get("event", "")
        payment_entity = (payload.get("payload") or {}).get("payment", {}).get("entity", {})
        refund_entity = (payload.get("payload") or {}).get("refund", {}).get("entity", {})
        dispute_entity = (payload.get("payload") or {}).get("dispute", {}).get("entity", {})
        order_entity = (payload.get("payload") or {}).get("order", {}).get("entity", {})

        entity = payment_entity or order_entity or refund_entity or dispute_entity
        notes = entity.get("notes") or {}
        internal_order_id = notes.get("internal_order_id")
        provider_order_id = entity.get("order_id") or order_entity.get("id")
        provider_payment_id = payment_entity.get("id") or refund_entity.get("payment_id") or dispute_entity.get("payment_id")
        event_id = headers.get("x-razorpay-event-id") or f"{event_type}:{provider_payment_id or provider_order_id or hash(raw_body)}"

        outcome = "ignored"
        if event_type in {"payment.captured", "order.paid"}:
            outcome = "paid"
        elif event_type == "payment.failed":
            outcome = "failed"
        elif event_type in {"refund.processed", "refund.created"}:
            outcome = "refunded"
        elif event_type.startswith("payment.dispute."):
            outcome = "disputed"

        return WebhookEventResult(
            event_id=str(event_id),
            event_type=event_type,
            outcome=outcome,
            order_id=internal_order_id,
            provider_order_id=provider_order_id,
            provider_payment_id=provider_payment_id,
            amount_minor=entity.get("amount"),
            currency=entity.get("currency"),
            fee_minor=payment_entity.get("fee"),
            summary={"event": event_type, "provider_order_id": provider_order_id, "provider_payment_id": provider_payment_id},
        )
