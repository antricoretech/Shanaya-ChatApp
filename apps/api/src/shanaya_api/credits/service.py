"""Authoritative PostgreSQL credit wallet, allowance, ledger, and unlock service."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from shanaya_api.core.errors import ApiError
from shanaya_api.db.models import (
    AppRuntimeSetting,
    CatalogMedia,
    ContentPack,
    ContentPackItem,
    ContentPackUnlock,
    CreditLedger,
    CreditWallet,
    MediaUnlock,
    MembershipSubscription,
    SubscriptionPeriodAllowance,
    SubscriptionPlan,
    utcnow,
)
from shanaya_api.monetization.policy import resolve_effective_access
from shanaya_api.monetization.quotas import (
    commit_promotional_reservation,
    release_promotional_reservation,
    reserve_promotional_quota,
)

DEFAULT_SIGNUP_BONUS_CREDITS = 100
DEFAULT_FREE_MESSAGE_ALLOWANCE = 15
DEFAULT_CHAT_MESSAGE_COST = 1
DEFAULT_IMAGE_REQUEST_COST = 5


@dataclass(frozen=True)
class CreditPricing:
    signup_bonus_credits: int
    free_message_allowance: int
    chat_message_cost: int
    image_request_cost: int


async def get_credit_pricing(db: AsyncSession) -> CreditPricing:
    rows = (
        await db.execute(
            select(AppRuntimeSetting).where(
                AppRuntimeSetting.key.in_(
                    ("signup_bonus_credits", "free_message_allowance", "chat_message_cost", "image_request_cost")
                )
            )
        )
    ).scalars().all()
    by_key = {row.key: (row.value_json or {}).get("value") for row in rows}

    def _int_val(key: str, default: int) -> int:
        val = by_key.get(key)
        if isinstance(val, int) and not isinstance(val, bool) and val >= 0:
            return val
        return default

    return CreditPricing(
        signup_bonus_credits=_int_val("signup_bonus_credits", DEFAULT_SIGNUP_BONUS_CREDITS),
        free_message_allowance=_int_val("free_message_allowance", DEFAULT_FREE_MESSAGE_ALLOWANCE),
        chat_message_cost=_int_val("chat_message_cost", DEFAULT_CHAT_MESSAGE_COST),
        image_request_cost=_int_val("image_request_cost", DEFAULT_IMAGE_REQUEST_COST),
    )


async def ensure_wallet(db: AsyncSession, user_id: UUID, *, lock: bool = False) -> CreditWallet:
    query = select(CreditWallet).where(CreditWallet.user_id == user_id)
    if lock:
        query = query.with_for_update()
    wallet = await db.scalar(query)
    if wallet is None:
        wallet = CreditWallet(user_id=user_id, balance=0, free_messages_used=0, updated_at=utcnow())
        db.add(wallet)
        await db.flush()
    return wallet


async def grant_signup_bonus(db: AsyncSession, user_id: UUID) -> CreditLedger | None:
    """Idempotently grant the configured initial signup bonus (default 100 credits) once per account."""
    idem = f"signup-bonus:{user_id}"
    existing = await db.scalar(select(CreditLedger).where(CreditLedger.idempotency_key == idem))
    if existing is not None:
        return existing

    pricing = await get_credit_pricing(db)
    bonus = pricing.signup_bonus_credits
    if bonus <= 0:
        return None

    from shanaya_api.db.models import User
    user_row = await db.scalar(select(User).where(User.id == user_id))
    if user_row is not None and getattr(user_row, "bonus_frozen", False):
        return None

    wallet = await ensure_wallet(db, user_id, lock=True)
    wallet.balance += bonus
    wallet.updated_at = utcnow()
    entry = _record_ledger(
        db,
        user_id=user_id,
        action_type="subscription_grant",
        source="admin",
        amount=bonus,
        resulting_balance=wallet.balance,
        status="completed",
        idempotency_key=idem,
        related_type="signup_bonus",
        related_id=str(user_id),
        reason=f"Welcome signup bonus (+{bonus} credits)",
    )
    await db.flush()
    return entry


async def active_subscription_and_allowance(
    db: AsyncSession, user_id: UUID, *, lock: bool = False
) -> tuple[MembershipSubscription | None, SubscriptionPlan | None, SubscriptionPeriodAllowance | None]:
    sub_q = select(MembershipSubscription).where(MembershipSubscription.user_id == user_id)
    if lock:
        sub_q = sub_q.with_for_update()
    sub = await db.scalar(sub_q)
    now = utcnow()
    if (
        sub is None
        or sub.plan_code == "free"
        or sub.status != "active"
        or sub.current_period_end <= now
    ):
        return sub, None, None

    plan = await db.scalar(select(SubscriptionPlan).where(SubscriptionPlan.code == sub.plan_code))
    if plan is None or not plan.is_active:
        return sub, None, None

    allow_q = select(SubscriptionPeriodAllowance).where(
        SubscriptionPeriodAllowance.user_id == user_id,
        SubscriptionPeriodAllowance.period_start == sub.current_period_start,
    )
    if lock:
        allow_q = allow_q.with_for_update()
    allowance = await db.scalar(allow_q)
    if allowance is None:
        allowance = SubscriptionPeriodAllowance(
            user_id=user_id,
            plan_code=plan.code,
            period_start=sub.current_period_start,
            period_end=sub.current_period_end,
            chat_messages_granted=plan.chat_messages_allowance,
            chat_messages_used=0,
            image_requests_granted=plan.image_requests_allowance,
            image_requests_used=0,
            moments_granted=plan.moments_allowance,
            moments_used=0,
            updated_at=now,
        )
        db.add(allowance)
        await db.flush()
    return sub, plan, allowance


async def get_wallet_summary(db: AsyncSession, user_id: UUID) -> dict:
    pricing = await get_credit_pricing(db)
    wallet = await ensure_wallet(db, user_id, lock=False)
    sub, plan, allowance = await active_subscription_and_allowance(db, user_id, lock=False)
    free_remaining = max(0, pricing.free_message_allowance - wallet.free_messages_used)
    return {
        "balance": wallet.balance,
        "free_messages_used": wallet.free_messages_used,
        "free_messages_limit": pricing.free_message_allowance,
        "free_messages_remaining": free_remaining,
        "chat_message_cost": pricing.chat_message_cost,
        "image_request_cost": pricing.image_request_cost,
        "subscription": {
            "plan_code": plan.code if plan else (sub.plan_code if sub else "free"),
            "plan_name": plan.name if plan else "Free",
            "status": sub.status if sub else "active",
            "period_start": sub.current_period_start.isoformat() if sub else None,
            "period_end": sub.current_period_end.isoformat() if sub else None,
            "chat_remaining": max(0, allowance.chat_messages_granted - allowance.chat_messages_used) if allowance else 0,
            "chat_granted": allowance.chat_messages_granted if allowance else 0,
            "image_remaining": max(0, allowance.image_requests_granted - allowance.image_requests_used) if allowance else 0,
            "image_granted": allowance.image_requests_granted if allowance else 0,
            "moments_remaining": max(0, allowance.moments_granted - allowance.moments_used) if allowance else 0,
            "moments_granted": allowance.moments_granted if allowance else 0,
            "exclusive_content_access": bool(plan.exclusive_content_access) if plan else False,
            "included_collections": list(plan.included_collections) if plan else [],
        },
    }


def _record_ledger(
    db: AsyncSession,
    *,
    user_id: UUID,
    action_type: str,
    source: str,
    amount: int,
    resulting_balance: int,
    status: str,
    idempotency_key: str,
    related_type: str | None = None,
    related_id: str | None = None,
    reason: str | None = None,
    actor_admin_id: UUID | None = None,
) -> CreditLedger:
    entry = CreditLedger(
        user_id=user_id,
        action_type=action_type,
        source=source,
        amount=amount,
        resulting_balance=resulting_balance,
        status=status,
        related_type=related_type,
        related_id=related_id,
        idempotency_key=idempotency_key,
        reason=reason,
        actor_admin_id=actor_admin_id,
        created_at=utcnow(),
    )
    db.add(entry)
    return entry


async def authorize_and_reserve_turn(
    db: AsyncSession,
    user_id: UUID,
    *,
    generation_id: UUID,
    is_image_request: bool,
) -> tuple[str, str, int]:
    """Check allowance/credits at turn reservation.

    - For Image Request: atomically consumes subscription image allowance OR debits purchased credits now
      (with status='reserved') so concurrent requests cannot overspend; refunded if generation fails.
    - For Chat Message: verifies eligibility now; actual free-allowance increment or credit debit happens
      on successful reply completion (so failed turns never consume free messages or credits).
    Returns: (billing_action, billing_source, credits_to_charge)
    """
    pricing = await get_credit_pricing(db)

    # Centralized Access & Monetization Control Center override check
    feature_key = "image_requests" if is_image_request else "chat"
    action_name = "image_request" if is_image_request else "chat_message"
    decision = await resolve_effective_access(db, user_id, feature_key)
    if decision.disabled:
        raise ApiError(403, "feature_disabled", f"{feature_key.replace('_', ' ').title()} is currently disabled.")
    if decision.promotional_access and decision.campaign_id is not None:
        waived = pricing.image_request_cost if is_image_request else pricing.chat_message_cost
        promo_res = await reserve_promotional_quota(
            db,
            campaign_id=decision.campaign_id,
            user_id=user_id,
            feature_key=feature_key,
            quota_window=decision.quota_window,
            access_mode=decision.access_mode,
            quota_limit=decision.promotional_quota_limit,
            idempotency_key=f"gen:{generation_id}",
            generation_id=generation_id,
            credits_waived=waived,
        )
        if promo_res is not None:
            return action_name, f"promotional_{decision.access_mode}", 0

    wallet = await ensure_wallet(db, user_id, lock=True)
    _, _, allowance = await active_subscription_and_allowance(db, user_id, lock=True)

    if is_image_request:
        idem = f"gen-reserve:{generation_id}"
        existing = await db.scalar(select(CreditLedger).where(CreditLedger.idempotency_key == idem))
        if existing is not None:
            return "image_request", existing.source, abs(existing.amount)

        if allowance and allowance.image_requests_used < allowance.image_requests_granted:
            allowance.image_requests_used += 1
            allowance.updated_at = utcnow()
            _record_ledger(
                db,
                user_id=user_id,
                action_type="image_request",
                source="subscription_allowance",
                amount=0,
                resulting_balance=wallet.balance,
                status="reserved",
                idempotency_key=idem,
                related_type="generation",
                related_id=str(generation_id),
                reason="Image Request reserved from subscription allowance",
            )
            return "image_request", "subscription_allowance", 0

        cost = pricing.image_request_cost
        if wallet.balance < cost:
            raise ApiError(
                402,
                "insufficient_credits",
                f"Image Request requires {cost} credits. Purchase a credit pack to continue.",
                details={
                    "action": "image_request",
                    "required_credits": cost,
                    "balance": wallet.balance,
                },
            )
        wallet.balance -= cost
        wallet.updated_at = utcnow()
        _record_ledger(
            db,
            user_id=user_id,
            action_type="image_request",
            source="purchased_credits",
            amount=-cost,
            resulting_balance=wallet.balance,
            status="reserved",
            idempotency_key=idem,
            related_type="generation",
            related_id=str(generation_id),
            reason="Image Request credit reservation",
        )
        return "image_request", "purchased_credits", cost

    # Normal chat message: check eligibility (do not consume until completed)
    if allowance and allowance.chat_messages_used < allowance.chat_messages_granted:
        return "chat_message", "subscription_allowance", 0
    if wallet.free_messages_used < pricing.free_message_allowance:
        return "chat_message", "free_allowance", 0
    cost = pricing.chat_message_cost
    if wallet.balance < cost:
        raise ApiError(
            402,
            "insufficient_credits",
            f"Chat message requires {cost} credit(s) after your {pricing.free_message_allowance} free messages.",
            details={
                "action": "chat_message",
                "required_credits": cost,
                "balance": wallet.balance,
            },
        )
    return "chat_message", "purchased_credits", cost


async def finalize_turn_charge(
    db: AsyncSession,
    user_id: UUID,
    *,
    generation_id: UUID,
    billing_action: str,
    billing_source: str | None,
    credits_charged: int,
) -> None:
    """Commit the charge once an assistant reply succeeds."""
    if billing_source in ("promotional_unlimited_free", "promotional_limited_free"):
        await commit_promotional_reservation(db, idempotency_key=f"gen:{generation_id}")
        return

    if billing_action == "image_request":
        reserve_idem = f"gen-reserve:{generation_id}"
        entry = await db.scalar(
            select(CreditLedger).where(CreditLedger.idempotency_key == reserve_idem).with_for_update()
        )
        if entry and entry.status == "reserved":
            entry.status = "completed"
        return

    # Chat message completion
    idem = f"gen-chat:{generation_id}"
    existing = await db.scalar(select(CreditLedger).where(CreditLedger.idempotency_key == idem))
    if existing is not None:
        return

    pricing = await get_credit_pricing(db)

    wallet = await ensure_wallet(db, user_id, lock=True)
    _, _, allowance = await active_subscription_and_allowance(db, user_id, lock=True)

    if allowance and allowance.chat_messages_used < allowance.chat_messages_granted:
        allowance.chat_messages_used += 1
        allowance.updated_at = utcnow()
        _record_ledger(
            db,
            user_id=user_id,
            action_type="chat_message",
            source="subscription_allowance",
            amount=0,
            resulting_balance=wallet.balance,
            status="completed",
            idempotency_key=idem,
            related_type="generation",
            related_id=str(generation_id),
            reason="Chat message covered by subscription allowance",
        )
        return

    if wallet.free_messages_used < pricing.free_message_allowance:
        wallet.free_messages_used += 1
        wallet.updated_at = utcnow()
        _record_ledger(
            db,
            user_id=user_id,
            action_type="chat_message",
            source="free_allowance",
            amount=0,
            resulting_balance=wallet.balance,
            status="completed",
            idempotency_key=idem,
            related_type="generation",
            related_id=str(generation_id),
            reason=f"Free message {wallet.free_messages_used} of {pricing.free_message_allowance}",
        )
        return

    cost = credits_charged if credits_charged > 0 else pricing.chat_message_cost
    if cost > 0 and wallet.balance >= cost:
        wallet.balance -= cost
        wallet.updated_at = utcnow()
        _record_ledger(
            db,
            user_id=user_id,
            action_type="chat_message",
            source="purchased_credits",
            amount=-cost,
            resulting_balance=wallet.balance,
            status="completed",
            idempotency_key=idem,
            related_type="generation",
            related_id=str(generation_id),
            reason="Chat message credit charge",
        )


async def refund_generation_charge(
    db: AsyncSession,
    user_id: UUID,
    *,
    generation_id: UUID,
    reason: str = "Image Request failed; credits refunded",
) -> int:
    """Idempotently refund a reserved Image Request charge if generation failed or was cancelled."""
    promo_rel = await release_promotional_reservation(db, idempotency_key=f"gen:{generation_id}")
    if promo_rel is not None and promo_rel.status == "released":
        return 0

    refund_idem = f"gen-refund:{generation_id}"
    if await db.scalar(select(CreditLedger).where(CreditLedger.idempotency_key == refund_idem)):
        return 0

    reserve_idem = f"gen-reserve:{generation_id}"
    reserved = await db.scalar(
        select(CreditLedger).where(CreditLedger.idempotency_key == reserve_idem).with_for_update()
    )
    if reserved is None or reserved.status == "refunded":
        return 0

    wallet = await ensure_wallet(db, user_id, lock=True)
    refunded_amount = 0

    if reserved.source == "subscription_allowance":
        _, _, allowance = await active_subscription_and_allowance(db, user_id, lock=True)
        if allowance and allowance.image_requests_used > 0:
            allowance.image_requests_used -= 1
            allowance.updated_at = utcnow()
    elif reserved.source == "purchased_credits" and reserved.amount < 0:
        refunded_amount = abs(reserved.amount)
        wallet.balance += refunded_amount
        wallet.updated_at = utcnow()

    reserved.status = "refunded"
    _record_ledger(
        db,
        user_id=user_id,
        action_type="refund",
        source=reserved.source,
        amount=refunded_amount,
        resulting_balance=wallet.balance,
        status="completed",
        idempotency_key=refund_idem,
        related_type="generation",
        related_id=str(generation_id),
        reason=reason,
    )
    return refunded_amount


async def unlock_media_with_credits(
    db: AsyncSession,
    user_id: UUID,
    media: CatalogMedia,
) -> MediaUnlock:
    """Idempotently unlock a Moment using subscription entitlement or purchased credits."""
    existing = await db.scalar(
        select(MediaUnlock).where(MediaUnlock.owner_id == user_id, MediaUnlock.media_id == media.id)
    )
    if existing is not None:
        return existing

    wallet = await ensure_wallet(db, user_id, lock=True)
    sub, plan, allowance = await active_subscription_and_allowance(db, user_id, lock=True)
    now = utcnow()

    # 1. Check subscription collection / exclusive access or moments allowance
    collection_included = bool(
        plan
        and (
            plan.exclusive_content_access
            or media.collection in (plan.included_collections or [])
        )
    )
    if collection_included and sub is not None:
        unlock = MediaUnlock(
            owner_id=user_id,
            media_id=media.id,
            plan_code=plan.code if plan else "free",
            period_start=sub.current_period_start,
            period_end=sub.current_period_end,
            unlock_source="subscription",
            credits_spent=0,
            created_at=now,
        )
        db.add(unlock)
        await db.flush()
        return unlock

    if allowance and allowance.moments_used < allowance.moments_granted and sub is not None:
        allowance.moments_used += 1
        allowance.updated_at = now
        unlock = MediaUnlock(
            owner_id=user_id,
            media_id=media.id,
            plan_code=plan.code if plan else "free",
            period_start=sub.current_period_start,
            period_end=sub.current_period_end,
            unlock_source="subscription",
            credits_spent=0,
            created_at=now,
        )
        db.add(unlock)
        await db.flush()
        return unlock

    # 2. Permanent credit-purchase unlock
    price = max(0, media.credit_price)
    if price > 0:
        if wallet.balance < price:
            raise ApiError(
                402,
                "insufficient_credits",
                f"Unlocking '{media.title}' requires {price} credits.",
                details={"action": "content_unlock", "required_credits": price, "balance": wallet.balance},
            )
        wallet.balance -= price
        wallet.updated_at = now
        _record_ledger(
            db,
            user_id=user_id,
            action_type="content_unlock",
            source="purchased_credits",
            amount=-price,
            resulting_balance=wallet.balance,
            status="completed",
            idempotency_key=f"unlock-media:{user_id}:{media.id}",
            related_type="catalog_media",
            related_id=str(media.id),
            reason=f"Unlocked Moment: {media.title}",
        )

    period_start = sub.current_period_start if sub else now
    period_end = sub.current_period_end if sub else (now + timedelta(days=30))
    unlock = MediaUnlock(
        owner_id=user_id,
        media_id=media.id,
        plan_code=plan.code if plan else "free",
        period_start=period_start,
        period_end=period_end,
        unlock_source="purchased_credits" if price > 0 else "free",
        credits_spent=price,
        created_at=now,
    )
    db.add(unlock)
    await db.flush()
    return unlock


async def unlock_content_pack_with_credits(
    db: AsyncSession,
    user_id: UUID,
    pack: ContentPack,
) -> ContentPackUnlock:
    existing = await db.scalar(
        select(ContentPackUnlock).where(ContentPackUnlock.owner_id == user_id, ContentPackUnlock.pack_id == pack.id)
    )
    if existing is not None:
        return existing

    wallet = await ensure_wallet(db, user_id, lock=True)
    now = utcnow()
    price = max(0, pack.credit_price)
    if price > 0:
        if wallet.balance < price:
            raise ApiError(
                402,
                "insufficient_credits",
                f"Unlocking pack '{pack.title}' requires {price} credits.",
                details={"action": "pack_unlock", "required_credits": price, "balance": wallet.balance},
            )
        wallet.balance -= price
        wallet.updated_at = now
        _record_ledger(
            db,
            user_id=user_id,
            action_type="pack_unlock",
            source="purchased_credits",
            amount=-price,
            resulting_balance=wallet.balance,
            status="completed",
            idempotency_key=f"unlock-pack:{user_id}:{pack.id}",
            related_type="content_pack",
            related_id=str(pack.id),
            reason=f"Unlocked Content Pack: {pack.title}",
        )

    pack_unlock = ContentPackUnlock(
        owner_id=user_id,
        pack_id=pack.id,
        unlock_source="purchased_credits" if price > 0 else "free",
        credits_spent=price,
        created_at=now,
    )
    db.add(pack_unlock)

    # Also grant permanent MediaUnlock for all items in the pack
    item_ids = (
        await db.scalars(select(ContentPackItem.media_id).where(ContentPackItem.pack_id == pack.id))
    ).all()
    for mid in item_ids:
        exists_m = await db.scalar(
            select(MediaUnlock.id).where(MediaUnlock.owner_id == user_id, MediaUnlock.media_id == mid)
        )
        if not exists_m:
            db.add(
                MediaUnlock(
                    owner_id=user_id,
                    media_id=mid,
                    plan_code="free",
                    period_start=now,
                    period_end=now + timedelta(days=36500),
                    unlock_source="purchased_credits",
                    credits_spent=0,
                    created_at=now,
                )
            )
    await db.flush()
    return pack_unlock


async def grant_purchased_credits(
    db: AsyncSession,
    user_id: UUID,
    *,
    credits: int,
    idempotency_key: str,
    related_id: str,
    reason: str,
) -> CreditLedger:
    existing = await db.scalar(select(CreditLedger).where(CreditLedger.idempotency_key == idempotency_key))
    if existing is not None:
        return existing
    wallet = await ensure_wallet(db, user_id, lock=True)
    wallet.balance += credits
    wallet.updated_at = utcnow()
    entry = _record_ledger(
        db,
        user_id=user_id,
        action_type="purchase",
        source="payment",
        amount=credits,
        resulting_balance=wallet.balance,
        status="completed",
        idempotency_key=idempotency_key,
        related_type="payment_order",
        related_id=related_id,
        reason=reason,
    )
    await db.flush()
    return entry


async def reverse_credits_for_refund(
    db: AsyncSession,
    user_id: UUID,
    *,
    credits_to_reverse: int,
    idempotency_key: str,
    related_id: str,
    reason: str,
) -> tuple[bool, int]:
    """Reverse unused credits for a payment refund/dispute.

    Returns (flagged_discrepancy, reversed_amount).
    Never silently makes spendable balance negative; if spent, flags for admin review.
    """
    existing = await db.scalar(select(CreditLedger).where(CreditLedger.idempotency_key == idempotency_key))
    if existing is not None:
        return existing.status == "flagged", abs(existing.amount)

    wallet = await ensure_wallet(db, user_id, lock=True)
    if wallet.balance >= credits_to_reverse:
        wallet.balance -= credits_to_reverse
        wallet.updated_at = utcnow()
        _record_ledger(
            db,
            user_id=user_id,
            action_type="dispute_reversal",
            source="payment",
            amount=-credits_to_reverse,
            resulting_balance=wallet.balance,
            status="completed",
            idempotency_key=idempotency_key,
            related_type="payment_order",
            related_id=related_id,
            reason=reason,
        )
        await db.flush()
        return False, credits_to_reverse

    # User already spent some/all of these credits -> reverse only available balance and flag for admin review
    available = wallet.balance
    wallet.balance = 0
    wallet.updated_at = utcnow()
    _record_ledger(
        db,
        user_id=user_id,
        action_type="dispute_reversal",
        source="payment",
        amount=-available,
        resulting_balance=0,
        status="flagged",
        idempotency_key=idempotency_key,
        related_type="payment_order",
        related_id=related_id,
        reason=f"{reason} (FLAGGED: {credits_to_reverse - available} credits already spent)",
    )
    await db.flush()
    return True, available


async def admin_adjust_credits(
    db: AsyncSession,
    user_id: UUID,
    *,
    delta: int,
    reason: str,
    actor_admin_id: UUID,
) -> CreditWallet:
    if not reason.strip():
        raise ApiError(400, "reason_required", "A reason is required for manual credit adjustments.")
    if delta == 0:
        raise ApiError(400, "invalid_delta", "Adjustment amount must be non-zero.")

    wallet = await ensure_wallet(db, user_id, lock=True)
    if wallet.balance + delta < 0:
        raise ApiError(
            409,
            "insufficient_credits",
            f"Cannot deduct {abs(delta)} credits; user balance is {wallet.balance}.",
        )
    wallet.balance += delta
    wallet.updated_at = utcnow()
    _record_ledger(
        db,
        user_id=user_id,
        action_type="admin_adjustment",
        source="admin",
        amount=delta,
        resulting_balance=wallet.balance,
        status="completed",
        idempotency_key=f"admin-adj:{uuid4()}",
        related_type="user",
        related_id=str(user_id),
        reason=reason.strip(),
        actor_admin_id=actor_admin_id,
    )
    await db.flush()
    return wallet
