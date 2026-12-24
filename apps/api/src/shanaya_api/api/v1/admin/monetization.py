"""Admin APIs for Access & Monetization Control Center."""
from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from shanaya_api.auth.admin_security import AdminIdentity, log_admin_action, require_admin
from shanaya_api.core.errors import ApiError
from shanaya_api.db.models import (
    AdminAuditLog,
    MonetizationCampaign,
    MonetizationFeatureRule,
    MonetizationReservation,
    MonetizationUsage,
    User,
    utcnow,
)
from shanaya_api.monetization.quotas import ALL_FEATURES, MAX_QUOTA_LIMIT

router = APIRouter(prefix="/monetization", tags=["admin-monetization"])


class FeatureRuleInput(BaseModel):
    feature_key: str = Field(..., pattern="^(chat|image_requests|moments_photos|moments_videos|content_packs)$")
    access_mode: str = Field(default="original", pattern="^(original|unlimited_free|limited_free|disabled)$")
    quota_limit: int | None = Field(default=None, ge=1, le=MAX_QUOTA_LIMIT)
    quota_period: str = Field(default="campaign_lifetime", pattern="^(campaign_lifetime|daily|weekly|unlimited)$")


class CampaignCreateInput(BaseModel):
    name: str = Field(..., min_length=2, max_length=140)
    description: str = Field(default="", max_length=2000)
    preset: str = Field(default="custom", pattern="^(everything_free|original_pricing|custom)$")
    duration_type: str = Field(default="fixed_window", pattern="^(fixed_window|registration_window|ongoing)$")
    registration_window_hours: int | None = Field(default=None, ge=1, le=8760)
    audience_type: str = Field(default="all_authenticated", pattern="^(all_authenticated|new_users|existing_users|selected_users)$")
    audience_cutoff_at: datetime | None = None
    allowed_user_ids: list[str] = Field(default_factory=list)
    timezone_name: str = Field(default="Asia/Kolkata", max_length=64)
    starts_at: datetime | None = None
    ends_at: datetime | None = None
    promo_offer_id: UUID | None = None
    rules: list[FeatureRuleInput] = Field(default_factory=list)


class CampaignUpdateInput(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=140)
    description: str | None = Field(default=None, max_length=2000)
    preset: str | None = Field(default=None, pattern="^(everything_free|original_pricing|custom)$")
    duration_type: str | None = Field(default=None, pattern="^(fixed_window|registration_window|ongoing)$")
    registration_window_hours: int | None = Field(default=None, ge=1, le=8760)
    audience_type: str | None = Field(default=None, pattern="^(all_authenticated|new_users|existing_users|selected_users)$")
    audience_cutoff_at: datetime | None = None
    allowed_user_ids: list[str] | None = None
    timezone_name: str | None = Field(default=None, max_length=64)
    starts_at: datetime | None = None
    ends_at: datetime | None = None
    promo_offer_id: UUID | None = None
    rules: list[FeatureRuleInput] | None = None


def _validate_rules_and_dates(
    starts_at: datetime | None,
    ends_at: datetime | None,
    rules: list[FeatureRuleInput],
) -> None:
    if starts_at is not None and ends_at is not None and ends_at <= starts_at:
        raise ApiError(422, "invalid_schedule", "Campaign end timestamp must be after start timestamp.")
    for r in rules:
        if r.access_mode == "limited_free" and (r.quota_limit is None or r.quota_limit < 1):
            raise ApiError(422, "invalid_quota_limit", f"Feature {r.feature_key} requires a positive quota_limit.")


def _preset_rules(preset: str, custom_rules: list[FeatureRuleInput]) -> list[FeatureRuleInput]:
    if preset == "everything_free":
        return [
            FeatureRuleInput(feature_key=f, access_mode="unlimited_free", quota_limit=None, quota_period="unlimited")
            for f in ALL_FEATURES
        ]
    if preset == "original_pricing":
        return [
            FeatureRuleInput(feature_key=f, access_mode="original", quota_limit=None, quota_period="campaign_lifetime")
            for f in ALL_FEATURES
        ]
    by_key = {r.feature_key: r for r in custom_rules}
    return [
        by_key.get(f, FeatureRuleInput(feature_key=f, access_mode="original", quota_limit=None, quota_period="campaign_lifetime"))
        for f in ALL_FEATURES
    ]


def _serialize_campaign(c: MonetizationCampaign, rules: list[MonetizationFeatureRule]) -> dict[str, Any]:
    return {
        "id": str(c.id),
        "name": c.name,
        "description": c.description,
        "preset": c.preset,
        "status": c.status,
        "duration_type": c.duration_type,
        "registration_window_hours": c.registration_window_hours,
        "audience_type": c.audience_type,
        "audience_cutoff_at": c.audience_cutoff_at.isoformat() if c.audience_cutoff_at else None,
        "allowed_user_ids": c.allowed_user_ids or [],
        "timezone_name": c.timezone_name,
        "starts_at": c.starts_at.isoformat() if c.starts_at else None,
        "ends_at": c.ends_at.isoformat() if c.ends_at else None,
        "policy_version": c.policy_version,
        "promo_offer_id": str(c.promo_offer_id) if c.promo_offer_id else None,
        "created_at": c.created_at.isoformat(),
        "updated_at": c.updated_at.isoformat(),
        "rules": [
            {
                "feature_key": r.feature_key,
                "access_mode": r.access_mode,
                "quota_limit": r.quota_limit,
                "quota_period": r.quota_period,
            }
            for r in sorted(rules, key=lambda x: ALL_FEATURES.index(x.feature_key) if x.feature_key in ALL_FEATURES else 99)
        ],
    }


@router.get("/overview")
async def get_monetization_overview(
    request: Request,
    admin: AdminIdentity = Depends(require_admin("monetization:read")),
):
    async with request.app.state.resources.sessions() as db:
        campaigns = (await db.scalars(select(MonetizationCampaign).order_by(MonetizationCampaign.updated_at.desc()))).all()
        rules_all = (await db.scalars(select(MonetizationFeatureRule))).all()
        rules_by_camp: dict[UUID, list[MonetizationFeatureRule]] = {}
        for r in rules_all:
            rules_by_camp.setdefault(r.campaign_id, []).append(r)

        active_camp = next((c for c in campaigns if c.status == "active"), None)
        scheduled_camps = [c for c in campaigns if c.status == "scheduled"]
        eligible_users = int(await db.scalar(select(func.count()).select_from(User).where(User.status == "active")) or 0)
        promo_usage = int(await db.scalar(select(func.coalesce(func.sum(MonetizationUsage.consumed_count), 0))) or 0)
        credits_waived = int(
            await db.scalar(
                select(func.coalesce(func.sum(MonetizationReservation.credits_waived), 0)).where(
                    MonetizationReservation.status == "completed"
                )
            )
            or 0
        )
        audit_rows = (
            await db.scalars(
                select(AdminAuditLog)
                .where(AdminAuditLog.resource_type == "monetization_campaign")
                .order_by(AdminAuditLog.created_at.desc())
                .limit(30)
            )
        ).all()

        return {
            "effective_status": active_camp.preset if active_camp else "original_pricing",
            "active_campaign": _serialize_campaign(active_camp, rules_by_camp.get(active_camp.id, [])) if active_camp else None,
            "scheduled_campaigns": [_serialize_campaign(c, rules_by_camp.get(c.id, [])) for c in scheduled_camps],
            "campaigns": [_serialize_campaign(c, rules_by_camp.get(c.id, [])) for c in campaigns],
            "metrics": {
                "eligible_users": eligible_users,
                "promotional_usage": promo_usage,
                "credits_waived": credits_waived,
                "estimated_provider_cost_usd": round(credits_waived * 0.002, 4),
            },
            "audit_logs": [
                {
                    "id": str(a.id),
                    "admin_email": a.admin_email,
                    "action": a.action,
                    "resource_id": a.resource_id,
                    "details": a.details,
                    "created_at": a.created_at.isoformat(),
                }
                for a in audit_rows
            ],
        }


@router.post("/campaigns")
async def create_campaign(
    body: CampaignCreateInput,
    request: Request,
    admin: AdminIdentity = Depends(require_admin("monetization:write")),
):
    resolved_rules = _preset_rules(body.preset, body.rules)
    _validate_rules_and_dates(body.starts_at, body.ends_at, resolved_rules)
    now = utcnow()
    async with request.app.state.resources.sessions() as db, db.begin():
        camp = MonetizationCampaign(
            id=uuid4(),
            name=body.name.strip(),
            description=body.description.strip(),
            preset=body.preset,
            status="draft",
            duration_type=body.duration_type,
            registration_window_hours=body.registration_window_hours,
            audience_type=body.audience_type,
            audience_cutoff_at=body.audience_cutoff_at,
            allowed_user_ids=body.allowed_user_ids,
            timezone_name=body.timezone_name,
            starts_at=body.starts_at,
            ends_at=body.ends_at,
            policy_version=1,
            promo_offer_id=body.promo_offer_id,
            created_by_admin_id=admin.admin_id,
            updated_by_admin_id=admin.admin_id,
            created_at=now,
            updated_at=now,
        )
        db.add(camp)
        await db.flush()
        rule_rows = [
            MonetizationFeatureRule(
                id=uuid4(),
                campaign_id=camp.id,
                feature_key=r.feature_key,
                access_mode=r.access_mode,
                quota_limit=r.quota_limit if r.access_mode == "limited_free" else None,
                quota_period=r.quota_period,
            )
            for r in resolved_rules
        ]
        db.add_all(rule_rows)
        await log_admin_action(
            db,
            admin=admin,
            action="monetization.campaign_created",
            resource_type="monetization_campaign",
            resource_id=str(camp.id),
            details={"name": camp.name, "preset": camp.preset},
            request=request,
        )
        return _serialize_campaign(camp, rule_rows)


@router.patch("/campaigns/{campaign_id}")
async def update_campaign(
    campaign_id: UUID,
    body: CampaignUpdateInput,
    request: Request,
    admin: AdminIdentity = Depends(require_admin("monetization:write")),
):
    updates = body.model_dump(exclude_unset=True)
    async with request.app.state.resources.sessions() as db, db.begin():
        camp = await db.get(MonetizationCampaign, campaign_id)
        if camp is None:
            raise ApiError(404, "campaign_not_found", "Monetization campaign not found.")
        next_starts = updates.get("starts_at", camp.starts_at)
        next_ends = updates.get("ends_at", camp.ends_at)

        existing_rules = (
            await db.scalars(select(MonetizationFeatureRule).where(MonetizationFeatureRule.campaign_id == camp.id))
        ).all()
        if "preset" in updates or "rules" in updates:
            preset_val = updates.get("preset", camp.preset)
            raw_rules = body.rules if body.rules is not None else [
                FeatureRuleInput(
                    feature_key=r.feature_key,
                    access_mode=r.access_mode,
                    quota_limit=r.quota_limit,
                    quota_period=r.quota_period,
                )
                for r in existing_rules
            ]
            resolved = _preset_rules(preset_val, raw_rules)
            _validate_rules_and_dates(next_starts, next_ends, resolved)
            by_key = {r.feature_key: r for r in existing_rules}
            for item in resolved:
                row = by_key.get(item.feature_key)
                if row is None:
                    row = MonetizationFeatureRule(id=uuid4(), campaign_id=camp.id, feature_key=item.feature_key)
                    db.add(row)
                    existing_rules.append(row)
                row.access_mode = item.access_mode
                row.quota_limit = item.quota_limit if item.access_mode == "limited_free" else None
                row.quota_period = item.quota_period
        else:
            _validate_rules_and_dates(next_starts, next_ends, [])

        for k, v in updates.items():
            if k != "rules":
                setattr(camp, k, v)
        camp.policy_version = int(camp.policy_version or 1) + 1
        camp.updated_by_admin_id = admin.admin_id
        camp.updated_at = utcnow()
        await log_admin_action(
            db,
            admin=admin,
            action="monetization.campaign_updated",
            resource_type="monetization_campaign",
            resource_id=str(camp.id),
            details={"policy_version": camp.policy_version},
            request=request,
        )
        return _serialize_campaign(camp, existing_rules)


async def _transition_campaign(
    db,
    *,
    campaign_id: UUID,
    target_status: str,
    admin: AdminIdentity,
    request: Request,
    action_name: str,
) -> dict[str, Any]:
    camp = await db.scalar(
        select(MonetizationCampaign).where(MonetizationCampaign.id == campaign_id).with_for_update()
    )
    if camp is None:
        raise ApiError(404, "campaign_not_found", "Monetization campaign not found.")
    if target_status in ("active", "scheduled"):
        conflict = await db.scalar(
            select(MonetizationCampaign).where(
                MonetizationCampaign.id != camp.id,
                MonetizationCampaign.status == "active",
            ).with_for_update()
        )
        if conflict is not None and target_status == "active":
            raise ApiError(409, "campaign_conflict", f"Another campaign ('{conflict.name}') is already active. Pause or cancel it first.")
    camp.status = target_status
    camp.policy_version = int(camp.policy_version or 1) + 1
    camp.updated_by_admin_id = admin.admin_id
    camp.updated_at = utcnow()
    rules = (await db.scalars(select(MonetizationFeatureRule).where(MonetizationFeatureRule.campaign_id == camp.id))).all()
    await log_admin_action(
        db,
        admin=admin,
        action=action_name,
        resource_type="monetization_campaign",
        resource_id=str(camp.id),
        details={"status": target_status, "policy_version": camp.policy_version},
        request=request,
    )
    return _serialize_campaign(camp, rules)


@router.post("/campaigns/{campaign_id}/activate")
async def activate_campaign(
    campaign_id: UUID,
    request: Request,
    admin: AdminIdentity = Depends(require_admin("monetization:activate")),
):
    async with request.app.state.resources.sessions() as db, db.begin():
        return await _transition_campaign(
            db, campaign_id=campaign_id, target_status="active", admin=admin, request=request, action_name="monetization.campaign_activated"
        )


@router.post("/campaigns/{campaign_id}/schedule")
async def schedule_campaign(
    campaign_id: UUID,
    request: Request,
    admin: AdminIdentity = Depends(require_admin("monetization:activate")),
):
    async with request.app.state.resources.sessions() as db, db.begin():
        return await _transition_campaign(
            db, campaign_id=campaign_id, target_status="scheduled", admin=admin, request=request, action_name="monetization.campaign_scheduled"
        )


@router.post("/campaigns/{campaign_id}/pause")
async def pause_campaign(
    campaign_id: UUID,
    request: Request,
    admin: AdminIdentity = Depends(require_admin("monetization:activate")),
):
    async with request.app.state.resources.sessions() as db, db.begin():
        return await _transition_campaign(
            db, campaign_id=campaign_id, target_status="paused", admin=admin, request=request, action_name="monetization.campaign_paused"
        )


@router.post("/campaigns/{campaign_id}/resume")
async def resume_campaign(
    campaign_id: UUID,
    request: Request,
    admin: AdminIdentity = Depends(require_admin("monetization:activate")),
):
    async with request.app.state.resources.sessions() as db, db.begin():
        return await _transition_campaign(
            db, campaign_id=campaign_id, target_status="active", admin=admin, request=request, action_name="monetization.campaign_resumed"
        )


@router.post("/campaigns/{campaign_id}/cancel")
async def cancel_campaign(
    campaign_id: UUID,
    request: Request,
    admin: AdminIdentity = Depends(require_admin("monetization:activate")),
):
    async with request.app.state.resources.sessions() as db, db.begin():
        return await _transition_campaign(
            db, campaign_id=campaign_id, target_status="cancelled", admin=admin, request=request, action_name="monetization.campaign_cancelled"
        )


@router.post("/restore-original")
async def emergency_restore_original(
    request: Request,
    admin: AdminIdentity = Depends(require_admin("monetization:activate")),
):
    """Emergency kill-switch: pause all active campaigns and restore original pricing immediately."""
    now = utcnow()
    paused_ids: list[str] = []
    async with request.app.state.resources.sessions() as db, db.begin():
        actives = (
            await db.scalars(select(MonetizationCampaign).where(MonetizationCampaign.status == "active").with_for_update())
        ).all()
        for c in actives:
            c.status = "paused"
            c.updated_by_admin_id = admin.admin_id
            c.updated_at = now
            paused_ids.append(str(c.id))
        await log_admin_action(
            db,
            admin=admin,
            action="monetization.emergency_restore_original",
            resource_type="monetization_campaign",
            resource_id=paused_ids[0] if paused_ids else "global",
            details={"paused_campaign_ids": paused_ids},
            request=request,
        )
    return {"restored": True, "paused_campaign_ids": paused_ids}
