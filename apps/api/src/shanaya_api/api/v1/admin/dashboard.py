"""Admin dashboard summary endpoint."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy import func, select

from shanaya_api.api.v1.admin.health import probe_all_services
from shanaya_api.auth.admin_security import AdminIdentity, require_admin
from shanaya_api.db.models import (
    AdminAuditLog,
    CatalogMedia,
    MembershipSubscription,
    Release,
    ReleaseReminder,
    User,
)
from shanaya_api.schemas.admin import AdminDashboardOutput

router = APIRouter()


@router.get("/dashboard", response_model=AdminDashboardOutput)
async def admin_dashboard(request: Request, admin: AdminIdentity = Depends(require_admin("dashboard:read"))):
    async with request.app.state.resources.sessions() as db:
        u_total = (await db.scalar(select(func.count(User.id)))) or 0
        u_active = (await db.scalar(select(func.count(User.id)).where(User.status == "active"))) or 0
        u_pending = (await db.scalar(select(func.count(User.id)).where(User.status == "pending_verification"))) or 0
        u_deact = (await db.scalar(select(func.count(User.id)).where(User.status.in_(("deactivated", "deletion_pending"))))) or 0

        memberships = {"Free": 0, "Premium": 0, "Premium Plus": 0}
        sub_rows = (await db.execute(
            select(MembershipSubscription.plan_code, func.count(MembershipSubscription.user_id))
            .where(MembershipSubscription.status == "active")
            .group_by(MembershipSubscription.plan_code)
        )).all()
        for pk, count in sub_rows:
            label = "Premium Plus" if pk == "premium_plus" else ("Premium" if pk == "premium" else "Free")
            memberships[label] = count
        memberships["Free"] = max(0, u_total - sum(memberships.values()))

        m_total = (await db.scalar(select(func.count(CatalogMedia.id)))) or 0
        m_pub = (await db.scalar(select(func.count(CatalogMedia.id)).where(CatalogMedia.status == "published"))) or 0
        m_arch = (await db.scalar(select(func.count(CatalogMedia.id)).where(CatalogMedia.status == "archived"))) or 0

        r_total = (await db.scalar(select(func.count(Release.id)))) or 0
        r_sched = (await db.scalar(select(func.count(Release.id)).where(Release.status == "scheduled"))) or 0
        r_pub = (await db.scalar(select(func.count(Release.id)).where(Release.status == "published"))) or 0

        rem_pending = (await db.scalar(select(func.count(ReleaseReminder.id)).where(ReleaseReminder.status.in_(("pending", "queued"))))) or 0
        rem_failed = (await db.scalar(select(func.count(ReleaseReminder.id)).where(ReleaseReminder.status == "failed"))) or 0

        recent_logs = (await db.execute(
            select(AdminAuditLog)
            .order_by(AdminAuditLog.created_at.desc())
            .limit(10)
        )).scalars().all()

        recent_activity = [
            {
                "id": str(log.id),
                "admin_email": log.admin_email,
                "role": log.role,
                "action": log.action,
                "resource_type": log.resource_type,
                "created_at": log.created_at.isoformat(),
            }
            for log in recent_logs
        ]

    services = await probe_all_services(request)

    return AdminDashboardOutput(
        users_total=u_total,
        users_active=u_active,
        users_pending=u_pending,
        users_deactivated=u_deact,
        memberships=memberships,
        moments_total=m_total,
        moments_published=m_pub,
        moments_archived=m_arch,
        releases_total=r_total,
        releases_scheduled=r_sched,
        releases_published=r_pub,
        knowledge_total_sources=25,
        knowledge_variants=5,
        knowledge_drafts=10,
        knowledge_published=0,
        jobs_pending_reminders=rem_pending,
        jobs_failed_reminders=rem_failed,
        services=services,
        recent_activity=recent_activity,
    )
