"""Centralized Access & Monetization Policy Engine."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from shanaya_api.core.errors import ApiError
from shanaya_api.db.models import (
    MonetizationAccessGrant,
    MonetizationCampaign,
    MonetizationFeatureRule,
    MonetizationUsage,
    User,
    utcnow,
)
from shanaya_api.monetization.quotas import (
    ALL_FEATURES,
    compute_quota_window,
    get_or_create_usage,
)


@dataclass(frozen=True)
class EffectiveAccessDecision:
    feature: str
    access_mode: str  # original | unlimited_free | limited_free | disabled
    promotional_access: bool
    disabled: bool
    promotional_quota_limit: int | None
    promotional_quota_used: int
    promotional_quota_remaining: int | None
    credits_to_charge: int
    source: str  # original | campaign
    campaign_id: UUID | None
    campaign_name: str | None
    campaign_ends_at: datetime | None
    policy_version: int
    quota_window: str


def _default_decision(feature: str) -> EffectiveAccessDecision:
    return EffectiveAccessDecision(
        feature=feature,
        access_mode="original",
        promotional_access=False,
        disabled=False,
        promotional_quota_limit=None,
        promotional_quota_used=0,
        promotional_quota_remaining=None,
        credits_to_charge=0,
        source="original",
        campaign_id=None,
        campaign_name=None,
        campaign_ends_at=None,
        policy_version=0,
        quota_window="lifetime",
    )


def campaign_effective_end(campaign: MonetizationCampaign, user: User | None) -> datetime | None:
    if campaign.duration_type == "fixed_window":
        return campaign.ends_at
    if campaign.duration_type == "registration_window" and user is not None and campaign.registration_window_hours:
        return user.created_at + timedelta(hours=int(campaign.registration_window_hours))
    return campaign.ends_at


def is_campaign_active_for_user(
    campaign: MonetizationCampaign,
    user: User | None,
    now: datetime,
) -> bool:
    if campaign.status not in ("active", "scheduled"):
        return False
    if campaign.starts_at is not None and campaign.starts_at > now:
        return False
    if campaign.status == "scheduled" and campaign.starts_at is None:
        return False
    eff_end = campaign_effective_end(campaign, user)
    if eff_end is not None and eff_end <= now:
        return False

    if user is None:
        return False

    aud = campaign.audience_type
    if aud == "all_authenticated":
        return True
    if aud == "new_users":
        return campaign.audience_cutoff_at is None or user.created_at >= campaign.audience_cutoff_at
    if aud == "existing_users":
        return campaign.audience_cutoff_at is None or user.created_at < campaign.audience_cutoff_at
    if aud == "selected_users":
        return str(user.id) in set(campaign.allowed_user_ids or [])
    return False


async def get_active_campaign_for_user(
    db: AsyncSession,
    user_id: UUID | None,
    *,
    now: datetime | None = None,
) -> tuple[MonetizationCampaign | None, User | None]:
    ts = now or utcnow()
    user = await db.get(User, user_id) if user_id is not None else None
    campaigns = (
        await db.scalars(
            select(MonetizationCampaign)
            .where(MonetizationCampaign.status.in_(["active", "scheduled"]))
            .order_by(MonetizationCampaign.updated_at.desc())
        )
    ).all()
    for c in campaigns:
        if is_campaign_active_for_user(c, user, ts):
            return c, user
    return None, user


async def resolve_effective_access(
    db: AsyncSession,
    user_id: UUID | None,
    feature_key: str,
    *,
    now: datetime | None = None,
) -> EffectiveAccessDecision:
    ts = now or utcnow()
    campaign, user = await get_active_campaign_for_user(db, user_id, now=ts)
    if campaign is None or user is None:
        return _default_decision(feature_key)

    rule = await db.scalar(
        select(MonetizationFeatureRule).where(
            MonetizationFeatureRule.campaign_id == campaign.id,
            MonetizationFeatureRule.feature_key == feature_key,
        )
    )
    if rule is None or rule.access_mode == "original":
        return _default_decision(feature_key)

    eff_end = campaign_effective_end(campaign, user)
    if rule.access_mode == "disabled":
        return EffectiveAccessDecision(
            feature=feature_key,
            access_mode="disabled",
            promotional_access=False,
            disabled=True,
            promotional_quota_limit=None,
            promotional_quota_used=0,
            promotional_quota_remaining=0,
            credits_to_charge=0,
            source="campaign",
            campaign_id=campaign.id,
            campaign_name=campaign.name,
            campaign_ends_at=eff_end,
            policy_version=campaign.policy_version,
            quota_window="lifetime",
        )

    if rule.access_mode == "unlimited_free":
        return EffectiveAccessDecision(
            feature=feature_key,
            access_mode="unlimited_free",
            promotional_access=True,
            disabled=False,
            promotional_quota_limit=None,
            promotional_quota_used=0,
            promotional_quota_remaining=None,
            credits_to_charge=0,
            source="campaign",
            campaign_id=campaign.id,
            campaign_name=campaign.name,
            campaign_ends_at=eff_end,
            policy_version=campaign.policy_version,
            quota_window="lifetime",
        )

    # limited_free
    window = compute_quota_window(rule.quota_period, now=ts, timezone_name=campaign.timezone_name)
    usage = await db.scalar(
        select(MonetizationUsage).where(
            MonetizationUsage.campaign_id == campaign.id,
            MonetizationUsage.user_id == user.id,
            MonetizationUsage.feature_key == feature_key,
            MonetizationUsage.quota_window == window,
        )
    )
    used = int((usage.consumed_count + usage.reserved_count) if usage else 0)
    limit_val = max(0, int(rule.quota_limit or 0))
    remaining = max(0, limit_val - used)
    return EffectiveAccessDecision(
        feature=feature_key,
        access_mode="limited_free",
        promotional_access=remaining > 0,
        disabled=False,
        promotional_quota_limit=limit_val,
        promotional_quota_used=used,
        promotional_quota_remaining=remaining,
        credits_to_charge=0,
        source="campaign" if remaining > 0 else "original",
        campaign_id=campaign.id,
        campaign_name=campaign.name,
        campaign_ends_at=eff_end,
        policy_version=campaign.policy_version,
        quota_window=window,
    )


async def resolve_all_features_for_user(
    db: AsyncSession,
    user_id: UUID | None,
    *,
    now: datetime | None = None,
) -> dict:
    ts = now or utcnow()
    decisions = {}
    campaign_info = None
    for feat in ALL_FEATURES:
        d = await resolve_effective_access(db, user_id, feat, now=ts)
        decisions[feat] = {
            "access_mode": d.access_mode,
            "promotional_access": d.promotional_access,
            "disabled": d.disabled,
            "quota_limit": d.promotional_quota_limit,
            "quota_used": d.promotional_quota_used,
            "quota_remaining": d.promotional_quota_remaining,
            "source": d.source,
        }
        if d.campaign_id and campaign_info is None:
            campaign_info = {
                "id": str(d.campaign_id),
                "name": d.campaign_name,
                "ends_at": d.campaign_ends_at.isoformat() if d.campaign_ends_at else None,
                "policy_version": d.policy_version,
            }
    return {"campaign": campaign_info, "features": decisions}


async def check_or_grant_resource_access(
    db: AsyncSession,
    user_id: UUID | None,
    *,
    feature_key: str,
    resource_id: UUID,
    consume_if_needed: bool = True,
    now: datetime | None = None,
) -> tuple[bool, EffectiveAccessDecision]:
    """Authorize temporary promotional access for a Moment or Content Pack without creating permanent unlocks."""
    ts = now or utcnow()
    decision = await resolve_effective_access(db, user_id, feature_key, now=ts)
    if decision.disabled:
        raise ApiError(403, "feature_disabled", f"{feature_key.replace('_', ' ').title()} is currently disabled.")
    if decision.access_mode == "unlimited_free" and decision.promotional_access:
        return True, decision
    if decision.access_mode != "limited_free" or decision.campaign_id is None or user_id is None:
        return False, decision

    # Check if user already has an active promotional grant for this resource
    existing_grant = await db.scalar(
        select(MonetizationAccessGrant).where(
            MonetizationAccessGrant.campaign_id == decision.campaign_id,
            MonetizationAccessGrant.user_id == user_id,
            MonetizationAccessGrant.feature_key == feature_key,
            MonetizationAccessGrant.resource_id == resource_id,
        )
    )
    if existing_grant is not None:
        if existing_grant.expires_at is None or existing_grant.expires_at > ts:
            return True, decision
        return False, decision

    if not consume_if_needed:
        return False, decision

    # Lock usage row and consume 1 distinct item slot if under limit
    usage = await get_or_create_usage(
        db,
        campaign_id=decision.campaign_id,
        user_id=user_id,
        feature_key=feature_key,
        quota_window=decision.quota_window,
        lock=True,
    )
    limit_val = int(decision.promotional_quota_limit or 0)
    if usage.consumed_count + usage.reserved_count >= limit_val:
        return False, decision

    usage.consumed_count += 1
    usage.updated_at = ts
    db.add(
        MonetizationAccessGrant(
            id=uuid4(),
            campaign_id=decision.campaign_id,
            user_id=user_id,
            feature_key=feature_key,
            resource_id=resource_id,
            quota_window=decision.quota_window,
            expires_at=decision.campaign_ends_at,
            created_at=ts,
        )
    )
    await db.flush()
    return True, decision


async def get_promo_granted_resource_ids(
    db: AsyncSession,
    user_id: UUID | None,
    *,
    feature_key: str,
    now: datetime | None = None,
) -> tuple[bool, set[UUID]]:
    """Return (is_unlimited_free, granted_resource_ids) for listing UI blur/lock display."""
    ts = now or utcnow()
    decision = await resolve_effective_access(db, user_id, feature_key, now=ts)
    if decision.access_mode == "unlimited_free" and decision.promotional_access:
        return True, set()
    if decision.campaign_id is None or user_id is None:
        return False, set()
    rows = (
        await db.scalars(
            select(MonetizationAccessGrant.resource_id).where(
                MonetizationAccessGrant.campaign_id == decision.campaign_id,
                MonetizationAccessGrant.user_id == user_id,
                MonetizationAccessGrant.feature_key == feature_key,
                (MonetizationAccessGrant.expires_at.is_(None)) | (MonetizationAccessGrant.expires_at > ts),
            )
        )
    ).all()
    return False, set(rows)
