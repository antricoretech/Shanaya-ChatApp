"""Consumer referral, festival campaign, leaderboard, and daily check-in endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from shanaya_api.auth.sessions import authenticated, current_identity, mutation
from shanaya_api.core.errors import ApiError
from shanaya_api.db.models import Referral, User
from shanaya_api.growth.service import (
    ensure_user_referral_code,
    get_active_campaigns_for_user,
    get_ambassador_tier,
    get_checkin_status,
    get_ist_window,
    get_referral_config,
    get_referral_leaderboard,
    mask_display_name,
    perform_daily_checkin,
    redeem_promo_code,
)

router = APIRouter(tags=["Growth, Referrals and Promos"])


class PromoRedeemInput(BaseModel):
    code: str = Field(..., min_length=2, max_length=40)


@router.get("/referrals/invite/{code}")
async def preview_referral_invite(code: str, request: Request):
    normalized = (code or "").strip().upper()
    async with request.app.state.resources.sessions() as db:
        cfg = await get_referral_config(db)
        referrer = await db.scalar(select(User).where(User.referral_code == normalized))
        if referrer is None or not cfg.get("enabled", True):
            return {"valid": False, "inviter_name": None, "invitee_credits": 0}
        return {
            "valid": True,
            "code": normalized,
            "inviter_name": mask_display_name(referrer.display_name),
            "invitee_credits": int(cfg.get("invitee_credits", 50)),
        }


@router.get("/referrals/me")
async def my_referrals(request: Request, identity=Depends(authenticated)):
    async with request.app.state.resources.sessions() as db:
        async with db.begin():
            user = await db.scalar(select(User).where(User.id == identity.user_id))
            if user is None:
                raise ApiError(404, "user_not_found", "User account not found.")
            code = await ensure_user_referral_code(db, user)

        cfg = await get_referral_config(db)
        rows = (
            await db.scalars(
                select(Referral)
                .where(Referral.referrer_id == identity.user_id)
                .order_by(Referral.created_at.desc())
                .limit(50)
            )
        ).all()

        referred_ids = [r.referred_user_id for r in rows]
        users_map: dict = {}
        if referred_ids:
            u_rows = (await db.scalars(select(User).where(User.id.in_(referred_ids)))).all()
            users_map = {u.id: u for u in u_rows}

        month_start_utc, _, _ = get_ist_window("month")
        rewarded_total = sum(1 for r in rows if r.status == "rewarded")
        monthly_rewarded = sum(
            1 for r in rows if r.status == "rewarded" and r.rewarded_at and r.rewarded_at >= month_start_utc
        )
        total_credits_earned = sum((r.inviter_credits + r.milestone_bonus_credits) for r in rows)
        milestone_every = max(1, int(cfg.get("milestone_every", 5)))
        milestone_progress = rewarded_total % milestone_every

        friends = []
        for r in rows:
            u = users_map.get(r.referred_user_id)
            friends.append({
                "id": str(r.id),
                "display_name": mask_display_name(u.display_name if u else "Friend"),
                "status": r.status,
                "inviter_credits": r.inviter_credits,
                "milestone_bonus_credits": r.milestone_bonus_credits,
                "created_at": r.created_at.isoformat(),
                "verified_at": r.verified_at.isoformat() if r.verified_at else None,
                "rewarded_at": r.rewarded_at.isoformat() if r.rewarded_at else None,
            })

    return {
        "referral_code": code,
        "ambassador_tier": get_ambassador_tier(rewarded_total),
        "config": cfg,
        "stats": {
            "total_invited": len(rows),
            "pending_verification": sum(1 for r in rows if r.status == "pending_verification"),
            "verified_awaiting_chat": sum(1 for r in rows if r.status == "verified_awaiting_chat"),
            "rewarded": rewarded_total,
            "held_for_review": sum(1 for r in rows if r.status == "held_for_review"),
            "monthly_rewarded": monthly_rewarded,
            "total_credits_earned": total_credits_earned,
            "milestone_progress": milestone_progress,
            "milestone_target": milestone_every,
        },
        "friends": friends,
    }


@router.get("/referrals/leaderboard")
async def referral_leaderboard(
    request: Request,
    period: str = Query(default="week", pattern="^(week|month)$"),
    identity=Depends(current_identity),
):
    async with request.app.state.resources.sessions() as db:
        return await get_referral_leaderboard(
            db,
            period=period,
            current_user_id=identity.user_id if identity else None,
        )


@router.get("/promos/active")
async def active_promos(request: Request, identity=Depends(current_identity)):
    async with request.app.state.resources.sessions() as db:
        user = None
        if identity is not None:
            user = await db.scalar(select(User).where(User.id == identity.user_id))
        campaigns = await get_active_campaigns_for_user(db, user)
    return {"campaigns": campaigns}


@router.post("/promos/redeem")
async def redeem_promo(
    body: PromoRedeemInput,
    request: Request,
    identity=Depends(mutation),
):
    async with request.app.state.resources.sessions() as db:
        async with db.begin():
            user = await db.scalar(select(User).where(User.id == identity.user_id))
            if user is None:
                raise ApiError(404, "user_not_found", "User account not found.")
            return await redeem_promo_code(db, user, body.code)


@router.get("/checkins/status")
async def checkin_status(request: Request, identity=Depends(authenticated)):
    async with request.app.state.resources.sessions() as db:
        return await get_checkin_status(db, identity.user_id)


@router.post("/checkins/claim")
async def checkin_claim(request: Request, identity=Depends(mutation)):
    async with request.app.state.resources.sessions() as db:
        async with db.begin():
            user = await db.scalar(select(User).where(User.id == identity.user_id))
            if user is None:
                raise ApiError(404, "user_not_found", "User account not found.")
            return await perform_daily_checkin(db, user)
