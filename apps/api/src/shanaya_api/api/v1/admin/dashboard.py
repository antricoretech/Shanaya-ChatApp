"""Admin dashboard summary endpoint."""
from __future__ import annotations

from datetime import timedelta

from fastapi import APIRouter, Depends, Request
from sqlalchemy import func, select

from shanaya_api.api.v1.admin.health import probe_all_services
from shanaya_api.api.v1.admin.knowledge import _load_approvals, _load_staged_eval_items
from shanaya_api.auth.admin_security import AdminIdentity, require_admin
from shanaya_api.db.models import (
    AdminAuditLog,
    CatalogMedia,
    Conversation,
    CreditLedger,
    CreditWallet,
    EmailOutbox,
    Generation,
    MediaFavorite,
    MediaUnlock,
    MembershipSubscription,
    Message,
    PaymentOrder,
    Release,
    ReleaseReminder,
    User,
    UserSecurityEvent,
    utcnow,
)
from shanaya_api.discover_feed import is_post_visible_to_public, load_discover_posts
from shanaya_api.schemas.admin import AdminDashboardOutput

router = APIRouter()


@router.get("/dashboard", response_model=AdminDashboardOutput)
async def admin_dashboard(request: Request, admin: AdminIdentity = Depends(require_admin("dashboard:read"))):
    now = utcnow()
    since_24h = now - timedelta(hours=24)
    since_7d = now - timedelta(days=7)
    since_30d = now - timedelta(days=30)

    async with request.app.state.resources.sessions() as db:
        u_total = (await db.scalar(select(func.count(User.id)))) or 0
        u_active = (await db.scalar(select(func.count(User.id)).where(User.status == "active"))) or 0
        u_pending = (await db.scalar(select(func.count(User.id)).where(User.status == "pending_verification"))) or 0
        u_deact = (await db.scalar(select(func.count(User.id)).where(User.status.in_(("deactivated", "deletion_pending"))))) or 0
        u_verified = (await db.scalar(select(func.count(User.id)).where(User.email_verified_at.is_not(None)))) or 0
        signups_today = (await db.scalar(select(func.count(User.id)).where(User.created_at >= since_24h))) or 0
        signups_7d = (await db.scalar(select(func.count(User.id)).where(User.created_at >= since_7d))) or 0
        active_users_24h = (await db.scalar(select(func.count(User.id)).where(User.last_seen_at >= since_24h))) or 0
        wau_7d = (await db.scalar(select(func.count(User.id)).where(User.last_seen_at >= since_7d))) or 0
        mau_30d = (await db.scalar(select(func.count(User.id)).where(User.last_seen_at >= since_30d))) or 0
        high_risk_users = (await db.scalar(select(func.count(User.id)).where(User.risk_score >= 40))) or 0
        frozen_bonus_users = (await db.scalar(select(func.count(User.id)).where(User.bonus_frozen == True))) or 0  # noqa: E712

        messages_today = (await db.scalar(select(func.count(Message.id)).where(Message.created_at >= since_24h))) or 0
        generations_today = (await db.scalar(select(func.count(Generation.id)).where(Generation.created_at >= since_24h))) or 0
        generations_completed_24h = (await db.scalar(select(func.count(Generation.id)).where(Generation.created_at >= since_24h, Generation.status == "completed"))) or 0
        generations_failed_24h = (await db.scalar(select(func.count(Generation.id)).where(Generation.created_at >= since_24h, Generation.status == "failed"))) or 0

        revenue_total_minor = int(
            (await db.scalar(select(func.coalesce(func.sum(PaymentOrder.amount_minor), 0)).where(PaymentOrder.status == "succeeded"))) or 0
        )
        revenue_today_minor = int(
            (await db.scalar(select(func.coalesce(func.sum(PaymentOrder.amount_minor), 0)).where(PaymentOrder.status == "succeeded", PaymentOrder.created_at >= since_24h))) or 0
        )
        revenue_7d_minor = int(
            (await db.scalar(select(func.coalesce(func.sum(PaymentOrder.amount_minor), 0)).where(PaymentOrder.status == "succeeded", PaymentOrder.created_at >= since_7d))) or 0
        )
        revenue_30d_minor = int(
            (await db.scalar(select(func.coalesce(func.sum(PaymentOrder.amount_minor), 0)).where(PaymentOrder.status == "succeeded", PaymentOrder.created_at >= since_30d))) or 0
        )
        payments_succeeded = (await db.scalar(select(func.count(PaymentOrder.id)).where(PaymentOrder.status == "succeeded"))) or 0
        payments_failed = (await db.scalar(select(func.count(PaymentOrder.id)).where(PaymentOrder.status == "failed"))) or 0

        credits_in_circulation = int(
            (await db.scalar(select(func.coalesce(func.sum(CreditWallet.balance), 0)))) or 0
        )
        credits_burned_7d = abs(int(
            (await db.scalar(select(func.coalesce(func.sum(CreditLedger.amount), 0)).where(CreditLedger.amount < 0, CreditLedger.created_at >= since_7d))) or 0
        ))

        moments_unlocks_total = (await db.scalar(select(func.count(MediaUnlock.id)))) or 0
        moments_favorites_total = (await db.scalar(select(func.count(MediaFavorite.id)))) or 0
        emails_pending = (await db.scalar(select(func.count(EmailOutbox.id)))) or 0
        failed_admin_logins_24h = (await db.scalar(select(func.count(AdminAuditLog.id)).where(AdminAuditLog.created_at >= since_24h, AdminAuditLog.action.ilike("%failed%")))) or 0
        rate_limit_events_24h = (await db.scalar(select(func.count(UserSecurityEvent.id)).where(UserSecurityEvent.created_at >= since_24h, UserSecurityEvent.event_type == "rate_limit_429"))) or 0

        # Live Knowledge metrics
        k_total_sources = 0
        k_variants = 0
        k_drafts = 0
        k_published = 0
        try:
            approvals = await _load_approvals(db)
            k_items = _load_staged_eval_items(approvals)
            k_total_sources = sum(1 for i in k_items if i.source_type == "pilot_canonical")
            k_variants = sum(1 for i in k_items if i.source_type == "variant")
            k_drafts = sum(1 for i in k_items if not i.approved)
            k_published = sum(1 for i in k_items if i.approved)
        except Exception:
            pass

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

    discover_pub = 0
    try:
        discover_pub = sum(
            1 for p in load_discover_posts(request.app.state.settings.media_storage_dir)
            if is_post_visible_to_public(p)
        )
    except Exception:
        pass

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
        knowledge_total_sources=k_total_sources,
        knowledge_variants=k_variants,
        knowledge_drafts=k_drafts,
        knowledge_published=k_published,
        jobs_pending_reminders=rem_pending,
        jobs_failed_reminders=rem_failed,
        services=services,
        recent_activity=recent_activity,
        signups_today=int(signups_today),
        signups_7d=int(signups_7d),
        active_users_24h=int(active_users_24h),
        messages_today=int(messages_today),
        generations_today=int(generations_today),
        revenue_total_minor=revenue_total_minor,
        revenue_7d_minor=revenue_7d_minor,
        payments_succeeded=int(payments_succeeded),
        payments_failed=int(payments_failed),
        high_risk_users=int(high_risk_users),
        frozen_bonus_users=int(frozen_bonus_users),
        discover_posts_published=int(discover_pub),
        wau_7d=int(wau_7d),
        mau_30d=int(mau_30d),
        email_verification_rate=round((u_verified / u_total) * 100.0, 1) if u_total else 0.0,
        revenue_today_minor=revenue_today_minor,
        revenue_30d_minor=revenue_30d_minor,
        credits_in_circulation=credits_in_circulation,
        credits_burned_7d=credits_burned_7d,
        moments_unlocks_total=int(moments_unlocks_total),
        moments_favorites_total=int(moments_favorites_total),
        generations_completed_24h=int(generations_completed_24h),
        generations_failed_24h=int(generations_failed_24h),
        emails_pending=int(emails_pending),
        failed_admin_logins_24h=int(failed_admin_logins_24h),
        rate_limit_events_24h=int(rate_limit_events_24h),
    )
