"""User credits wallet, active packs, transaction ledger, and content pack unlocks."""
from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select

from shanaya_api.auth.sessions import authenticated, lock_identity, mutation
from shanaya_api.core.errors import ApiError
from shanaya_api.credits.service import (
    get_wallet_summary,
    unlock_content_pack_with_credits,
)
from shanaya_api.db.models import (
    ContentPack,
    ContentPackItem,
    ContentPackUnlock,
    CreditLedger,
    CreditPack,
    SubscriptionPlan,
    utcnow,
)
from shanaya_api.monetization.policy import (
    check_or_grant_resource_access,
    get_promo_granted_resource_ids,
)

router = APIRouter(prefix="/credits", tags=["Credits and Wallet"])


@router.get("/summary")
async def credit_summary(request: Request, identity=Depends(authenticated)):
    async with request.app.state.resources.sessions() as db:
        return await get_wallet_summary(db, identity.user_id)


@router.get("/packs")
async def list_active_credit_packs(request: Request):
    now = utcnow()
    async with request.app.state.resources.sessions() as db:
        rows = (
            await db.scalars(
                select(CreditPack)
                .where(CreditPack.is_active.is_(True), CreditPack.price_minor > 0, CreditPack.credits > 0)
                .order_by(CreditPack.sort_order, CreditPack.credits)
            )
        ).all()
        visible = [
            {
                "id": str(p.id),
                "name": p.name,
                "description": p.description,
                "credits": p.credits,
                "bonus_credits": p.bonus_credits,
                "total_credits": p.credits + p.bonus_credits,
                "price_minor": p.price_minor,
                "currency": p.currency,
            }
            for p in rows
            if (p.starts_at is None or p.starts_at <= now) and (p.ends_at is None or p.ends_at >= now)
        ]
        return {"items": visible}


@router.get("/transactions")
async def list_credit_transactions(request: Request, identity=Depends(authenticated)):
    async with request.app.state.resources.sessions() as db:
        rows = (
            await db.scalars(
                select(CreditLedger)
                .where(CreditLedger.user_id == identity.user_id)
                .order_by(CreditLedger.created_at.desc())
                .limit(100)
            )
        ).all()
        return {
            "items": [
                {
                    "id": str(r.id),
                    "action_type": r.action_type,
                    "source": r.source,
                    "amount": r.amount,
                    "resulting_balance": r.resulting_balance,
                    "status": r.status,
                    "related_type": r.related_type,
                    "related_id": r.related_id,
                    "reason": r.reason,
                    "created_at": r.created_at.isoformat(),
                }
                for r in rows
            ]
        }


@router.get("/content-packs")
async def list_content_packs(request: Request, identity=Depends(authenticated)):
    async with request.app.state.resources.sessions() as db:
        packs = (
            await db.scalars(
                select(ContentPack)
                .where(ContentPack.is_active.is_(True))
                .order_by(ContentPack.sort_order, ContentPack.created_at.desc())
            )
        ).all()
        unlocked_ids = set(
            (await db.scalars(select(ContentPackUnlock.pack_id).where(ContentPackUnlock.owner_id == identity.user_id))).all()
        )
        unlim_packs, promo_pack_ids = await get_promo_granted_resource_ids(db, identity.user_id, feature_key="content_packs")
        items_by_pack: dict[UUID, list[str]] = {}
        if packs:
            pack_items = (
                await db.execute(
                    select(ContentPackItem.pack_id, ContentPackItem.media_id).where(
                        ContentPackItem.pack_id.in_([p.id for p in packs])
                    )
                )
            ).all()
            for pid, mid in pack_items:
                items_by_pack.setdefault(pid, []).append(str(mid))

        return {
            "items": [
                {
                    "id": str(p.id),
                    "title": p.title,
                    "description": p.description,
                    "credit_price": p.credit_price,
                    "required_plan": p.required_plan,
                    "media_ids": items_by_pack.get(p.id, []),
                    "is_unlocked": (p.id in unlocked_ids) or unlim_packs or (p.id in promo_pack_ids),
                    "promotional_access": unlim_packs or (p.id in promo_pack_ids),
                }
                for p in packs
            ]
        }


@router.post("/content-packs/{pack_id}/unlock", status_code=201)
async def unlock_content_pack(pack_id: UUID, request: Request, identity=Depends(mutation)):
    async with request.app.state.resources.sessions() as db, db.begin():
        await lock_identity(db, identity, request.app.state.settings)
        pack = await db.scalar(
            select(ContentPack).where(ContentPack.id == pack_id, ContentPack.is_active.is_(True))
        )
        if pack is None:
            raise ApiError(404, "pack_not_found", "Content pack not found.")
        promo_ok, decision = await check_or_grant_resource_access(
            db,
            identity.user_id,
            feature_key="content_packs",
            resource_id=pack.id,
            consume_if_needed=True,
        )
        if promo_ok:
            return {
                "pack_id": str(pack.id),
                "unlocked": True,
                "unlock_source": f"promotional_{decision.access_mode}",
                "credits_spent": 0,
            }
        unlock = await unlock_content_pack_with_credits(db, identity.user_id, pack)
        return {
            "pack_id": str(pack.id),
            "unlocked": True,
            "unlock_source": unlock.unlock_source,
            "credits_spent": unlock.credits_spent,
        }


@router.get("/subscription-plans")
async def list_configured_subscription_plans(request: Request):
    async with request.app.state.resources.sessions() as db:
        rows = (
            await db.scalars(
                select(SubscriptionPlan)
                .where(SubscriptionPlan.is_active.is_(True), SubscriptionPlan.price_minor > 0)
                .order_by(SubscriptionPlan.sort_order, SubscriptionPlan.price_minor)
            )
        ).all()
        return {
            "items": [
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
                }
                for p in rows
            ]
        }
