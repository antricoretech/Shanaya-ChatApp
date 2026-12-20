"""Referral engine, festival promo campaigns, IST leaderboards, and daily check-in streaks."""
from __future__ import annotations

import secrets
import string
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from shanaya_api.core.errors import ApiError
from shanaya_api.credits.service import _record_ledger, ensure_wallet
from shanaya_api.db.models import (
    AppRuntimeSetting,
    CreditWallet,
    DailyCheckin,
    MembershipSubscription,
    PromoCampaign,
    PromoRedemption,
    Referral,
    User,
    utcnow,
)

IST = timezone(timedelta(hours=5, minutes=30))
REFERRAL_CONFIG_KEY = "referral_config"

DEFAULT_REFERRAL_CONFIG: dict[str, Any] = {
    "enabled": True,
    "inviter_credits": 50,
    "invitee_credits": 50,
    "milestone_every": 5,
    "milestone_bonus_credits": 100,
    "monthly_cap": 20,
    "streak_daily_credits": 5,
    "streak_day7_bonus": 25,
}


def now_ist() -> datetime:
    return utcnow().astimezone(IST)


def get_ist_window(period: str) -> tuple[datetime, datetime, str]:
    """Return (start_utc, resets_at_utc, label) for 'week' or 'month' in IST."""
    cur_ist = now_ist()
    if period == "month":
        start_ist = cur_ist.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        if cur_ist.month == 12:
            next_ist = start_ist.replace(year=cur_ist.year + 1, month=1)
        else:
            next_ist = start_ist.replace(month=cur_ist.month + 1)
        label = cur_ist.strftime("%B %Y")
    else:
        days_since_monday = cur_ist.weekday()
        start_ist = (cur_ist - timedelta(days=days_since_monday)).replace(
            hour=0, minute=0, second=0, microsecond=0
        )
        next_ist = start_ist + timedelta(days=7)
        label = "This Week"
    return start_ist.astimezone(timezone.utc), next_ist.astimezone(timezone.utc), label


def mask_display_name(name: str | None) -> str:
    raw = (name or "Friend").strip()
    if not raw:
        return "Friend"
    parts = raw.split()
    if len(parts) == 1:
        if len(parts[0]) <= 2:
            return parts[0]
        return f"{parts[0][:1].upper()}{parts[0][1:]}"
    return f"{parts[0]} {parts[-1][0].upper()}."


def get_ambassador_tier(qualified_count: int) -> dict[str, Any]:
    if qualified_count >= 15:
        return {"code": "muse", "label": "Shanaya's Muse", "min_referrals": 15}
    if qualified_count >= 5:
        return {"code": "confidant", "label": "Confidant", "min_referrals": 5}
    if qualified_count >= 1:
        return {"code": "inner_circle", "label": "Inner Circle", "min_referrals": 1}
    return {"code": "explorer", "label": "Explorer", "min_referrals": 0}


async def get_referral_config(db: AsyncSession) -> dict[str, Any]:
    row = await db.get(AppRuntimeSetting, REFERRAL_CONFIG_KEY)
    stored = row.value_json if row and isinstance(row.value_json, dict) else {}
    merged = dict(DEFAULT_REFERRAL_CONFIG)
    for k, default_v in DEFAULT_REFERRAL_CONFIG.items():
        if k in stored:
            if isinstance(default_v, bool):
                merged[k] = bool(stored[k])
            else:
                try:
                    merged[k] = max(0, int(stored[k]))
                except (TypeError, ValueError):
                    merged[k] = default_v
    return merged


async def save_referral_config(db: AsyncSession, updates: dict[str, Any], admin_id: UUID) -> dict[str, Any]:
    current = await get_referral_config(db)
    for k, default_v in DEFAULT_REFERRAL_CONFIG.items():
        if k in updates:
            if isinstance(default_v, bool):
                current[k] = bool(updates[k])
            else:
                current[k] = max(0, int(updates[k]))
    row = await db.get(AppRuntimeSetting, REFERRAL_CONFIG_KEY)
    if row is None:
        row = AppRuntimeSetting(key=REFERRAL_CONFIG_KEY, category="growth", is_secret=False)
        db.add(row)
    row.value_json = current
    row.updated_at = utcnow()
    row.updated_by_admin_id = admin_id
    await db.flush()
    return current


async def ensure_user_referral_code(db: AsyncSession, user: User) -> str:
    if user.referral_code:
        return user.referral_code
    prefix = "".join(ch for ch in (user.display_name or "SHN").upper() if ch.isalnum())[:4] or "SHN"
    alphabet = string.ascii_uppercase + string.digits
    for _ in range(10):
        suffix = "".join(secrets.choice(alphabet) for _ in range(4))
        candidate = f"{prefix}-{suffix}"
        exists = await db.scalar(select(User.id).where(User.referral_code == candidate))
        if exists is None:
            user.referral_code = candidate
            await db.flush()
            return candidate
    fallback = f"SHN-{secrets.token_hex(3).upper()}"
    user.referral_code = fallback
    await db.flush()
    return fallback


async def attach_referral_on_signup(db: AsyncSession, new_user: User, ref_code: str | None) -> Referral | None:
    code = (ref_code or "").strip().upper()
    if not code:
        return None
    cfg = await get_referral_config(db)
    if not cfg.get("enabled", True):
        return None

    referrer = await db.scalar(select(User).where(User.referral_code == code))
    if referrer is None or referrer.id == new_user.id:
        return None

    existing = await db.scalar(select(Referral).where(Referral.referred_user_id == new_user.id))
    if existing is not None:
        return existing

    # Anti-abuse check: hold if device/IP/canonical email matches referrer or new_user is bonus_frozen
    hold_reason: str | None = None
    if new_user.bonus_frozen:
        hold_reason = "New account bonus frozen by anti-abuse check"
    elif new_user.signup_device_hash and referrer.signup_device_hash and new_user.signup_device_hash == referrer.signup_device_hash:
        hold_reason = "Same device fingerprint as referrer"
    elif new_user.canonical_email and referrer.canonical_email and new_user.canonical_email == referrer.canonical_email:
        hold_reason = "Canonical email matches referrer"

    new_user.referred_by_id = referrer.id
    ref = Referral(
        referrer_id=referrer.id,
        referred_user_id=new_user.id,
        referral_code=code,
        status="held_for_review" if hold_reason else "pending_verification",
        hold_reason=hold_reason,
    )
    db.add(ref)
    await db.flush()
    return ref


async def process_referral_on_email_verified(db: AsyncSession, user: User) -> Referral | None:
    ref = await db.scalar(select(Referral).where(Referral.referred_user_id == user.id))
    if ref is None or ref.status != "pending_verification":
        return ref

    cfg = await get_referral_config(db)
    ref.verified_at = utcnow()
    ref.status = "verified_awaiting_chat"

    invitee_amt = int(cfg.get("invitee_credits", 50))
    if invitee_amt > 0 and not user.bonus_frozen:
        idem = f"ref-invitee:{ref.id}"
        existing = await db.scalar(select(CreditWallet).where(CreditWallet.user_id == user.id))
        wallet = await ensure_wallet(db, user.id, lock=True)
        wallet.balance += invitee_amt
        wallet.updated_at = utcnow()
        _record_ledger(
            db,
            user_id=user.id,
            action_type="subscription_grant",
            source="admin",
            amount=invitee_amt,
            resulting_balance=wallet.balance,
            status="completed",
            idempotency_key=idem,
            related_type="referral_invitee",
            related_id=str(ref.id),
            reason=f"Referral welcome bonus (+{invitee_amt} credits via {ref.referral_code})",
        )
        ref.invitee_credits = invitee_amt
        _ = existing
    await db.flush()
    return ref


async def process_referral_on_first_chat(db: AsyncSession, user: User) -> Referral | None:
    ref = await db.scalar(select(Referral).where(Referral.referred_user_id == user.id))
    if ref is None or ref.status != "verified_awaiting_chat":
        return ref

    cfg = await get_referral_config(db)
    referrer = await db.scalar(select(User).where(User.id == ref.referrer_id))
    if referrer is None:
        return ref

    if referrer.bonus_frozen or user.bonus_frozen:
        ref.status = "held_for_review"
        ref.hold_reason = "Bonus frozen on referrer or referred account"
        await db.flush()
        return ref

    month_start_utc, _, _ = get_ist_window("month")
    monthly_count = (
        await db.scalar(
            select(func.count(Referral.id)).where(
                Referral.referrer_id == referrer.id,
                Referral.status == "rewarded",
                Referral.rewarded_at >= month_start_utc,
            )
        )
    ) or 0
    monthly_cap = int(cfg.get("monthly_cap", 20))
    if monthly_cap > 0 and monthly_count >= monthly_cap:
        ref.status = "rewarded"
        ref.rewarded_at = utcnow()
        ref.hold_reason = f"Monthly cap ({monthly_cap}) reached; 0 credits granted"
        await db.flush()
        return ref

    inviter_amt = int(cfg.get("inviter_credits", 50))
    ref.status = "rewarded"
    ref.rewarded_at = utcnow()

    if inviter_amt > 0:
        wallet = await ensure_wallet(db, referrer.id, lock=True)
        wallet.balance += inviter_amt
        wallet.updated_at = utcnow()
        _record_ledger(
            db,
            user_id=referrer.id,
            action_type="subscription_grant",
            source="admin",
            amount=inviter_amt,
            resulting_balance=wallet.balance,
            status="completed",
            idempotency_key=f"ref-inviter:{ref.id}",
            related_type="referral_inviter",
            related_id=str(ref.id),
            reason=f"Referral reward for inviting {mask_display_name(user.display_name)}",
        )
        ref.inviter_credits = inviter_amt

    # Check milestone bonus
    total_rewarded = (
        await db.scalar(
            select(func.count(Referral.id)).where(
                Referral.referrer_id == referrer.id,
                Referral.status == "rewarded",
            )
        )
    ) or 0
    milestone_every = int(cfg.get("milestone_every", 5))
    milestone_bonus = int(cfg.get("milestone_bonus_credits", 100))
    if milestone_every > 0 and milestone_bonus > 0 and total_rewarded > 0 and (total_rewarded % milestone_every == 0):
        wallet = await ensure_wallet(db, referrer.id, lock=True)
        wallet.balance += milestone_bonus
        wallet.updated_at = utcnow()
        _record_ledger(
            db,
            user_id=referrer.id,
            action_type="subscription_grant",
            source="admin",
            amount=milestone_bonus,
            resulting_balance=wallet.balance,
            status="completed",
            idempotency_key=f"ref-milestone:{ref.id}",
            related_type="referral_milestone",
            related_id=str(ref.id),
            reason=f"Referral milestone bonus ({total_rewarded} qualified referrals)",
        )
        ref.milestone_bonus_credits = milestone_bonus

    await db.flush()
    return ref


async def get_referral_leaderboard(
    db: AsyncSession,
    period: str = "week",
    current_user_id: UUID | None = None,
    limit: int = 10,
) -> dict[str, Any]:
    start_utc, resets_utc, label = get_ist_window(period)
    rows = (
        await db.execute(
            select(
                Referral.referrer_id,
                func.count(Referral.id).label("referrals_count"),
                func.coalesce(func.sum(Referral.inviter_credits + Referral.milestone_bonus_credits), 0).label("credits_earned"),
            )
            .where(Referral.status == "rewarded", Referral.rewarded_at >= start_utc)
            .group_by(Referral.referrer_id)
            .order_by(
                func.coalesce(func.sum(Referral.inviter_credits + Referral.milestone_bonus_credits), 0).desc(),
                func.count(Referral.id).desc(),
            )
        )
    ).all()

    user_ids = [r.referrer_id for r in rows[:limit]]
    users_map: dict[UUID, User] = {}
    if user_ids:
        u_rows = (await db.scalars(select(User).where(User.id.in_(user_ids)))).all()
        users_map = {u.id: u for u in u_rows}

    entries = []
    my_rank = None
    my_referrals = 0
    my_credits = 0
    for idx, r in enumerate(rows, start=1):
        if current_user_id and r.referrer_id == current_user_id:
            my_rank = idx
            my_referrals = int(r.referrals_count)
            my_credits = int(r.credits_earned)
        if idx <= limit:
            u = users_map.get(r.referrer_id)
            entries.append({
                "rank": idx,
                "display_name": mask_display_name(u.display_name if u else "Friend"),
                "referrals_count": int(r.referrals_count),
                "credits_earned": int(r.credits_earned),
                "tier": get_ambassador_tier(int(r.referrals_count)),
                "is_me": bool(current_user_id and r.referrer_id == current_user_id),
            })

    return {
        "period": "month" if period == "month" else "week",
        "period_label": label,
        "resets_at": resets_utc.isoformat(),
        "entries": entries,
        "my_rank": my_rank,
        "my_referrals": my_referrals,
        "my_credits": my_credits,
    }


async def _user_matches_audience(db: AsyncSession, user: User, audience: str) -> bool:
    if audience == "all":
        return True
    if audience == "new_signups":
        return (utcnow() - user.created_at) <= timedelta(days=7)
    sub = await db.scalar(
        select(MembershipSubscription).where(
            MembershipSubscription.user_id == user.id,
            MembershipSubscription.status == "active",
        )
    )
    is_paid = sub is not None and sub.plan_code in ("premium", "premium_plus")
    if audience == "paid":
        return is_paid
    if audience == "free":
        return not is_paid
    return True


async def get_active_campaigns_for_user(db: AsyncSession, user: User | None) -> list[dict[str, Any]]:
    now = utcnow()
    rows = (
        await db.scalars(
            select(PromoCampaign)
            .where(PromoCampaign.is_active == True)  # noqa: E712
            .order_by(PromoCampaign.created_at.desc())
        )
    ).all()

    results = []
    for c in rows:
        if c.starts_at and now < c.starts_at:
            continue
        if c.expires_at and now > c.expires_at:
            continue
        if c.max_redemptions is not None and c.redemptions_count >= c.max_redemptions:
            continue
        already_redeemed = 0
        if user is not None:
            if not await _user_matches_audience(db, user, c.audience):
                continue
            already_redeemed = (
                await db.scalar(
                    select(func.count(PromoRedemption.id)).where(
                        PromoRedemption.campaign_id == c.id,
                        PromoRedemption.user_id == user.id,
                    )
                )
            ) or 0
            if already_redeemed >= c.per_user_limit:
                continue
        results.append({
            "id": str(c.id),
            "code": c.code,
            "title": c.title,
            "festival_tag": c.festival_tag,
            "campaign_type": c.campaign_type,
            "bonus_credits": c.bonus_credits,
            "bonus_percent": c.bonus_percent,
            "audience": c.audience,
            "expires_at": c.expires_at.isoformat() if c.expires_at else None,
        })
    return results


async def redeem_promo_code(db: AsyncSession, user: User, raw_code: str) -> dict[str, Any]:
    code = (raw_code or "").strip().upper()
    if not code:
        raise ApiError(400, "invalid_code", "Please enter a promo or festival code.")

    campaign = await db.scalar(select(PromoCampaign).where(PromoCampaign.code == code).with_for_update())
    if campaign is None or not campaign.is_active:
        raise ApiError(404, "promo_not_found", "This promo code is invalid or no longer active.")

    now = utcnow()
    if campaign.starts_at and now < campaign.starts_at:
        raise ApiError(400, "promo_not_started", "This festival campaign has not started yet.")
    if campaign.expires_at and now > campaign.expires_at:
        raise ApiError(400, "promo_expired", "This festival code has expired.")
    if campaign.max_redemptions is not None and campaign.redemptions_count >= campaign.max_redemptions:
        raise ApiError(400, "promo_exhausted", "This campaign has reached its maximum redemptions.")
    if not await _user_matches_audience(db, user, campaign.audience):
        raise ApiError(403, "promo_audience_mismatch", "This offer is not eligible for your account tier.")
    if user.bonus_frozen:
        raise ApiError(403, "bonus_frozen", "Promotional credit claims are paused for this account.")

    user_count = (
        await db.scalar(
            select(func.count(PromoRedemption.id)).where(
                PromoRedemption.campaign_id == campaign.id,
                PromoRedemption.user_id == user.id,
            )
        )
    ) or 0
    if user_count >= campaign.per_user_limit:
        raise ApiError(409, "promo_already_redeemed", "You have already claimed this offer code.")

    if campaign.campaign_type == "topup_bonus":
        return {
            "mode": "topup_bonus",
            "code": campaign.code,
            "title": campaign.title,
            "bonus_percent": campaign.bonus_percent,
            "credits_granted": 0,
            "message": f"{campaign.code} applied! You'll get +{campaign.bonus_percent}% bonus credits on your next pack top-up.",
        }

    credits_amt = max(0, int(campaign.bonus_credits))
    campaign.redemptions_count += 1
    redemption = PromoRedemption(
        campaign_id=campaign.id,
        user_id=user.id,
        credits_granted=credits_amt,
    )
    db.add(redemption)
    await db.flush()

    new_balance = 0
    if credits_amt > 0:
        wallet = await ensure_wallet(db, user.id, lock=True)
        wallet.balance += credits_amt
        wallet.updated_at = now
        _record_ledger(
            db,
            user_id=user.id,
            action_type="subscription_grant",
            source="admin",
            amount=credits_amt,
            resulting_balance=wallet.balance,
            status="completed",
            idempotency_key=f"promo:{campaign.id}:{redemption.id}",
            related_type="promo_campaign",
            related_id=str(campaign.id),
            reason=f"Festival offer {campaign.code}: +{credits_amt} credits",
        )
        new_balance = wallet.balance

    await db.flush()
    return {
        "mode": "claim_credits",
        "code": campaign.code,
        "title": campaign.title,
        "credits_granted": credits_amt,
        "balance": new_balance,
        "message": f"Yay! +{credits_amt} bonus credits from {campaign.code} added to your wallet.",
    }


async def get_checkin_status(db: AsyncSession, user_id: UUID) -> dict[str, Any]:
    cfg = await get_referral_config(db)
    daily_amt = int(cfg.get("streak_daily_credits", 5))
    day7_bonus = int(cfg.get("streak_day7_bonus", 25))
    cur_ist = now_ist()
    today_str = cur_ist.strftime("%Y-%m-%d")
    month_str = cur_ist.strftime("%Y-%m")

    row = await db.get(DailyCheckin, user_id)
    if row is None:
        return {
            "current_streak": 0,
            "longest_streak": 0,
            "total_checkins": 0,
            "checked_in_today": False,
            "grace_available_this_month": True,
            "next_reward_credits": daily_amt,
            "day7_bonus_credits": day7_bonus,
        }

    checked_today = row.last_checkin_ist_date == today_str
    next_day_num = (row.current_streak if checked_today else row.current_streak + 1)
    next_reward = daily_amt + (day7_bonus if (next_day_num > 0 and next_day_num % 7 == 0) else 0)
    return {
        "current_streak": row.current_streak,
        "longest_streak": row.longest_streak,
        "total_checkins": row.total_checkins,
        "checked_in_today": checked_today,
        "grace_available_this_month": row.grace_used_month != month_str,
        "next_reward_credits": next_reward,
        "day7_bonus_credits": day7_bonus,
    }


async def perform_daily_checkin(db: AsyncSession, user: User) -> dict[str, Any]:
    if user.bonus_frozen:
        raise ApiError(403, "bonus_frozen", "Daily check-in rewards are paused for this account.")

    cfg = await get_referral_config(db)
    daily_amt = int(cfg.get("streak_daily_credits", 5))
    day7_bonus = int(cfg.get("streak_day7_bonus", 25))

    cur_ist = now_ist()
    today_str = cur_ist.strftime("%Y-%m-%d")
    yesterday_str = (cur_ist - timedelta(days=1)).strftime("%Y-%m-%d")
    two_days_ago_str = (cur_ist - timedelta(days=2)).strftime("%Y-%m-%d")
    month_str = cur_ist.strftime("%Y-%m")

    row = await db.get(DailyCheckin, user.id, with_for_update=True)
    if row is None:
        row = DailyCheckin(user_id=user.id)
        db.add(row)

    if row.last_checkin_ist_date == today_str:
        status = await get_checkin_status(db, user.id)
        return {**status, "already_checked_in": True, "credits_granted": 0, "grace_applied": False}

    grace_applied = False
    if row.last_checkin_ist_date == yesterday_str:
        row.current_streak += 1
    elif row.last_checkin_ist_date == two_days_ago_str and row.grace_used_month != month_str and row.current_streak > 0:
        row.current_streak += 1
        row.grace_used_month = month_str
        grace_applied = True
    else:
        row.current_streak = 1

    row.longest_streak = max(row.longest_streak, row.current_streak)
    row.total_checkins += 1
    row.last_checkin_ist_date = today_str
    row.updated_at = utcnow()

    is_day7 = row.current_streak > 0 and (row.current_streak % 7 == 0)
    reward = daily_amt + (day7_bonus if is_day7 else 0)

    new_balance = 0
    if reward > 0:
        wallet = await ensure_wallet(db, user.id, lock=True)
        wallet.balance += reward
        wallet.updated_at = utcnow()
        _record_ledger(
            db,
            user_id=user.id,
            action_type="subscription_grant",
            source="admin",
            amount=reward,
            resulting_balance=wallet.balance,
            status="completed",
            idempotency_key=f"checkin:{user.id}:{today_str}",
            related_type="daily_streak",
            related_id=today_str,
            reason=f"Daily check-in Day {row.current_streak}" + (" (7-Day Streak Bonus!)" if is_day7 else ""),
        )
        new_balance = wallet.balance

    await db.flush()
    status = await get_checkin_status(db, user.id)
    return {
        **status,
        "already_checked_in": False,
        "credits_granted": reward,
        "balance": new_balance,
        "grace_applied": grace_applied,
        "is_day7_bonus": is_day7,
    }
