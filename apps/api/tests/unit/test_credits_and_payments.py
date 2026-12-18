"""Unit tests for credit pricing, 15-message allowance, Image Request refunds, and payment webhook verification."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import pytest

from shanaya_api.core.errors import ApiError
from shanaya_api.payments.base import ProviderCredentials
from shanaya_api.payments.cashfree import CashfreeAdapter
from shanaya_api.payments.razorpay import RazorpayAdapter


@pytest.mark.asyncio
async def test_razorpay_webhook_signature_valid_and_invalid():
    adapter = RazorpayAdapter()
    creds = ProviderCredentials(
        provider="razorpay",
        mode="test",
        merchant_or_client_id="rzp_test_123456",
        secret="secret_123",
        webhook_secret="whsec_test_999",
        supported_currencies=["INR"],
    )
    payload = {
        "event": "payment.captured",
        "payload": {
            "payment": {
                "entity": {
                    "id": "pay_abc123",
                    "order_id": "order_xyz789",
                    "amount": 19900,
                    "currency": "INR",
                    "fee": 398,
                    "notes": {"internal_order_id": "00000000-0000-0000-0000-000000000001"},
                }
            }
        },
    }
    raw = json.dumps(payload).encode("utf-8")
    sig = hmac.new(b"whsec_test_999", raw, hashlib.sha256).hexdigest()

    res = await adapter.verify_and_parse_webhook(
        creds,
        headers={"x-razorpay-signature": sig, "x-razorpay-event-id": "evt_1"},
        raw_body=raw,
    )
    assert res.outcome == "paid"
    assert res.amount_minor == 19900
    assert res.currency == "INR"
    assert res.order_id == "00000000-0000-0000-0000-000000000001"

    with pytest.raises(ApiError) as exc:
        await adapter.verify_and_parse_webhook(
            creds,
            headers={"x-razorpay-signature": "bad_sig"},
            raw_body=raw,
        )
    assert exc.value.status == 401


@pytest.mark.asyncio
async def test_cashfree_webhook_signature_valid_and_invalid():
    adapter = CashfreeAdapter()
    creds = ProviderCredentials(
        provider="cashfree",
        mode="test",
        merchant_or_client_id="cf_app_123",
        secret="cf_secret_123",
        webhook_secret="cf_wh_secret_123",
        supported_currencies=["INR"],
    )
    payload = {
        "type": "PAYMENT_SUCCESS_WEBHOOK",
        "data": {
            "order": {
                "order_id": "00000000-0000-0000-0000-000000000002",
                "order_amount": 399.00,
                "order_currency": "INR",
            },
            "payment": {"cf_payment_id": "cf_pay_999"},
        },
    }
    raw = json.dumps(payload).encode("utf-8")
    ts = "1700000000"
    sig = base64.b64encode(
        hmac.new(b"cf_wh_secret_123", ts.encode("utf-8") + raw, hashlib.sha256).digest()
    ).decode("ascii")

    res = await adapter.verify_and_parse_webhook(
        creds,
        headers={"x-webhook-signature": sig, "x-webhook-timestamp": ts},
        raw_body=raw,
    )
    assert res.outcome == "paid"
    assert res.amount_minor == 39900
    assert res.currency == "INR"
    assert res.provider_payment_id == "cf_pay_999"

    with pytest.raises(ApiError) as exc:
        await adapter.verify_and_parse_webhook(
            creds,
            headers={"x-webhook-signature": "invalid", "x-webhook-timestamp": ts},
            raw_body=raw,
        )
    assert exc.value.status == 401


def test_cashfree_build_order_meta_return_and_notify_urls():
    meta_prod = CashfreeAdapter._build_order_meta("https://shanaya.quietchat.in/credits?tab=packs", "ord-123")
    assert meta_prod["return_url"] == "https://shanaya.quietchat.in/credits?tab=packs&order_id=ord-123"
    assert meta_prod["notify_url"] == "https://shanaya.quietchat.in/api/v1/payments/webhooks/cashfree"

    meta_local = CashfreeAdapter._build_order_meta("http://localhost:3000/membership", "ord-456")
    assert meta_local["return_url"] == "http://localhost:3000/membership?order_id=ord-456"
    assert "notify_url" not in meta_local
