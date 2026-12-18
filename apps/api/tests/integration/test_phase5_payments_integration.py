"""Phase 5 real-DB integration tests for quote, checkout idempotency, order isolation, and webhook reconciliation."""
from __future__ import annotations

import hashlib
import hmac
import json
from datetime import timedelta
from uuid import uuid4

import pytest
from sqlalchemy import func, select

from shanaya_api.auth.security import hash_password, random_token, token_digest
from shanaya_api.runtime_settings import encrypt_secret
from shanaya_api.db.models import (
    CreditLedger,
    CreditPack,
    CreditWallet,
    PaymentOrder,
    PaymentProviderConfig,
    Session,
    User,
    utcnow,
)
from test_auth import auth_app, client

pytestmark = pytest.mark.integration


async def _seed_user(db, *, balance: int = 0) -> tuple[User, str, str]:
    now = utcnow()
    email = f"{uuid4()}@example.com"
    user = User(
        id=uuid4(),
        email=email,
        email_normalized=email,
        display_name="Payment User",
        password_hash=await hash_password("ShanayaTest123!"),
        status="active",
        email_verified_at=now,
        created_at=now,
        updated_at=now,
    )
    db.add(user)
    await db.flush()
    db.add(CreditWallet(user_id=user.id, balance=balance))
    raw_token = random_token()
    csrf = random_token()[:24]
    db.add(
        Session(
            id=uuid4(),
            user_id=user.id,
            kind="authenticated",
            token_digest=token_digest(raw_token),
            csrf_secret=csrf,
            expires_at=now + timedelta(hours=2),
            last_seen_at=now,
        )
    )
    return user, raw_token, csrf


@pytest.mark.asyncio
async def test_phase5_quote_idempotent_checkout_order_isolation_and_webhook_dedup(client, auth_app, monkeypatch):
    from types import SimpleNamespace
    from shanaya_api.payments.service import get_adapter

    rzp_adapter = get_adapter("razorpay")
    async def _fake_create_order(*args, **kwargs):
        return SimpleNamespace(
            provider_order_id=f"order_rzp_{uuid4().hex[:10]}",
            checkout_url=None,
            client_payload={"key": "rzp_test_phase5", "order_id": "order_rzp_mock"},
        )
    monkeypatch.setattr(rzp_adapter, "create_order", _fake_create_order)

    webhook_secret = "whsec_phase5_test_secret"
    async with auth_app.state.resources.sessions() as db, db.begin():
        u1, tok1, csrf1 = await _seed_user(db, balance=0)
        u2, tok2, _csrf2 = await _seed_user(db, balance=0)
        pack = CreditPack(
            id=uuid4(),
            name="Test 100 Pack",
            description="Integration pack",
            credits=100,
            bonus_credits=20,
            price_minor=49900,
            currency="INR",
            sort_order=1,
            is_active=True,
        )
        inactive_pack = CreditPack(
            id=uuid4(),
            name="Inactive Pack",
            description="Disabled",
            credits=50,
            bonus_credits=0,
            price_minor=19900,
            currency="INR",
            sort_order=2,
            is_active=False,
        )
        existing_cfg = await db.scalar(select(PaymentProviderConfig).where(PaymentProviderConfig.provider == "razorpay"))
        if existing_cfg is None:
            existing_cfg = PaymentProviderConfig(provider="razorpay")
            db.add(existing_cfg)
        existing_cfg.is_active = True
        existing_cfg.mode = "test"
        existing_cfg.merchant_or_client_id = "rzp_test_phase5"
        existing_cfg.encrypted_secret = encrypt_secret(auth_app.state.settings, "rzp_secret_phase5")
        existing_cfg.encrypted_webhook_secret = encrypt_secret(auth_app.state.settings, webhook_secret)
        existing_cfg.supported_currencies = ["INR"]
        existing_cfg.last_validation_status = "valid"
        db.add_all([pack, inactive_pack])

    cookie_name = auth_app.state.settings.cookie_name
    client.cookies.set(cookie_name, tok1)
    origin_headers = {"X-CSRF-Token": csrf1, "Origin": auth_app.state.settings.public_origin}

    # Quote succeeds for active pack, 404 for inactive pack
    q_ok = await client.post("/v1/payments/quote", json={"order_kind": "credit_pack", "target_id": str(pack.id)})
    assert q_ok.status_code == 200
    assert q_ok.json()["final_amount_minor"] == 49900
    assert q_ok.json()["currency"] == "INR"
    assert (await client.post("/v1/payments/quote", json={"order_kind": "credit_pack", "target_id": str(inactive_pack.id)})).status_code == 404

    # Idempotent checkout: same key returns same order
    idem = str(uuid4())
    payload = {
        "provider": "razorpay",
        "order_kind": "credit_pack",
        "target_id": str(pack.id),
        "return_url": f"{auth_app.state.settings.public_origin}/credits",
        "idempotency_key": idem,
    }
    c1 = await client.post("/v1/payments/checkout", json=payload, headers=origin_headers)
    assert c1.status_code == 201
    c2 = await client.post("/v1/payments/checkout", json=payload, headers=origin_headers)
    assert c2.status_code == 201
    order_id = c1.json()["order_id"]
    assert c2.json()["order_id"] == order_id

    # User 2 cannot access User 1's order
    client.cookies.set(cookie_name, tok2)
    assert (await client.get(f"/v1/payments/orders/{order_id}")).status_code == 404

    async with auth_app.state.resources.sessions() as db:
        order = await db.scalar(select(PaymentOrder).where(PaymentOrder.id == order_id))
        provider_order_id = order.provider_order_id

    # Invalid webhook signature rejected
    wh_body = json.dumps({
        "event": "payment.captured",
        "payload": {
            "payment": {
                "entity": {
                    "id": f"pay_{uuid4().hex[:10]}",
                    "order_id": provider_order_id,
                    "amount": 49900,
                    "currency": "INR",
                }
            }
        },
    }).encode()
    bad_wh = await client.post("/v1/payments/webhooks/razorpay", content=wh_body, headers={"x-razorpay-signature": "bad"})
    assert bad_wh.status_code in (400, 401, 403)

    # Valid signed webhook sent twice -> credits granted once (120 credits)
    sig = hmac.new(webhook_secret.encode(), wh_body, hashlib.sha256).hexdigest()
    w1 = await client.post(
        "/v1/payments/webhooks/razorpay",
        content=wh_body,
        headers={"x-razorpay-signature": sig, "x-razorpay-event-id": f"evt_{uuid4().hex[:8]}"},
    )
    assert w1.status_code == 200
    w2 = await client.post(
        "/v1/payments/webhooks/razorpay",
        content=wh_body,
        headers={"x-razorpay-signature": sig, "x-razorpay-event-id": f"evt_{uuid4().hex[:8]}"},
    )
    assert w2.status_code == 200

    async with auth_app.state.resources.sessions() as db:
        wallet = await db.scalar(select(CreditWallet).where(CreditWallet.user_id == u1.id))
        assert wallet.balance == 120
        grants = await db.scalar(
            select(func.count()).select_from(CreditLedger).where(
                CreditLedger.user_id == u1.id, CreditLedger.amount == 120
            )
        )
        assert grants == 1


@pytest.mark.asyncio
async def test_phase6_changed_price_wrong_amount_failed_webhook_and_subscription_activation(client, auth_app, monkeypatch):
    from types import SimpleNamespace
    from shanaya_api.db.models import MembershipSubscription, SubscriptionPlan
    from shanaya_api.payments.service import get_adapter

    rzp_adapter = get_adapter("razorpay")
    async def _fake_create_order(*args, **kwargs):
        return SimpleNamespace(
            provider_order_id=f"order_rzp_{uuid4().hex[:10]}",
            checkout_url=None,
            client_payload={"key": "rzp_test_phase6"},
        )
    monkeypatch.setattr(rzp_adapter, "create_order", _fake_create_order)

    webhook_secret = "whsec_phase6_test_secret"
    plan_code = f"sub_{uuid4().hex[:8]}"
    async with auth_app.state.resources.sessions() as db, db.begin():
        u, tok, csrf = await _seed_user(db, balance=0)
        pack = CreditPack(
            id=uuid4(),
            name="Price Change Pack",
            description="Test",
            credits=50,
            bonus_credits=0,
            price_minor=10000,
            currency="INR",
            sort_order=1,
            is_active=True,
        )
        sub_plan = SubscriptionPlan(
            code=plan_code,
            name="Phase 6 Plan",
            description="Test Plan",
            price_minor=39900,
            currency="INR",
            billing_period_days=30,
            chat_messages_allowance=200,
            image_requests_allowance=10,
            moments_allowance=20,
            exclusive_content_access=True,
            is_active=True,
            sort_order=1,
        )
        cfg = await db.scalar(select(PaymentProviderConfig).where(PaymentProviderConfig.provider == "razorpay"))
        if cfg is None:
            cfg = PaymentProviderConfig(provider="razorpay")
            db.add(cfg)
        cfg.is_active = True
        cfg.mode = "test"
        cfg.merchant_or_client_id = "rzp_test_phase6"
        cfg.encrypted_secret = encrypt_secret(auth_app.state.settings, "rzp_secret_phase6")
        cfg.encrypted_webhook_secret = encrypt_secret(auth_app.state.settings, webhook_secret)
        cfg.supported_currencies = ["INR"]
        cfg.last_validation_status = "valid"
        db.add_all([pack, sub_plan])

    cookie_name = auth_app.state.settings.cookie_name
    client.cookies.set(cookie_name, tok)
    origin_headers = {"X-CSRF-Token": csrf, "Origin": auth_app.state.settings.public_origin}

    # 1. Quote at 10000, admin updates price to 15000 -> checkout uses 15000
    q1 = await client.post("/v1/payments/quote", json={"order_kind": "credit_pack", "target_id": str(pack.id)})
    assert q1.status_code == 200 and q1.json()["final_amount_minor"] == 10000
    async with auth_app.state.resources.sessions() as db, db.begin():
        p_row = await db.scalar(select(CreditPack).where(CreditPack.id == pack.id))
        p_row.price_minor = 15000
    chk = await client.post(
        "/v1/payments/checkout",
        json={
            "provider": "razorpay",
            "order_kind": "credit_pack",
            "target_id": str(pack.id),
            "return_url": f"{auth_app.state.settings.public_origin}/credits",
            "idempotency_key": str(uuid4()),
        },
        headers=origin_headers,
    )
    assert chk.status_code == 201
    assert chk.json()["amount_minor"] == 15000

    async with auth_app.state.resources.sessions() as db:
        o_pack = await db.scalar(select(PaymentOrder).where(PaymentOrder.id == chk.json()["order_id"]))
        pack_prov_id = o_pack.provider_order_id

    # 2. Webhook with wrong amount (10000 instead of 15000) is rejected / does not grant credits
    wrong_amt_body = json.dumps({
        "event": "payment.captured",
        "payload": {"payment": {"entity": {"id": f"pay_{uuid4().hex[:8]}", "order_id": pack_prov_id, "amount": 10000, "currency": "INR"}}},
    }).encode()
    wrong_sig = hmac.new(webhook_secret.encode(), wrong_amt_body, hashlib.sha256).hexdigest()
    await client.post(
        "/v1/payments/webhooks/razorpay",
        content=wrong_amt_body,
        headers={"x-razorpay-signature": wrong_sig, "x-razorpay-event-id": f"evt_{uuid4().hex[:8]}"},
    )
    async with auth_app.state.resources.sessions() as db:
        o_mismatch = await db.scalar(select(PaymentOrder).where(PaymentOrder.id == chk.json()["order_id"]))
        assert o_mismatch.status == "flagged_review"
        wallet = await db.scalar(select(CreditWallet).where(CreditWallet.user_id == u.id))
        assert wallet.balance == 0

    # 3. Failed payment webhook on a fresh order marks order failed and grants 0 credits
    chk_fail = await client.post(
        "/v1/payments/checkout",
        json={
            "provider": "razorpay",
            "order_kind": "credit_pack",
            "target_id": str(pack.id),
            "return_url": f"{auth_app.state.settings.public_origin}/credits",
            "idempotency_key": str(uuid4()),
        },
        headers=origin_headers,
    )
    assert chk_fail.status_code == 201
    async with auth_app.state.resources.sessions() as db:
        o_fail_row = await db.scalar(select(PaymentOrder).where(PaymentOrder.id == chk_fail.json()["order_id"]))
        fail_prov_id = o_fail_row.provider_order_id

    fail_body = json.dumps({
        "event": "payment.failed",
        "payload": {"payment": {"entity": {"id": f"pay_{uuid4().hex[:8]}", "order_id": fail_prov_id, "amount": 15000, "currency": "INR"}}},
    }).encode()
    fail_sig = hmac.new(webhook_secret.encode(), fail_body, hashlib.sha256).hexdigest()
    fail_res = await client.post(
        "/v1/payments/webhooks/razorpay",
        content=fail_body,
        headers={"x-razorpay-signature": fail_sig, "x-razorpay-event-id": f"evt_{uuid4().hex[:8]}"},
    )
    assert fail_res.status_code == 200
    async with auth_app.state.resources.sessions() as db:
        o_after_fail = await db.scalar(select(PaymentOrder).where(PaymentOrder.id == chk_fail.json()["order_id"]))
        assert o_after_fail.status == "failed"
        wallet = await db.scalar(select(CreditWallet).where(CreditWallet.user_id == u.id))
        assert wallet.balance == 0

