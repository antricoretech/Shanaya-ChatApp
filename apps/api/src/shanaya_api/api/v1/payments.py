"""User payment checkout, order status, and provider webhook endpoints."""
from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy import select

from shanaya_api.auth.rate_limit import enforce_limit
from shanaya_api.auth.sessions import authenticated, lock_identity, mutation
from shanaya_api.core.errors import ApiError
from shanaya_api.db.models import CreditPack, PaymentOrder, SubscriptionPlan, utcnow
from shanaya_api.payments.service import (
    create_checkout_session,
    list_active_checkout_providers,
    process_provider_webhook,
    reconcile_pending_order,
)

router = APIRouter(prefix="/payments", tags=["Payments and Checkout"])


class CheckoutRequest(BaseModel):
    provider: str = Field(pattern="^(razorpay|paypal|cashfree)$")
    order_kind: str = Field(pattern="^(credit_pack|subscription)$")
    target_id: str = Field(min_length=1, max_length=120)
    return_url: str = Field(min_length=1, max_length=400)
    idempotency_key: str = Field(min_length=8, max_length=120)


class CheckoutQuoteRequest(BaseModel):
    order_kind: str = Field(pattern="^(credit_pack|subscription)$")
    target_id: str = Field(min_length=1, max_length=120)


class CheckoutQuoteOutput(BaseModel):
    order_kind: str
    target_id: str
    title: str
    description: str
    benefits: list[str]
    base_amount_minor: int
    tax_amount_minor: int
    fee_amount_minor: int
    final_amount_minor: int
    currency: str
    billing_interval: str
    renewal_terms: str
    refund_summary: str
    available_providers: list[dict]


@router.get("/providers")
async def active_providers(request: Request):
    async with request.app.state.resources.sessions() as db:
        return {"providers": await list_active_checkout_providers(db)}


@router.post("/quote", response_model=CheckoutQuoteOutput)
async def get_checkout_quote(
    body: CheckoutQuoteRequest,
    request: Request,
    identity=Depends(authenticated),
):
    """Return server-verified pricing, benefits, and terms before creating a payment order."""
    now = utcnow()
    async with request.app.state.resources.sessions() as db:
        providers = await list_active_checkout_providers(db)
        if body.order_kind == "credit_pack":
            try:
                pack_id = UUID(body.target_id)
            except ValueError:
                raise ApiError(404, "credit_pack_not_found", "Credit pack not found.")
            pack = await db.scalar(select(CreditPack).where(CreditPack.id == pack_id, CreditPack.is_active.is_(True)))
            if pack is None or (pack.starts_at and pack.starts_at > now) or (pack.ends_at and pack.ends_at < now):
                raise ApiError(404, "credit_pack_unavailable", "Selected credit pack is not currently available.")
            total_credits = int(pack.credits) + int(pack.bonus_credits)
            benefits = [
                f"{pack.credits} base credits",
                *( [f"+{pack.bonus_credits} bonus credits"] if pack.bonus_credits > 0 else [] ),
                f"{total_credits} total non-expiring credits",
            ]
            return CheckoutQuoteOutput(
                order_kind="credit_pack",
                target_id=str(pack.id),
                title=pack.name,
                description=pack.description or "Non-expiring Shanaya credit pack.",
                benefits=benefits,
                base_amount_minor=int(pack.price_minor),
                tax_amount_minor=0,
                fee_amount_minor=0,
                final_amount_minor=int(pack.price_minor),
                currency=pack.currency,
                billing_interval="one_time",
                renewal_terms="One-time purchase. Purchased credits do not expire.",
                refund_summary="Digital credits are non-refundable once granted; failed or duplicate charges are reconciled per our Refund & Cancellation Policy.",
                available_providers=providers,
            )

        plan = await db.scalar(
            select(SubscriptionPlan).where(SubscriptionPlan.code == body.target_id, SubscriptionPlan.is_active.is_(True))
        )
        if plan is None or plan.price_minor <= 0:
            raise ApiError(404, "subscription_plan_unavailable", "Selected subscription plan is not available for checkout.")
        benefits = [
            f"{plan.chat_messages_allowance} chat messages per period",
            f"{plan.image_requests_allowance} image requests per period",
            f"{plan.moments_allowance} Moments unlocks per period",
            *(["Exclusive content access included"] if plan.exclusive_content_access else []),
        ]
        return CheckoutQuoteOutput(
            order_kind="subscription",
            target_id=plan.code,
            title=plan.name,
            description=plan.description or f"{plan.name} membership plan.",
            benefits=benefits,
            base_amount_minor=int(plan.price_minor),
            tax_amount_minor=0,
            fee_amount_minor=0,
            final_amount_minor=int(plan.price_minor),
            currency=plan.currency,
            billing_interval=f"{plan.billing_period_days} days",
            renewal_terms=f"Access valid for {plan.billing_period_days} days per billing cycle. Cancel anytime before the next cycle.",
            refund_summary="Membership charges are non-refundable once the billing period begins, except for duplicate or failed transactions.",
            available_providers=providers,
        )


@router.post("/checkout", status_code=201)
async def initiate_checkout(
    body: CheckoutRequest,
    request: Request,
    identity=Depends(mutation),
):
    await enforce_limit(request, "checkout", str(identity.user_id), limit=10, window=60)
    async with request.app.state.resources.sessions() as db, db.begin():
        user, _ = await lock_identity(db, identity, request.app.state.settings)
        return await create_checkout_session(
            db,
            request.app.state.settings,
            user=user,
            provider=body.provider,
            order_kind=body.order_kind,
            target_id=body.target_id,
            return_url=body.return_url,
            idempotency_key=body.idempotency_key,
        )


@router.get("/orders")
async def list_my_orders(request: Request, identity=Depends(authenticated)):
    async with request.app.state.resources.sessions() as db:
        rows = (
            await db.scalars(
                select(PaymentOrder)
                .where(PaymentOrder.user_id == identity.user_id)
                .order_by(PaymentOrder.created_at.desc())
                .limit(50)
            )
        ).all()
        return {
            "items": [
                {
                    "id": str(o.id),
                    "provider": o.provider,
                    "order_kind": o.order_kind,
                    "target_id": o.target_id,
                    "amount_minor": o.amount_minor,
                    "currency": o.currency,
                    "status": o.status,
                    "provider_order_id": o.provider_order_id,
                    "provider_payment_id": o.provider_payment_id,
                    "created_at": o.created_at.isoformat(),
                }
                for o in rows
            ]
        }


@router.get("/orders/{order_id}")
async def get_my_order(order_id: UUID, request: Request, identity=Depends(authenticated)):
    async with request.app.state.resources.sessions() as db, db.begin():
        order = await db.scalar(
            select(PaymentOrder).where(PaymentOrder.id == order_id, PaymentOrder.user_id == identity.user_id)
        )
        if order is None:
            raise ApiError(404, "order_not_found", "Payment order not found.")
        if order.status == "pending":
            order = await reconcile_pending_order(db, request.app.state.settings, order)
        return {
            "id": str(order.id),
            "provider": order.provider,
            "order_kind": order.order_kind,
            "target_id": order.target_id,
            "amount_minor": order.amount_minor,
            "currency": order.currency,
            "status": order.status,
            "created_at": order.created_at.isoformat(),
            "updated_at": order.updated_at.isoformat(),
        }


@router.post("/webhooks/{provider}")
async def provider_webhook(provider: str, request: Request):
    raw_body = await request.body()
    headers = {k.lower(): v for k, v in request.headers.items()}
    async with request.app.state.resources.sessions() as db, db.begin():
        return await process_provider_webhook(
            db,
            request.app.state.settings,
            provider=provider,
            headers=headers,
            raw_body=raw_body,
        )
