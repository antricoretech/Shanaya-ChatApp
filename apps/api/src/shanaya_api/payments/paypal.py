"""PayPal payment provider adapter."""
from __future__ import annotations

import json
from typing import Any

import httpx

from shanaya_api.core.errors import ApiError
from shanaya_api.payments.base import CheckoutSessionResult, ProviderCredentials, ValidationResult, WebhookEventResult


class PayPalAdapter:
    provider_name = "paypal"

    @staticmethod
    def _base_url(mode: str) -> str:
        return "https://api-m.paypal.com" if mode == "live" else "https://api-m.sandbox.paypal.com"

    async def _get_access_token(self, creds: ProviderCredentials) -> str:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                f"{self._base_url(creds.mode)}/v1/oauth2/token",
                auth=(creds.merchant_or_client_id, creds.secret),
                data={"grant_type": "client_credentials"},
                headers={"Accept": "application/json"},
            )
        if resp.status_code != 200:
            raise ApiError(502, "provider_auth_failed", f"PayPal OAuth failed ({resp.status_code}).")
        return resp.json()["access_token"]

    async def validate_configuration(self, creds: ProviderCredentials) -> ValidationResult:
        if not creds.merchant_or_client_id.strip() or not creds.secret.strip():
            return ValidationResult(False, "PayPal Client ID and Client Secret are required.")
        if not creds.webhook_secret.strip():
            return ValidationResult(False, "PayPal Webhook ID is required for webhook signature verification.")
        try:
            await self._get_access_token(creds)
            return ValidationResult(True, f"PayPal {creds.mode} OAuth credentials verified.")
        except Exception as exc:
            return ValidationResult(False, f"PayPal validation failed: {exc}")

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
        token = await self._get_access_token(creds)
        value_str = f"{amount_minor / 100:.2f}"
        async with httpx.AsyncClient(timeout=12.0) as client:
            resp = await client.post(
                f"{self._base_url(creds.mode)}/v2/checkout/orders",
                headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
                json={
                    "intent": "CAPTURE",
                    "purchase_units": [
                        {
                            "reference_id": internal_order_id,
                            "custom_id": internal_order_id,
                            "description": description[:127],
                            "amount": {"currency_code": currency.upper(), "value": value_str},
                        }
                    ],
                    "application_context": {
                        "return_url": return_url,
                        "cancel_url": f"{return_url}?cancelled=1",
                    },
                },
            )
        if resp.status_code not in (200, 201):
            raise ApiError(502, "provider_order_failed", f"PayPal order creation failed ({resp.status_code}).")
        data = resp.json()
        approve_url = next((lnk["href"] for lnk in data.get("links", []) if lnk.get("rel") == "approve"), None)
        return CheckoutSessionResult(
            provider_order_id=data["id"],
            checkout_url=approve_url,
            client_payload={
                "provider": "paypal",
                "order_id": data["id"],
                "approve_url": approve_url,
            },
        )

    async def verify_and_parse_webhook(
        self,
        creds: ProviderCredentials,
        *,
        headers: dict[str, str],
        raw_body: bytes,
    ) -> WebhookEventResult:
        required_headers = (
            "paypal-transmission-id",
            "paypal-transmission-time",
            "paypal-cert-url",
            "paypal-auth-algo",
            "paypal-transmission-sig",
        )
        if any(not headers.get(h) for h in required_headers) or not creds.webhook_secret:
            raise ApiError(401, "invalid_webhook_signature", "Missing PayPal webhook verification headers.")

        payload: dict[str, Any] = json.loads(raw_body.decode("utf-8"))
        token = await self._get_access_token(creds)
        async with httpx.AsyncClient(timeout=10.0) as client:
            verify_resp = await client.post(
                f"{self._base_url(creds.mode)}/v1/notifications/verify-webhook-signature",
                headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
                json={
                    "auth_algo": headers["paypal-auth-algo"],
                    "cert_url": headers["paypal-cert-url"],
                    "transmission_id": headers["paypal-transmission-id"],
                    "transmission_sig": headers["paypal-transmission-sig"],
                    "transmission_time": headers["paypal-transmission-time"],
                    "webhook_id": creds.webhook_secret,
                    "webhook_event": payload,
                },
            )
        if verify_resp.status_code != 200 or verify_resp.json().get("verification_status") != "SUCCESS":
            raise ApiError(401, "invalid_webhook_signature", "PayPal webhook signature verification failed.")

        event_type = payload.get("event_type", "")
        resource = payload.get("resource") or {}
        internal_order_id = resource.get("custom_id")
        provider_order_id = (resource.get("supplementary_data") or {}).get("related_ids", {}).get("order_id") or resource.get("id")
        provider_payment_id = resource.get("id")

        amt_obj = resource.get("amount") or {}
        amount_minor = None
        if amt_obj.get("value"):
            try:
                amount_minor = int(round(float(amt_obj["value"]) * 100))
            except ValueError:
                amount_minor = None

        outcome = "ignored"
        if event_type in {"PAYMENT.CAPTURE.COMPLETED", "CHECKOUT.ORDER.APPROVED"}:
            outcome = "paid" if event_type == "PAYMENT.CAPTURE.COMPLETED" else "ignored"
        elif event_type == "PAYMENT.CAPTURE.DENIED":
            outcome = "failed"
        elif event_type == "PAYMENT.CAPTURE.REFUNDED":
            outcome = "refunded"
        elif event_type == "CUSTOMER.DISPUTE.CREATED":
            outcome = "disputed"

        return WebhookEventResult(
            event_id=str(payload.get("id") or headers["paypal-transmission-id"]),
            event_type=event_type,
            outcome=outcome,
            order_id=internal_order_id,
            provider_order_id=provider_order_id,
            provider_payment_id=provider_payment_id,
            amount_minor=amount_minor,
            currency=amt_obj.get("currency_code"),
            fee_minor=None,
            summary={"event_type": event_type, "provider_order_id": provider_order_id},
        )
