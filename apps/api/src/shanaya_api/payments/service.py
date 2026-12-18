"""Payment provider configuration, checkout order creation, and verified webhook processing."""
from __future__ import annotations

from datetime import timedelta
from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from shanaya_api.core.errors import ApiError
from shanaya_api.core.settings import Settings
from shanaya_api.credits.service import grant_purchased_credits, reverse_credits_for_refund
from shanaya_api.db.models import (
    CreditPack,
    MembershipEvent,
    MembershipSubscription,
    PaymentOrder,
    PaymentProviderConfig,
    PaymentProviderEvent,
    SubscriptionPeriodAllowance,
    SubscriptionPlan,
    User,
    utcnow,
)
from shanaya_api.payments.base import PaymentProviderAdapter, ProviderCredentials, ValidationResult
from shanaya_api.payments.cashfree import CashfreeAdapter
from shanaya_api.payments.paypal import PayPalAdapter
from shanaya_api.payments.razorpay import RazorpayAdapter
from shanaya_api.runtime_settings import decrypt_secret, encrypt_secret

PROVIDERS: tuple[str, ...] = ("razorpay", "paypal", "cashfree")

ADAPTERS: dict[str, PaymentProviderAdapter] = {
    "razorpay": RazorpayAdapter(),
    "paypal": PayPalAdapter(),
    "cashfree": CashfreeAdapter(),
}

DEFAULT_CURRENCIES: dict[str, list[str]] = {
    "razorpay": ["INR", "USD"],
    "paypal": ["USD", "EUR", "GBP"],
    "cashfree": ["INR"],
}


def _mask(value: str | None) -> str | None:
    if not value:
        return None
    if len(value) <= 8:
        return "••••••••"
    return f"{value[:4]}••••{value[-4:]}"


def get_adapter(provider: str) -> PaymentProviderAdapter:
    adapter = ADAPTERS.get(provider)
    if adapter is None:
        raise ApiError(400, "unsupported_provider", f"Unsupported payment provider '{provider}'.")
    return adapter


async def ensure_provider_rows(db: AsyncSession) -> dict[str, PaymentProviderConfig]:
    rows = (await db.scalars(select(PaymentProviderConfig))).all()
    by_name = {r.provider: r for r in rows}
    now = utcnow()
    for p in PROVIDERS:
        if p not in by_name:
            cfg = PaymentProviderConfig(
                provider=p,
                is_active=False,
                mode="test",
                merchant_or_client_id="",
                supported_currencies=list(DEFAULT_CURRENCIES[p]),
                settings_json={},
                updated_at=now,
            )
            db.add(cfg)
            by_name[p] = cfg
    await db.flush()
    return by_name


def _credentials_from_row(settings: Settings, row: PaymentProviderConfig) -> ProviderCredentials:
    secret = decrypt_secret(settings, row.encrypted_secret) if row.encrypted_secret else ""
    webhook_secret = decrypt_secret(settings, row.encrypted_webhook_secret) if row.encrypted_webhook_secret else ""
    return ProviderCredentials(
        provider=row.provider,
        mode=row.mode,
        merchant_or_client_id=row.merchant_or_client_id or "",
        secret=secret or "",
        webhook_secret=webhook_secret or "",
        supported_currencies=list(row.supported_currencies or DEFAULT_CURRENCIES[row.provider]),
        settings_json=dict(row.settings_json or {}),
    )


def serialize_provider_for_admin(settings: Settings, row: PaymentProviderConfig, pending_orders: int = 0) -> dict:
    secret = decrypt_secret(settings, row.encrypted_secret) if row.encrypted_secret else ""
    wh_secret = decrypt_secret(settings, row.encrypted_webhook_secret) if row.encrypted_webhook_secret else ""
    return {
        "provider": row.provider,
        "is_active": row.is_active,
        "mode": row.mode,
        "merchant_or_client_id": row.merchant_or_client_id,
        "has_secret": bool(secret),
        "masked_secret": _mask(secret),
        "has_webhook_secret": bool(wh_secret),
        "masked_webhook_secret": _mask(wh_secret),
        "supported_currencies": list(row.supported_currencies or DEFAULT_CURRENCIES[row.provider]),
        "last_validated_at": row.last_validated_at.isoformat() if row.last_validated_at else None,
        "last_validation_status": row.last_validation_status,
        "last_validation_message": row.last_validation_message,
        "pending_orders": pending_orders,
        "updated_at": row.updated_at.isoformat() if row.updated_at else None,
    }


async def validate_provider_row(settings: Settings, row: PaymentProviderConfig) -> ValidationResult:
    adapter = get_adapter(row.provider)
    creds = _credentials_from_row(settings, row)
    result = await adapter.validate_configuration(creds)
    row.last_validated_at = utcnow()
    row.last_validation_status = "valid" if result.valid else "invalid"
    row.last_validation_message = result.message[:300]
    if not result.valid:
        row.is_active = False
    return result


async def list_active_checkout_providers(db: AsyncSession) -> list[dict]:
    rows = (
        await db.scalars(
            select(PaymentProviderConfig).where(
                PaymentProviderConfig.is_active.is_(True),
                PaymentProviderConfig.last_validation_status == "valid",
            )
        )
    ).all()
    return [
        {
            "provider": r.provider,
            "mode": r.mode,
            "supported_currencies": list(r.supported_currencies or DEFAULT_CURRENCIES[r.provider]),
        }
        for r in rows
        if r.merchant_or_client_id and r.encrypted_secret and r.encrypted_webhook_secret
    ]


async def create_checkout_session(
    db: AsyncSession,
    settings: Settings,
    *,
    user: User,
    provider: str,
    order_kind: str,
    target_id: str,
    return_url: str,
    idempotency_key: str,
) -> dict:
    existing_order = await db.scalar(
        select(PaymentOrder).where(PaymentOrder.idempotency_key == idempotency_key)
    )
    if existing_order is not None:
        return {
            "order_id": str(existing_order.id),
            "provider": existing_order.provider,
            "status": existing_order.status,
            "amount_minor": existing_order.amount_minor,
            "currency": existing_order.currency,
            "checkout_url": existing_order.checkout_url,
            "client_payload": existing_order.metadata_json.get("client_payload") or {},
        }

    cfg = await db.scalar(select(PaymentProviderConfig).where(PaymentProviderConfig.provider == provider))
    if (
        cfg is None
        or not cfg.is_active
        or cfg.last_validation_status != "valid"
        or not cfg.merchant_or_client_id
        or not cfg.encrypted_secret
        or not cfg.encrypted_webhook_secret
    ):
        raise ApiError(400, "provider_unavailable", f"Payment provider '{provider}' is not active or configured.")

    now = utcnow()
    if order_kind == "credit_pack":
        try:
            pack_uuid = UUID(target_id)
        except ValueError as exc:
            raise ApiError(400, "invalid_pack_id", "Invalid credit pack ID.") from exc
        pack = await db.scalar(select(CreditPack).where(CreditPack.id == pack_uuid))
        if pack is None or not pack.is_active or pack.price_minor <= 0 or pack.credits <= 0:
            raise ApiError(404, "pack_unavailable", "Selected credit pack is unavailable.")
        if (pack.starts_at and pack.starts_at > now) or (pack.ends_at and pack.ends_at < now):
            raise ApiError(400, "pack_outside_window", "This credit pack is not currently available.")
        if pack.max_purchases_per_user is not None:
            completed_count = await db.scalar(
                select(func.count()).select_from(PaymentOrder).where(
                    PaymentOrder.user_id == user.id,
                    PaymentOrder.order_kind == "credit_pack",
                    PaymentOrder.target_id == str(pack.id),
                    PaymentOrder.status == "completed",
                )
            )
            if (completed_count or 0) >= pack.max_purchases_per_user:
                raise ApiError(409, "purchase_limit_reached", "You have reached the purchase limit for this pack.")
        amount_minor = pack.price_minor
        currency = pack.currency
        description = f"{pack.name} ({pack.credits + pack.bonus_credits} credits)"
        meta = {"credits": pack.credits, "bonus_credits": pack.bonus_credits, "pack_name": pack.name}
    elif order_kind == "subscription":
        plan = await db.scalar(select(SubscriptionPlan).where(SubscriptionPlan.code == target_id))
        if plan is None or not plan.is_active or plan.price_minor <= 0:
            raise ApiError(404, "plan_unavailable", "Selected subscription plan is unavailable.")
        amount_minor = plan.price_minor
        currency = plan.currency
        description = f"{plan.name} ({plan.billing_period_days} days)"
        meta = {"plan_code": plan.code, "plan_name": plan.name, "billing_period_days": plan.billing_period_days}
    else:
        raise ApiError(400, "invalid_order_kind", "Order kind must be credit_pack or subscription.")

    allowed_currencies = [c.upper() for c in (cfg.supported_currencies or DEFAULT_CURRENCIES[provider])]
    if currency.upper() not in allowed_currencies:
        raise ApiError(
            400,
            "unsupported_currency",
            f"{provider.title()} is not configured to accept {currency.upper()}.",
        )

    order = PaymentOrder(
        id=uuid4(),
        user_id=user.id,
        provider=provider,
        order_kind=order_kind,
        target_id=target_id,
        amount_minor=amount_minor,
        currency=currency.upper(),
        status="pending",
        metadata_json=meta,
        idempotency_key=idempotency_key,
        created_at=now,
        updated_at=now,
    )
    db.add(order)
    await db.flush()

    adapter = get_adapter(provider)
    creds = _credentials_from_row(settings, cfg)
    session = await adapter.create_order(
        creds,
        internal_order_id=str(order.id),
        amount_minor=amount_minor,
        currency=currency.upper(),
        description=description,
        customer_email=user.email,
        return_url=return_url,
    )
    order.provider_order_id = session.provider_order_id
    order.checkout_url = session.checkout_url
    order.metadata_json = {**meta, "client_payload": session.client_payload}
    order.updated_at = utcnow()
    await db.flush()

    return {
        "order_id": str(order.id),
        "provider": order.provider,
        "status": order.status,
        "amount_minor": order.amount_minor,
        "currency": order.currency,
        "checkout_url": order.checkout_url,
        "client_payload": session.client_payload,
    }


async def _activate_subscription_for_order(db: AsyncSession, order: PaymentOrder) -> None:
    plan = await db.scalar(select(SubscriptionPlan).where(SubscriptionPlan.code == order.target_id))
    if plan is None:
        return
    now = utcnow()
    sub = await db.scalar(
        select(MembershipSubscription).where(MembershipSubscription.user_id == order.user_id).with_for_update()
    )
    prev_allowance = await db.scalar(
        select(SubscriptionPeriodAllowance)
        .where(SubscriptionPeriodAllowance.user_id == order.user_id)
        .order_by(SubscriptionPeriodAllowance.period_end.desc())
    )

    rollover_chat = rollover_img = rollover_moments = 0
    if plan.rollover_enabled and prev_allowance is not None and sub and sub.status == "active":
        cap = max(0, plan.rollover_cap)
        rollover_chat = min(cap, max(0, prev_allowance.chat_messages_granted - prev_allowance.chat_messages_used))
        rollover_img = min(cap, max(0, prev_allowance.image_requests_granted - prev_allowance.image_requests_used))
        rollover_moments = min(cap, max(0, prev_allowance.moments_granted - prev_allowance.moments_used))

    before_code = sub.plan_code if sub else "free"
    period_start = now
    period_end = now + timedelta(days=plan.billing_period_days)
    if sub is None:
        sub = MembershipSubscription(
            user_id=order.user_id,
            plan_code=plan.code,
            status="active",
            payment_status="paid",
            current_period_start=period_start,
            current_period_end=period_end,
            cancel_at_period_end=False,
            updated_at=now,
        )
        db.add(sub)
    else:
        sub.plan_code = plan.code
        sub.status = "active"
        sub.payment_status = "paid"
        sub.current_period_start = period_start
        sub.current_period_end = period_end
        sub.cancel_at_period_end = False
        sub.updated_at = now

    db.add(
        SubscriptionPeriodAllowance(
            user_id=order.user_id,
            plan_code=plan.code,
            period_start=period_start,
            period_end=period_end,
            chat_messages_granted=plan.chat_messages_allowance + rollover_chat,
            chat_messages_used=0,
            image_requests_granted=plan.image_requests_allowance + rollover_img,
            image_requests_used=0,
            moments_granted=plan.moments_allowance + rollover_moments,
            moments_used=0,
            updated_at=now,
        )
    )
    db.add(
        MembershipEvent(
            owner_id=order.user_id,
            client_event_id=order.id,
            event_type="provider_checkout",
            from_plan=before_code,
            to_plan=plan.code,
            payment_status="paid",
            created_at=now,
        )
    )


async def _apply_verified_order_outcome(
    db: AsyncSession,
    order: PaymentOrder,
    event: Any,
    provider: str,
) -> dict | None:
    """Apply a verified provider outcome (paid/failed/cancelled/refunded/disputed) idempotently."""
    if event.provider_payment_id:
        order.provider_payment_id = event.provider_payment_id
    if event.fee_minor is not None:
        order.provider_fee_minor = event.fee_minor

    if event.outcome == "paid":
        if event.amount_minor is not None and event.amount_minor != order.amount_minor:
            order.status = "flagged_review"
            order.updated_at = utcnow()
            await db.flush()
            return {"status": "amount_mismatch_flagged", "order_id": str(order.id)}
        if event.currency and event.currency.upper() != order.currency.upper():
            order.status = "flagged_review"
            order.updated_at = utcnow()
            await db.flush()
            return {"status": "currency_mismatch_flagged", "order_id": str(order.id)}

        if order.status == "pending":
            order.status = "completed"
            order.updated_at = utcnow()
            if order.order_kind == "credit_pack":
                credits_total = int(order.metadata_json.get("credits", 0)) + int(
                    order.metadata_json.get("bonus_credits", 0)
                )
                if credits_total > 0:
                    await grant_purchased_credits(
                        db,
                        order.user_id,
                        credits=credits_total,
                        idempotency_key=f"order-grant:{order.id}",
                        related_id=str(order.id),
                        reason=f"Purchased {order.metadata_json.get('pack_name', 'Credit Pack')} via {provider.title()}",
                    )
            elif order.order_kind == "subscription":
                await _activate_subscription_for_order(db, order)
    elif event.outcome in {"failed", "cancelled"} and order.status == "pending":
        order.status = event.outcome
        order.updated_at = utcnow()
    elif event.outcome in {"refunded", "disputed"}:
        was_completed = order.status == "completed"
        order.status = "refunded" if event.outcome == "refunded" else "disputed"
        order.updated_at = utcnow()
        if was_completed and order.order_kind == "credit_pack":
            credits_total = int(order.metadata_json.get("credits", 0)) + int(
                order.metadata_json.get("bonus_credits", 0)
            )
            if credits_total > 0:
                flagged, _ = await reverse_credits_for_refund(
                    db,
                    order.user_id,
                    credits_to_reverse=credits_total,
                    idempotency_key=f"order-rev:{order.id}:{event.outcome}",
                    related_id=str(order.id),
                    reason=f"Order {event.outcome} via {provider.title()}",
                )
                if flagged:
                    order.status = "flagged_review"
        elif was_completed and order.order_kind == "subscription":
            sub = await db.scalar(
                select(MembershipSubscription).where(MembershipSubscription.user_id == order.user_id).with_for_update()
            )
            if sub:
                sub.status = "cancelled" if event.outcome == "refunded" else "past_due"
                sub.payment_status = event.outcome
                sub.updated_at = utcnow()

    await db.flush()
    return None


async def reconcile_pending_order(
    db: AsyncSession,
    settings: Settings,
    order: PaymentOrder,
) -> PaymentOrder:
    """Poll the provider API for a pending order and fulfill idempotently if already paid."""
    if order.status != "pending":
        return order
    adapter = get_adapter(order.provider)
    fetch_fn = getattr(adapter, "fetch_order_status", None)
    if fetch_fn is None:
        return order
    cfg = await db.scalar(select(PaymentProviderConfig).where(PaymentProviderConfig.provider == order.provider))
    if cfg is None:
        return order
    creds = _credentials_from_row(settings, cfg)
    event = await fetch_fn(creds, internal_order_id=str(order.id))
    if event is None or event.outcome == "ignored":
        return order
    locked_order = await db.scalar(
        select(PaymentOrder).where(PaymentOrder.id == order.id).with_for_update()
    )
    if locked_order is None or locked_order.status != "pending":
        return locked_order or order
    await _apply_verified_order_outcome(db, locked_order, event, order.provider)
    return locked_order


async def process_provider_webhook(
    db: AsyncSession,
    settings: Settings,
    *,
    provider: str,
    headers: dict[str, str],
    raw_body: bytes,
) -> dict:
    # Note: Do NOT require cfg.is_active == True for webhooks so pending orders complete even if provider was later disabled.
    cfg = await db.scalar(select(PaymentProviderConfig).where(PaymentProviderConfig.provider == provider))
    if cfg is None or not cfg.encrypted_webhook_secret:
        raise ApiError(400, "provider_not_configured", f"Webhook secret for '{provider}' is not configured.")

    adapter = get_adapter(provider)
    creds = _credentials_from_row(settings, cfg)
    event = await adapter.verify_and_parse_webhook(creds, headers={k.lower(): v for k, v in headers.items()}, raw_body=raw_body)

    # Idempotency check on provider event
    prior_event = await db.scalar(
        select(PaymentProviderEvent).where(
            PaymentProviderEvent.provider == provider,
            PaymentProviderEvent.provider_event_id == event.event_id,
        )
    )
    if prior_event is not None:
        return {"status": "duplicate_ignored", "event_id": event.event_id}

    # Locate server-created order
    order: PaymentOrder | None = None
    if event.order_id:
        try:
            order = await db.scalar(
                select(PaymentOrder).where(PaymentOrder.id == UUID(event.order_id)).with_for_update()
            )
        except ValueError:
            order = None
    if order is None and event.provider_order_id:
        order = await db.scalar(
            select(PaymentOrder)
            .where(
                PaymentOrder.provider == provider,
                PaymentOrder.provider_order_id == event.provider_order_id,
            )
            .with_for_update()
        )

    db.add(
        PaymentProviderEvent(
            provider=provider,
            provider_event_id=event.event_id,
            order_id=order.id if order else None,
            event_type=event.event_type,
            status=event.outcome,
            payload_summary=event.summary,
            created_at=utcnow(),
        )
    )

    if order is None:
        await db.flush()
        return {"status": "order_not_found", "event_id": event.event_id}

    early_return = await _apply_verified_order_outcome(db, order, event, provider)
    if early_return is not None:
        return early_return
    return {"status": "processed", "order_id": str(order.id), "order_status": order.status}
