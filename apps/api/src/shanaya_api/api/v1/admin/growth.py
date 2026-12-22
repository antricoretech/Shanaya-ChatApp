"""Admin endpoints for Referral configuration, review queue, and Festival Promo campaigns."""
from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from shanaya_api.auth.admin_security import AdminIdentity, log_admin_action, require_admin
from shanaya_api.core.errors import ApiError
from shanaya_api.db.models import PromoCampaign, Referral, User, utcnow
from shanaya_api.growth.service import (
    get_referral_config,
    process_referral_on_email_verified,
    process_referral_on_first_chat,
    save_referral_config,
)

router = APIRouter(prefix="/growth", tags=["admin-growth"])


class ReferralConfigUpdateInput(BaseModel):
    enabled: bool | None = None
    inviter_credits: int | None = Field(default=None, ge=0, le=5000)
    invitee_credits: int | None = Field(default=None, ge=0, le=5000)
    milestone_every: int | None = Field(default=None, ge=1, le=100)
    milestone_bonus_credits: int | None = Field(default=None, ge=0, le=10000)
    monthly_cap: int | None = Field(default=None, ge=0, le=500)
    streak_daily_credits: int | None = Field(default=None, ge=0, le=500)
    streak_day7_bonus: int | None = Field(default=None, ge=0, le=2000)


class ReferralReviewInput(BaseModel):
    decision: str = Field(..., pattern="^(approve|reject)$")
    reason: str | None = Field(default=None, max_length=240)


class CampaignUpsertInput(BaseModel):
    code: str = Field(..., min_length=2, max_length=40)
    title: str = Field(..., min_length=2, max_length=120)
    festival_tag: str | None = Field(default=None, max_length=40)
    campaign_type: str = Field(default="claim_credits", pattern="^(claim_credits|topup_bonus)$")
    bonus_credits: int = Field(default=50, ge=0, le=50000)
    bonus_percent: int = Field(default=0, ge=0, le=500)
    audience: str = Field(default="all", pattern="^(all|new_signups|free|paid)$")
    starts_at: datetime | None = None
    expires_at: datetime | None = None
    max_redemptions: int | None = Field(default=None, ge=1)
    per_user_limit: int = Field(default=1, ge=1, le=20)
    is_active: bool = True


@router.get("/config")
async def get_admin_growth_config(
    request: Request,
    admin: AdminIdentity = Depends(require_admin("dashboard:read")),
):
    async with request.app.state.resources.sessions() as db:
        return await get_referral_config(db)


@router.put("/config")
async def update_admin_growth_config(
    body: ReferralConfigUpdateInput,
    request: Request,
    admin: AdminIdentity = Depends(require_admin("super_admin")),
):
    updates = body.model_dump(exclude_none=True)
    async with request.app.state.resources.sessions() as db:
        async with db.begin():
            cfg = await save_referral_config(db, updates, admin.admin_id)
            await log_admin_action(
                db,
                admin=admin,
                action="growth_config.updated",
                resource_type="app_runtime_settings",
                resource_id="referral_config",
                details=updates,
                request=request,
            )
    return cfg


@router.get("/referrals")
async def list_admin_referrals(
    request: Request,
    status: str | None = None,
    admin: AdminIdentity = Depends(require_admin("dashboard:read")),
):
    async with request.app.state.resources.sessions() as db:
        stmt = select(Referral).order_by(Referral.created_at.desc()).limit(100)
        if status:
            stmt = stmt.where(Referral.status == status)
        rows = (await db.scalars(stmt)).all()

        all_user_ids = {r.referrer_id for r in rows} | {r.referred_user_id for r in rows}
        users_map: dict[UUID, User] = {}
        if all_user_ids:
            u_rows = (await db.scalars(select(User).where(User.id.in_(all_user_ids)))).all()
            users_map = {u.id: u for u in u_rows}

        counts_rows = (
            await db.execute(select(Referral.status, func.count(Referral.id)).group_by(Referral.status))
        ).all()
        counts = {s: int(c) for s, c in counts_rows}
        total_paid = int(
            (
                await db.scalar(
                    select(
                        func.coalesce(
                            func.sum(
                                Referral.inviter_credits
                                + Referral.invitee_credits
                                + Referral.milestone_bonus_credits
                            ),
                            0,
                        )
                    )
                )
            )
            or 0
        )

    return {
        "summary": {
            "total": sum(counts.values()),
            "pending_verification": counts.get("pending_verification", 0),
            "verified_awaiting_chat": counts.get("verified_awaiting_chat", 0),
            "rewarded": counts.get("rewarded", 0),
            "held_for_review": counts.get("held_for_review", 0),
            "rejected": counts.get("rejected", 0),
            "total_credits_paid": total_paid,
        },
        "items": [
            {
                "id": str(r.id),
                "referral_code": r.referral_code,
                "status": r.status,
                "hold_reason": r.hold_reason,
                "referrer_email": users_map[r.referrer_id].email if r.referrer_id in users_map else "",
                "referred_email": users_map[r.referred_user_id].email if r.referred_user_id in users_map else "",
                "inviter_credits": r.inviter_credits,
                "invitee_credits": r.invitee_credits,
                "milestone_bonus_credits": r.milestone_bonus_credits,
                "created_at": r.created_at.isoformat(),
                "verified_at": r.verified_at.isoformat() if r.verified_at else None,
                "rewarded_at": r.rewarded_at.isoformat() if r.rewarded_at else None,
            }
            for r in rows
        ],
    }


@router.post("/referrals/{referral_id}/review")
async def review_held_referral(
    referral_id: UUID,
    body: ReferralReviewInput,
    request: Request,
    admin: AdminIdentity = Depends(require_admin("users:write")),
):
    async with request.app.state.resources.sessions() as db:
        async with db.begin():
            ref = await db.get(Referral, referral_id)
            if ref is None:
                raise ApiError(404, "referral_not_found", "Referral record not found.")

            if body.decision == "reject":
                ref.status = "rejected"
                ref.hold_reason = body.reason or "Rejected by admin"
            else:
                ref.status = "pending_verification"
                ref.hold_reason = None
                referred_user = await db.get(User, ref.referred_user_id)
                if referred_user and referred_user.email_verified_at is not None:
                    await process_referral_on_email_verified(db, referred_user)
                    if referred_user.status == "active":
                        await process_referral_on_first_chat(db, referred_user)

            await log_admin_action(
                db,
                admin=admin,
                action=f"referral.{body.decision}",
                resource_type="referral",
                resource_id=str(referral_id),
                details={"reason": body.reason},
                request=request,
            )
            return {"id": str(ref.id), "status": ref.status}


@router.get("/campaigns")
async def list_campaigns(
    request: Request,
    admin: AdminIdentity = Depends(require_admin("dashboard:read")),
):
    async with request.app.state.resources.sessions() as db:
        rows = (await db.scalars(select(PromoCampaign).order_by(PromoCampaign.created_at.desc()))).all()
    return [
        {
            "id": str(c.id),
            "code": c.code,
            "title": c.title,
            "festival_tag": c.festival_tag,
            "campaign_type": c.campaign_type,
            "bonus_credits": c.bonus_credits,
            "bonus_percent": c.bonus_percent,
            "audience": c.audience,
            "starts_at": c.starts_at.isoformat() if c.starts_at else None,
            "expires_at": c.expires_at.isoformat() if c.expires_at else None,
            "max_redemptions": c.max_redemptions,
            "redemptions_count": c.redemptions_count,
            "per_user_limit": c.per_user_limit,
            "is_active": c.is_active,
            "created_at": c.created_at.isoformat(),
        }
        for c in rows
    ]


@router.post("/campaigns", status_code=201)
async def create_campaign(
    body: CampaignUpsertInput,
    request: Request,
    admin: AdminIdentity = Depends(require_admin("super_admin")),
):
    normalized_code = body.code.strip().upper()
    async with request.app.state.resources.sessions() as db:
        async with db.begin():
            existing = await db.scalar(select(PromoCampaign).where(PromoCampaign.code == normalized_code))
            if existing is not None:
                raise ApiError(409, "campaign_exists", f"Campaign code '{normalized_code}' already exists.")
            camp = PromoCampaign(
                code=normalized_code,
                title=body.title.strip(),
                festival_tag=body.festival_tag.strip() if body.festival_tag else None,
                campaign_type=body.campaign_type,
                bonus_credits=body.bonus_credits,
                bonus_percent=body.bonus_percent,
                audience=body.audience,
                starts_at=body.starts_at,
                expires_at=body.expires_at,
                max_redemptions=body.max_redemptions,
                per_user_limit=body.per_user_limit,
                is_active=body.is_active,
                created_at=utcnow(),
            )
            db.add(camp)
            await db.flush()
            await log_admin_action(
                db,
                admin=admin,
                action="promo_campaign.created",
                resource_type="promo_campaign",
                resource_id=str(camp.id),
                details={"code": camp.code},
                request=request,
            )
            return {"id": str(camp.id), "code": camp.code}


@router.patch("/campaigns/{campaign_id}")
async def update_campaign(
    campaign_id: UUID,
    body: CampaignUpsertInput,
    request: Request,
    admin: AdminIdentity = Depends(require_admin("super_admin")),
):
    async with request.app.state.resources.sessions() as db:
        async with db.begin():
            camp = await db.get(PromoCampaign, campaign_id)
            if camp is None:
                raise ApiError(404, "campaign_not_found", "Campaign not found.")
            camp.code = body.code.strip().upper()
            camp.title = body.title.strip()
            camp.festival_tag = body.festival_tag.strip() if body.festival_tag else None
            camp.campaign_type = body.campaign_type
            camp.bonus_credits = body.bonus_credits
            camp.bonus_percent = body.bonus_percent
            camp.audience = body.audience
            camp.starts_at = body.starts_at
            camp.expires_at = body.expires_at
            camp.max_redemptions = body.max_redemptions
            camp.per_user_limit = body.per_user_limit
            camp.is_active = body.is_active
            await log_admin_action(
                db,
                admin=admin,
                action="promo_campaign.updated",
                resource_type="promo_campaign",
                resource_id=str(camp.id),
                details={"code": camp.code, "is_active": camp.is_active},
                request=request,
            )
            return {"id": str(camp.id), "code": camp.code, "is_active": camp.is_active}


@router.delete("/campaigns/{campaign_id}")
async def delete_campaign(
    campaign_id: UUID,
    request: Request,
    admin: AdminIdentity = Depends(require_admin("super_admin")),
):
    async with request.app.state.resources.sessions() as db:
        async with db.begin():
            camp = await db.get(PromoCampaign, campaign_id)
            if camp is None:
                raise ApiError(404, "campaign_not_found", "Campaign not found.")
            code = camp.code
            await db.delete(camp)
            await log_admin_action(
                db,
                admin=admin,
                action="promo_campaign.deleted",
                resource_type="promo_campaign",
                resource_id=str(campaign_id),
                details={"code": code},
                request=request,
            )
            return {"deleted": True}
