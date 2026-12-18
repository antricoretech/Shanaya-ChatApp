"""Cashfree payment provider adapter."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import httpx

from shanaya_api.core.errors import ApiError
from shanaya_api.payments.base import CheckoutSessionResult, ProviderCredentials, ValidationResult, WebhookEventResult


class CashfreeAdapter:
    provider_name = "cashfree"

    @staticmethod
    def _build_order_meta(return_url: str, internal_order_id: str) -> dict[str, str]:
        parts = urlsplit(return_url)
        query = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True) if k != "order_id"]
        query.append(("order_id", internal_order_id))
        safe_return = urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(query), parts.fragment))
        meta: dict[str, str] = {"return_url": safe_return}
        if parts.scheme == "https" and parts.netloc:
            meta["notify_url"] = f"{parts.scheme}://{parts.netloc}/api/v1/payments/webhooks/cashfree"
        return meta

    @staticmethod
    def _base_url(mode: str) -> str:
        return "https://api.cashfree.com/pg" if mode == "live" else "https://sandbox.cashfree.com/pg"

    async def validate_configuration(self, creds: ProviderCredentials) -> ValidationResult:
        if not creds.merchant_or_client_id.strip() or not creds.secret.strip():
            return ValidationResult(False, "Cashfree App ID and Secret Key are required.")
        if not creds.webhook_secret.strip():
            return ValidationResult(False, "Cashfree Webhook Secret is required.")
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                resp = await client.get(
                    f"{self._base_url(creds.mode)}/orders/validation-probe-nonexistent",
                    headers={
                        "x-client-id": creds.merchant_or_client_id,
                        "x-client-secret": creds.secret,
                        "x-api-version": "2023-08-01",
                    },
                )
            if resp.status_code in (200, 404):
                return ValidationResult(True, f"Cashfree {creds.mode} credentials verified.")
            if resp.status_code in (401, 403):
                return ValidationResult(False, f"Cashfree rejected credentials ({resp.status_code}).")
            return ValidationResult(False, f"Cashfree validation returned HTTP {resp.status_code}.")
        except Exception as exc:
            return ValidationResult(False, f"Cashfree connectivity error: {exc}")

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
                f"{self._base_url(creds.mode)}/orders",
                headers={
                    "x-client-id": creds.merchant_or_client_id,
                    "x-client-secret": creds.secret,
                    "x-api-version": "2023-08-01",
                    "Content-Type": "application/json",
                },
                json={
                    "order_id": internal_order_id,
                    "order_amount": round(amount_minor / 100, 2),
                    "order_currency": currency.upper(),
                    "order_note": description[:200],
                    "customer_details": {
                        "customer_id": internal_order_id[:45],
                        "customer_email": customer_email or "member@shanaya.app",
                        "customer_phone": "9999999999",
                    },
                    "order_meta": self._build_order_meta(return_url, internal_order_id),
                },
            )
        if resp.status_code not in (200, 201):
            raise ApiError(502, "provider_order_failed", f"Cashfree order creation failed ({resp.status_code}).")
        data = resp.json()
        return CheckoutSessionResult(
            provider_order_id=str(data.get("cf_order_id") or data.get("order_id") or internal_order_id),
            checkout_url=None,
            client_payload={
                "provider": "cashfree",
                "mode": creds.mode,
                "order_id": internal_order_id,
                "payment_session_id": data.get("payment_session_id"),
            },
        )

    async def verify_and_parse_webhook(
        self,
        creds: ProviderCredentials,
        *,
        headers: dict[str, str],
        raw_body: bytes,
    ) -> WebhookEventResult:
        sig = headers.get("x-webhook-signature", "")
        ts = headers.get("x-webhook-timestamp", "")
        secret = creds.webhook_secret or creds.secret
        if not sig or not ts or not secret:
            raise ApiError(401, "invalid_webhook_signature", "Missing Cashfree webhook signature headers.")
        signed_payload = ts.encode("utf-8") + raw_body
        expected = base64.b64encode(hmac.new(secret.encode("utf-8"), signed_payload, hashlib.sha256).digest()).decode("ascii")
        if not hmac.compare_digest(expected, sig):
            raise ApiError(401, "invalid_webhook_signature", "Cashfree webhook signature verification failed.")

        payload: dict[str, Any] = json.loads(raw_body.decode("utf-8"))
        event_type = payload.get("type", "")
        data = payload.get("data") or {}
        order_obj = data.get("order") or {}
        payment_obj = data.get("payment") or {}

        internal_order_id = order_obj.get("order_id")
        provider_payment_id = str(payment_obj.get("cf_payment_id") or "") or None
        amount_minor = None
        if order_obj.get("order_amount") is not None:
            amount_minor = int(round(float(order_obj["order_amount"]) * 100))

        outcome = "ignored"
        if event_type == "PAYMENT_SUCCESS_WEBHOOK":
            outcome = "paid"
        elif event_type == "PAYMENT_FAILED_WEBHOOK":
            outcome = "failed"
        elif event_type == "PAYMENT_USER_DROPPED_WEBHOOK":
            outcome = "cancelled"
        elif event_type == "REFUND_STATUS_WEBHOOK":
            outcome = "refunded"
        elif event_type in {"DISPUTE_CREATED", "PAYMENT_CHARGES_DISPUTE_WEBHOOK"}:
            outcome = "disputed"

        return WebhookEventResult(
            event_id=f"{event_type}:{provider_payment_id or internal_order_id}:{ts}",
            event_type=event_type,
            outcome=outcome,
            order_id=internal_order_id,
            provider_order_id=internal_order_id,
            provider_payment_id=provider_payment_id,
            amount_minor=amount_minor,
            currency=order_obj.get("order_currency"),
            fee_minor=None,
            summary={"type": event_type, "order_id": internal_order_id},
        )

    async def fetch_order_status(
        self,
        creds: ProviderCredentials,
        *,
        internal_order_id: str,
    ) -> WebhookEventResult | None:
        """Query Cashfree PG v3 GET /orders/{order_id} to reconcile pending orders."""
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(
                    f"{self._base_url(creds.mode)}/orders/{internal_order_id}",
                    headers={
                        "x-client-id": creds.merchant_or_client_id,
                        "x-client-secret": creds.secret,
                        "x-api-version": "2023-08-01",
                    },
                )
            if resp.status_code != 200:
                return None
            data: dict[str, Any] = resp.json()
        except Exception:
            return None

        order_status = str(data.get("order_status") or "").upper()
        outcome = "ignored"
        if order_status == "PAID":
            outcome = "paid"
        elif order_status in {"EXPIRED", "TERMINATED", "TERMINATION_REQUESTED"}:
            outcome = "cancelled"

        amount_minor = None
        if data.get("order_amount") is not None:
            amount_minor = int(round(float(data["order_amount"]) * 100))

        return WebhookEventResult(
            event_id=f"RECONCILE:{internal_order_id}:{order_status}",
            event_type=f"ORDER_STATUS_{order_status}",
            outcome=outcome,
            order_id=internal_order_id,
            provider_order_id=str(data.get("cf_order_id") or internal_order_id),
            provider_payment_id=None,
            amount_minor=amount_minor,
            currency=data.get("order_currency"),
            fee_minor=None,
            summary={"type": f"ORDER_STATUS_{order_status}", "order_id": internal_order_id},
        )
