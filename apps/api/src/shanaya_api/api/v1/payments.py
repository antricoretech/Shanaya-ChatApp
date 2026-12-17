"""User payment checkout, order status, and provider webhook endpoints."""
from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy import select

from shanaya_api.auth.rate_limit import enforce_limit
from shanaya_api.auth.sessions import authenticated, lock_identity, mutation
from shanaya_api.core.errors import ApiError
from shanaya_api.db.models import PaymentOrder
from shanaya_api.payments.service import (
    create_checkout_session,
    list_active_checkout_providers,
    process_provider_webhook,
)

router = APIRouter(prefix="/payments", tags=["Payments and Checkout"])


class CheckoutRequest(BaseModel):
    provider: str = Field(pattern="^(razorpay|paypal|cashfree)$")
    order_kind: str = Field(pattern="^(credit_pack|subscription)$")
    target_id: str = Field(min_length=1, max_length=120)
    return_url: str = Field(min_length=1, max_length=400)
    idempotency_key: str = Field(min_length=8, max_length=120)


@router.get("/providers")
async def active_providers(request: Request):
    async with request.app.state.resources.sessions() as db:
        return {"providers": await list_active_checkout_providers(db)}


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
                    "created_at": o.created_at.isoformat(),
                }
                for o in rows
            ]
        }


@router.get("/orders/{order_id}")
async def get_my_order(order_id: UUID, request: Request, identity=Depends(authenticated)):
    async with request.app.state.resources.sessions() as db:
        order = await db.scalar(
            select(PaymentOrder).where(PaymentOrder.id == order_id, PaymentOrder.user_id == identity.user_id)
        )
        if order is None:
            raise ApiError(404, "order_not_found", "Payment order not found.")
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
