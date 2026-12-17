"""Admin credit pricing, packs, content packs, subscription plans, user ledger, and payment providers."""
from __future__ import annotations

from datetime import datetime
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select

from shanaya_api.auth.admin_security import AdminIdentity, log_admin_action, require_admin
from shanaya_api.core.errors import ApiError
from shanaya_api.credits.service import admin_adjust_credits, get_credit_pricing, get_wallet_summary
from shanaya_api.db.models import (
    AppRuntimeSetting,
    ContentPack,
    ContentPackItem,
    CreditLedger,
    CreditPack,
    MembershipSubscription,
    PaymentOrder,
    PaymentProviderConfig,
    SubscriptionPlan,
    User,
    utcnow,
)
from shanaya_api.payments.service import (
    DEFAULT_CURRENCIES,
    ensure_provider_rows,
    serialize_provider_for_admin,
    validate_provider_row,
)
from shanaya_api.runtime_settings import encrypt_secret

router = APIRouter()


class PricingUpdateInput(BaseModel):
    signup_bonus_credits: int = Field(default=100, ge=0, le=100_000)
    free_message_allowance: int = Field(ge=0, le=10000)
    chat_message_cost: int = Field(ge=0, le=1000)
    image_request_cost: int = Field(ge=0, le=5000)


class CreditPackInput(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    description: str = Field(default="", max_length=400)
    credits: int = Field(gt=0, le=1_000_000)
    bonus_credits: int = Field(default=0, ge=0, le=1_000_000)
    price_minor: int = Field(gt=0, le=100_000_000)
    currency: str = Field(default="INR", min_length=3, max_length=8)
    sort_order: int = Field(default=0, ge=0, le=10000)
    is_active: bool = False
    starts_at: datetime | None = None
    ends_at: datetime | None = None
    max_purchases_per_user: int | None = Field(default=None, ge=1, le=1000)


class ContentPackInput(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=500)
    credit_price: int = Field(ge=0, le=100_000)
    required_plan: str = Field(default="Free", pattern="^(Free|Premium|Premium Plus)$")
    is_active: bool = True
    sort_order: int = Field(default=0, ge=0, le=10000)
    media_ids: list[UUID] = Field(default_factory=list)


class SubscriptionPlanInput(BaseModel):
    code: str = Field(min_length=2, max_length=40, pattern="^[a-z0-9_]+$")
    name: str = Field(min_length=1, max_length=100)
    description: str = Field(default="", max_length=500)
    price_minor: int = Field(ge=0, le=100_000_000)
    currency: str = Field(default="INR", min_length=3, max_length=8)
    billing_period_days: int = Field(default=30, ge=1, le=365)
    chat_messages_allowance: int = Field(default=0, ge=0, le=100_000)
    image_requests_allowance: int = Field(default=0, ge=0, le=10_000)
    moments_allowance: int = Field(default=0, ge=0, le=10_000)
    exclusive_content_access: bool = False
    included_collections: list[str] = Field(default_factory=list)
    rollover_enabled: bool = False
    rollover_cap: int = Field(default=0, ge=0, le=100_000)
    is_active: bool = False
    sort_order: int = Field(default=0, ge=0, le=1000)


class UserCreditAdjustInput(BaseModel):
    delta: int = Field(ge=-100_000, le=100_000)
    reason: str = Field(min_length=3, max_length=300)


class ProviderUpdateInput(BaseModel):
    is_active: bool = False
    mode: str = Field(default="test", pattern="^(test|live)$")
    merchant_or_client_id: str = Field(default="", max_length=180)
    secret: str | None = Field(default=None, max_length=500)
    webhook_secret: str | None = Field(default=None, max_length=500)
    supported_currencies: list[str] = Field(default_factory=list)
    confirm_disable_with_pending: bool = False


class OrderResolveInput(BaseModel):
    status: str = Field(pattern="^(completed|refunded|failed|cancelled)$")
    note: str = Field(min_length=3, max_length=300)


@router.get("/credits/pricing")
async def get_admin_pricing(request: Request, admin: AdminIdentity = Depends(require_admin("membership:read"))):
    async with request.app.state.resources.sessions() as db:
        p = await get_credit_pricing(db)
        return {
            "signup_bonus_credits": p.signup_bonus_credits,
            "free_message_allowance": p.free_message_allowance,
            "chat_message_cost": p.chat_message_cost,
            "image_request_cost": p.image_request_cost,
        }


@router.put("/credits/pricing")
async def update_admin_pricing(
    body: PricingUpdateInput,
    request: Request,
    admin: AdminIdentity = Depends(require_admin("super_admin")),
):
    now = utcnow()
    updates = {
        "signup_bonus_credits": body.signup_bonus_credits,
        "free_message_allowance": body.free_message_allowance,
        "chat_message_cost": body.chat_message_cost,
        "image_request_cost": body.image_request_cost,
    }
    async with request.app.state.resources.sessions() as db, db.begin():
        for key, val in updates.items():
            row = await db.get(AppRuntimeSetting, key)
            if row is None:
                db.add(
                    AppRuntimeSetting(
                        key=key,
                        category="billing",
                        value_json={"value": val},
                        is_secret=False,
                        updated_at=now,
                        updated_by_admin_id=admin.admin_id,
                    )
                )
            else:
                row.value_json = {"value": val}
                row.updated_at = now
                row.updated_by_admin_id = admin.admin_id
        await log_admin_action(db, admin, "credit_pricing_update", "credit_pricing", "global", updates, request)
    return updates


@router.get("/credits/packs")
async def admin_list_packs(request: Request, admin: AdminIdentity = Depends(require_admin("membership:read"))):
    async with request.app.state.resources.sessions() as db:
        rows = (await db.scalars(select(CreditPack).order_by(CreditPack.sort_order, CreditPack.created_at.desc()))).all()
        return [
            {
                "id": str(p.id),
                "name": p.name,
                "description": p.description,
                "credits": p.credits,
                "bonus_credits": p.bonus_credits,
                "price_minor": p.price_minor,
                "currency": p.currency,
                "sort_order": p.sort_order,
                "is_active": p.is_active,
                "starts_at": p.starts_at.isoformat() if p.starts_at else None,
                "ends_at": p.ends_at.isoformat() if p.ends_at else None,
                "max_purchases_per_user": p.max_purchases_per_user,
            }
            for p in rows
        ]


@router.post("/credits/packs", status_code=201)
async def admin_create_pack(
    body: CreditPackInput,
    request: Request,
    admin: AdminIdentity = Depends(require_admin("super_admin")),
):
    now = utcnow()
    pack = CreditPack(
        id=uuid4(),
        name=body.name.strip(),
        description=body.description.strip(),
        credits=body.credits,
        bonus_credits=body.bonus_credits,
        price_minor=body.price_minor,
        currency=body.currency.upper(),
        sort_order=body.sort_order,
        is_active=body.is_active,
        starts_at=body.starts_at,
        ends_at=body.ends_at,
        max_purchases_per_user=body.max_purchases_per_user,
        created_at=now,
        updated_at=now,
    )
    async with request.app.state.resources.sessions() as db, db.begin():
        db.add(pack)
        await log_admin_action(db, admin, "credit_pack_create", "credit_pack", str(pack.id), {"name": pack.name}, request)
    return {"id": str(pack.id), "name": pack.name, "is_active": pack.is_active}


@router.patch("/credits/packs/{pack_id}")
async def admin_update_pack(
    pack_id: UUID,
    body: CreditPackInput,
    request: Request,
    admin: AdminIdentity = Depends(require_admin("super_admin")),
):
    async with request.app.state.resources.sessions() as db, db.begin():
        pack = await db.scalar(select(CreditPack).where(CreditPack.id == pack_id))
        if not pack:
            raise ApiError(404, "pack_not_found", "Credit pack not found.")
        pack.name = body.name.strip()
        pack.description = body.description.strip()
        pack.credits = body.credits
        pack.bonus_credits = body.bonus_credits
        pack.price_minor = body.price_minor
        pack.currency = body.currency.upper()
        pack.sort_order = body.sort_order
        pack.is_active = body.is_active
        pack.starts_at = body.starts_at
        pack.ends_at = body.ends_at
        pack.max_purchases_per_user = body.max_purchases_per_user
        pack.updated_at = utcnow()
        await log_admin_action(db, admin, "credit_pack_update", "credit_pack", str(pack_id), {"name": pack.name, "is_active": pack.is_active}, request)
    return {"status": "updated", "id": str(pack_id)}


@router.delete("/credits/packs/{pack_id}")
async def admin_delete_pack(
    pack_id: UUID,
    request: Request,
    admin: AdminIdentity = Depends(require_admin("super_admin")),
):
    async with request.app.state.resources.sessions() as db, db.begin():
        pack = await db.scalar(select(CreditPack).where(CreditPack.id == pack_id))
        if not pack:
            raise ApiError(404, "pack_not_found", "Credit pack not found.")
        await db.delete(pack)
        await log_admin_action(db, admin, "credit_pack_delete", "credit_pack", str(pack_id), {}, request)
    return {"status": "deleted", "id": str(pack_id)}


@router.get("/credits/content-packs")
async def admin_list_content_packs(request: Request, admin: AdminIdentity = Depends(require_admin("moments:read"))):
    async with request.app.state.resources.sessions() as db:
        packs = (await db.scalars(select(ContentPack).order_by(ContentPack.sort_order, ContentPack.created_at.desc()))).all()
        items = (await db.execute(select(ContentPackItem.pack_id, ContentPackItem.media_id))).all()
        by_pack: dict[UUID, list[str]] = {}
        for pid, mid in items:
            by_pack.setdefault(pid, []).append(str(mid))
        return [
            {
                "id": str(p.id),
                "title": p.title,
                "description": p.description,
                "credit_price": p.credit_price,
                "required_plan": p.required_plan,
                "is_active": p.is_active,
                "sort_order": p.sort_order,
                "media_ids": by_pack.get(p.id, []),
            }
            for p in packs
        ]


@router.post("/credits/content-packs", status_code=201)
async def admin_create_content_pack(
    body: ContentPackInput,
    request: Request,
    admin: AdminIdentity = Depends(require_admin("moments:write")),
):
    now = utcnow()
    pack = ContentPack(
        id=uuid4(),
        title=body.title.strip(),
        description=body.description.strip(),
        credit_price=body.credit_price,
        required_plan=body.required_plan,
        is_active=body.is_active,
        sort_order=body.sort_order,
        created_at=now,
        updated_at=now,
    )
    async with request.app.state.resources.sessions() as db, db.begin():
        db.add(pack)
        await db.flush()
        for mid in set(body.media_ids):
            db.add(ContentPackItem(id=uuid4(), pack_id=pack.id, media_id=mid))
        await log_admin_action(db, admin, "content_pack_create", "content_pack", str(pack.id), {"title": pack.title}, request)
    return {"id": str(pack.id), "title": pack.title}


@router.patch("/credits/content-packs/{pack_id}")
async def admin_update_content_pack(
    pack_id: UUID,
    body: ContentPackInput,
    request: Request,
    admin: AdminIdentity = Depends(require_admin("moments:write")),
):
    async with request.app.state.resources.sessions() as db, db.begin():
        pack = await db.scalar(select(ContentPack).where(ContentPack.id == pack_id))
        if not pack:
            raise ApiError(404, "pack_not_found", "Content pack not found.")
        pack.title = body.title.strip()
        pack.description = body.description.strip()
        pack.credit_price = body.credit_price
        pack.required_plan = body.required_plan
        pack.is_active = body.is_active
        pack.sort_order = body.sort_order
        pack.updated_at = utcnow()
        await db.execute(delete(ContentPackItem).where(ContentPackItem.pack_id == pack_id))
        for mid in set(body.media_ids):
            db.add(ContentPackItem(id=uuid4(), pack_id=pack_id, media_id=mid))
        await log_admin_action(db, admin, "content_pack_update", "content_pack", str(pack_id), {"title": pack.title}, request)
    return {"status": "updated", "id": str(pack_id)}


@router.delete("/credits/content-packs/{pack_id}")
async def admin_delete_content_pack(
    pack_id: UUID,
    request: Request,
    admin: AdminIdentity = Depends(require_admin("moments:write")),
):
    async with request.app.state.resources.sessions() as db, db.begin():
        pack = await db.scalar(select(ContentPack).where(ContentPack.id == pack_id))
        if not pack:
            raise ApiError(404, "pack_not_found", "Content pack not found.")
        await db.delete(pack)
        await log_admin_action(db, admin, "content_pack_delete", "content_pack", str(pack_id), {}, request)
    return {"status": "deleted", "id": str(pack_id)}


@router.get("/credits/plans")
async def admin_list_sub_plans(request: Request, admin: AdminIdentity = Depends(require_admin("membership:read"))):
    async with request.app.state.resources.sessions() as db:
        rows = (await db.scalars(select(SubscriptionPlan).order_by(SubscriptionPlan.sort_order, SubscriptionPlan.price_minor))).all()
        return [
            {
                "code": p.code,
                "name": p.name,
                "description": p.description,
                "price_minor": p.price_minor,
                "currency": p.currency,
                "billing_period_days": p.billing_period_days,
                "chat_messages_allowance": p.chat_messages_allowance,
                "image_requests_allowance": p.image_requests_allowance,
                "moments_allowance": p.moments_allowance,
                "exclusive_content_access": p.exclusive_content_access,
                "included_collections": list(p.included_collections or []),
                "rollover_enabled": p.rollover_enabled,
                "rollover_cap": p.rollover_cap,
                "is_active": p.is_active,
                "sort_order": p.sort_order,
            }
            for p in rows
        ]


@router.post("/credits/plans", status_code=201)
async def admin_upsert_sub_plan(
    body: SubscriptionPlanInput,
    request: Request,
    admin: AdminIdentity = Depends(require_admin("super_admin")),
):
    if body.is_active and body.price_minor <= 0:
        raise ApiError(400, "plan_incomplete", "Cannot activate a subscription plan without a positive price.")
    now = utcnow()
    async with request.app.state.resources.sessions() as db, db.begin():
        plan = await db.get(SubscriptionPlan, body.code)
        if plan is None:
            plan = SubscriptionPlan(
                code=body.code,
                name=body.name.strip(),
                description=body.description.strip(),
                price_minor=body.price_minor,
                currency=body.currency.upper(),
                billing_period_days=body.billing_period_days,
                chat_messages_allowance=body.chat_messages_allowance,
                image_requests_allowance=body.image_requests_allowance,
                moments_allowance=body.moments_allowance,
                exclusive_content_access=body.exclusive_content_access,
                included_collections=body.included_collections,
                rollover_enabled=body.rollover_enabled,
                rollover_cap=body.rollover_cap,
                is_active=body.is_active,
                sort_order=body.sort_order,
                created_at=now,
                updated_at=now,
            )
            db.add(plan)
        else:
            plan.name = body.name.strip()
            plan.description = body.description.strip()
            plan.price_minor = body.price_minor
            plan.currency = body.currency.upper()
            plan.billing_period_days = body.billing_period_days
            plan.chat_messages_allowance = body.chat_messages_allowance
            plan.image_requests_allowance = body.image_requests_allowance
            plan.moments_allowance = body.moments_allowance
            plan.exclusive_content_access = body.exclusive_content_access
            plan.included_collections = body.included_collections
            plan.rollover_enabled = body.rollover_enabled
            plan.rollover_cap = body.rollover_cap
            plan.is_active = body.is_active
            plan.sort_order = body.sort_order
            plan.updated_at = now
        await log_admin_action(db, admin, "subscription_plan_save", "subscription_plan", body.code, {"price_minor": body.price_minor, "is_active": body.is_active}, request)
    return {"status": "saved", "code": body.code}


@router.get("/credits/subscriptions")
async def admin_list_user_subscriptions(request: Request, admin: AdminIdentity = Depends(require_admin("membership:read"))):
    async with request.app.state.resources.sessions() as db:
        rows = (
            await db.execute(
                select(MembershipSubscription, User.email, User.display_name)
                .join(User, User.id == MembershipSubscription.user_id)
                .order_by(MembershipSubscription.updated_at.desc())
                .limit(100)
            )
        ).all()
        return [
            {
                "user_id": str(sub.user_id),
                "email": email,
                "display_name": display_name,
                "plan_code": sub.plan_code,
                "status": sub.status,
                "payment_status": sub.payment_status,
                "current_period_start": sub.current_period_start.isoformat(),
                "current_period_end": sub.current_period_end.isoformat(),
                "cancel_at_period_end": sub.cancel_at_period_end,
            }
            for sub, email, display_name in rows
        ]


@router.get("/credits/users/{user_id}")
async def admin_user_wallet_detail(
    user_id: UUID,
    request: Request,
    admin: AdminIdentity = Depends(require_admin("users:read")),
):
    async with request.app.state.resources.sessions() as db:
        user = await db.get(User, user_id)
        if not user:
            raise ApiError(404, "user_not_found", "User not found.")
        summary = await get_wallet_summary(db, user_id)
        ledger = (
            await db.scalars(
                select(CreditLedger)
                .where(CreditLedger.user_id == user_id)
                .order_by(CreditLedger.created_at.desc())
                .limit(100)
            )
        ).all()
        return {
            "user": {"id": str(user.id), "email": user.email, "display_name": user.display_name},
            "wallet": summary,
            "ledger": [
                {
                    "id": str(l.id),
                    "action_type": l.action_type,
                    "source": l.source,
                    "amount": l.amount,
                    "resulting_balance": l.resulting_balance,
                    "status": l.status,
                    "reason": l.reason,
                    "actor_admin_id": str(l.actor_admin_id) if l.actor_admin_id else None,
                    "created_at": l.created_at.isoformat(),
                }
                for l in ledger
            ],
        }


@router.post("/credits/users/{user_id}/adjust")
async def admin_user_credit_adjust(
    user_id: UUID,
    body: UserCreditAdjustInput,
    request: Request,
    admin: AdminIdentity = Depends(require_admin("super_admin")),
):
    async with request.app.state.resources.sessions() as db, db.begin():
        user = await db.get(User, user_id)
        if not user:
            raise ApiError(404, "user_not_found", "User not found.")
        wallet = await admin_adjust_credits(
            db,
            user_id,
            delta=body.delta,
            reason=body.reason,
            actor_admin_id=admin.admin_id,
        )
        await log_admin_action(
            db,
            admin,
            "credit_manual_adjust",
            "credit_wallet",
            str(user_id),
            {"delta": body.delta, "resulting_balance": wallet.balance, "reason": body.reason.strip()},
            request,
        )
        return {"user_id": str(user_id), "balance": wallet.balance}


@router.get("/payments/providers")
async def admin_list_providers(request: Request, admin: AdminIdentity = Depends(require_admin("settings:read"))):
    async with request.app.state.resources.sessions() as db, db.begin():
        rows = await ensure_provider_rows(db)
        out = []
        for name in ("razorpay", "paypal", "cashfree"):
            pending = await db.scalar(
                select(func.count()).select_from(PaymentOrder).where(
                    PaymentOrder.provider == name,
                    PaymentOrder.status == "pending",
                )
            )
            out.append(serialize_provider_for_admin(request.app.state.settings, rows[name], pending or 0))
        return {"providers": out}


@router.put("/payments/providers/{provider}")
async def admin_update_provider(
    provider: str,
    body: ProviderUpdateInput,
    request: Request,
    admin: AdminIdentity = Depends(require_admin("super_admin")),
):
    if provider not in {"razorpay", "paypal", "cashfree"}:
        raise ApiError(400, "unsupported_provider", "Unsupported payment provider.")
    async with request.app.state.resources.sessions() as db, db.begin():
        rows = await ensure_provider_rows(db)
        row = rows[provider]

        pending_count = (
            await db.scalar(
                select(func.count()).select_from(PaymentOrder).where(
                    PaymentOrder.provider == provider,
                    PaymentOrder.status == "pending",
                )
            )
        ) or 0
        if row.is_active and not body.is_active and pending_count > 0 and not body.confirm_disable_with_pending:
            raise ApiError(
                409,
                "pending_orders_confirm_required",
                f"{provider.title()} has {pending_count} pending order(s). Confirm disable to stop new checkouts (webhooks will remain active).",
            )

        row.mode = body.mode
        row.merchant_or_client_id = body.merchant_or_client_id.strip()
        if body.secret and body.secret.strip():
            row.encrypted_secret = encrypt_secret(request.app.state.settings, body.secret.strip())
        if body.webhook_secret and body.webhook_secret.strip():
            row.encrypted_webhook_secret = encrypt_secret(request.app.state.settings, body.webhook_secret.strip())
        row.supported_currencies = [c.upper() for c in (body.supported_currencies or DEFAULT_CURRENCIES[provider])]
        row.updated_at = utcnow()
        row.updated_by_admin_id = admin.admin_id

        if body.is_active:
            if not row.merchant_or_client_id or not row.encrypted_secret or not row.encrypted_webhook_secret:
                raise ApiError(
                    400,
                    "provider_incomplete",
                    f"Cannot activate {provider.title()} until Merchant/Client ID, Secret, and Webhook Secret are saved.",
                )
            if row.last_validation_status != "valid":
                val = await validate_provider_row(request.app.state.settings, row)
                if not val.valid:
                    raise ApiError(400, "provider_validation_failed", val.message)
        row.is_active = body.is_active

        await log_admin_action(
            db,
            admin,
            "payment_provider_update",
            "payment_provider",
            provider,
            {"mode": row.mode, "is_active": row.is_active, "currencies": row.supported_currencies},
            request,
        )
        return serialize_provider_for_admin(request.app.state.settings, row, pending_count)


@router.post("/payments/providers/{provider}/test")
async def admin_test_provider(
    provider: str,
    request: Request,
    admin: AdminIdentity = Depends(require_admin("super_admin")),
):
    if provider not in {"razorpay", "paypal", "cashfree"}:
        raise ApiError(400, "unsupported_provider", "Unsupported payment provider.")
    async with request.app.state.resources.sessions() as db, db.begin():
        rows = await ensure_provider_rows(db)
        row = rows[provider]
        result = await validate_provider_row(request.app.state.settings, row)
        await log_admin_action(
            db,
            admin,
            "payment_provider_test",
            "payment_provider",
            provider,
            {"valid": result.valid, "message": result.message},
            request,
        )
        return {
            "provider": provider,
            "valid": result.valid,
            "message": result.message,
            "provider_state": serialize_provider_for_admin(request.app.state.settings, row),
        }


@router.get("/payments/orders")
async def admin_list_orders(
    request: Request,
    status: str | None = Query(default=None),
    admin: AdminIdentity = Depends(require_admin("membership:read")),
):
    async with request.app.state.resources.sessions() as db:
        q = (
            select(PaymentOrder, User.email)
            .join(User, User.id == PaymentOrder.user_id)
            .order_by(PaymentOrder.created_at.desc())
            .limit(100)
        )
        if status:
            q = q.where(PaymentOrder.status == status)
        rows = (await db.execute(q)).all()
        return {
            "items": [
                {
                    "id": str(o.id),
                    "user_id": str(o.user_id),
                    "email": email,
                    "provider": o.provider,
                    "order_kind": o.order_kind,
                    "target_id": o.target_id,
                    "amount_minor": o.amount_minor,
                    "currency": o.currency,
                    "status": o.status,
                    "provider_order_id": o.provider_order_id,
                    "provider_payment_id": o.provider_payment_id,
                    "provider_fee_minor": o.provider_fee_minor,
                    "created_at": o.created_at.isoformat(),
                }
                for o, email in rows
            ]
        }


@router.post("/payments/orders/{order_id}/resolve")
async def admin_resolve_order(
    order_id: UUID,
    body: OrderResolveInput,
    request: Request,
    admin: AdminIdentity = Depends(require_admin("super_admin")),
):
    async with request.app.state.resources.sessions() as db, db.begin():
        order = await db.scalar(select(PaymentOrder).where(PaymentOrder.id == order_id).with_for_update())
        if not order:
            raise ApiError(404, "order_not_found", "Payment order not found.")
        prev_status = order.status
        order.status = body.status
        order.updated_at = utcnow()
        await log_admin_action(
            db,
            admin,
            "payment_order_resolve",
            "payment_order",
            str(order_id),
            {"from_status": prev_status, "to_status": body.status, "note": body.note},
            request,
        )
        return {"status": "resolved", "order_id": str(order_id), "order_status": order.status}
