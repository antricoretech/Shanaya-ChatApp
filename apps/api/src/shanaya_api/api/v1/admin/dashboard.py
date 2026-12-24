"""Admin dashboard summary endpoint (Executive Command Center / Control Tower)."""
from __future__ import annotations

from datetime import timedelta
from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import func, select, text

from shanaya_api.api.v1.admin.health import probe_all_services
from shanaya_api.api.v1.admin.knowledge import _load_approvals, _load_staged_eval_items
from shanaya_api.auth.admin_security import AdminIdentity, require_admin
from shanaya_api.core.infra_telemetry import collect_server_infra_health, get_api_monitor_snapshot
from shanaya_api.db.models import (
    AdminAuditLog,
    AppRuntimeSetting,
    CatalogMedia,
    CreditLedger,
    CreditWallet,
    EmailDeliveryLog,
    EmailOutbox,
    Generation,
    ImageGenerationEvent,
    LlmProviderEvent,
    MediaFavorite,
    MediaUnlock,
    MembershipSubscription,
    MemoryExtractionLog,
    MemoryRetrievalDiagnostic,
    Message,
    OtpChallenge,
    PaymentOrder,
    Release,
    ReleaseReminder,
    ResponseIssue,
    User,
    UserSecurityEvent,
    utcnow,
)
from shanaya_api.discover_feed import is_post_visible_to_public, load_discover_posts
from shanaya_api.inference.image_gen import get_pixverse_queue_snapshot
from shanaya_api.inference.key_pool import (
    load_llm_pool_from_db,
    peek_routing_decision,
    serialize_pool_for_admin,
)
from shanaya_api.schemas.admin import AdminDashboardOutput

router = APIRouter()


def _bucket_label(dt: Any, hourly: bool) -> tuple[str, str]:
    if hourly:
        key = dt.strftime("%Y-%m-%d %H:00")
        lbl = dt.strftime("%H:00")
        return key, lbl
    key = dt.strftime("%Y-%m-%d")
    lbl = dt.strftime("%d %b")
    return key, lbl


@router.get("/dashboard", response_model=AdminDashboardOutput)
async def admin_dashboard(
    request: Request,
    window: str = Query("7d", pattern="^(24h|7d|30d)$"),
    admin: AdminIdentity = Depends(require_admin("dashboard:read")),
):
    now = utcnow()
    since_24h = now - timedelta(hours=24)
    since_7d = now - timedelta(days=7)
    since_30d = now - timedelta(days=30)
    since_window = since_24h if window == "24h" else (since_30d if window == "30d" else since_7d)
    settings = request.app.state.settings

    async with request.app.state.resources.sessions() as db:
        u_total = (await db.scalar(select(func.count(User.id)))) or 0
        u_active = (await db.scalar(select(func.count(User.id)).where(User.status == "active"))) or 0
        u_pending = (await db.scalar(select(func.count(User.id)).where(User.status == "pending_verification"))) or 0
        u_deact = (await db.scalar(select(func.count(User.id)).where(User.status.in_(("deactivated", "deletion_pending"))))) or 0
        u_verified = (await db.scalar(select(func.count(User.id)).where(User.email_verified_at.is_not(None)))) or 0
        signups_today = (await db.scalar(select(func.count(User.id)).where(User.created_at >= since_24h))) or 0
        signups_7d = (await db.scalar(select(func.count(User.id)).where(User.created_at >= since_7d))) or 0
        since_10m = now - timedelta(minutes=10)
        active_users_24h = (await db.scalar(select(func.count(User.id)).where(User.last_seen_at >= since_24h))) or 0
        online_now = (await db.scalar(select(func.count(User.id)).where(User.last_seen_at >= since_10m))) or 0
        active_streams = (
            await db.scalar(
                select(func.count(Generation.id)).where(
                    Generation.status.in_(("queued", "running", "streaming")),
                    Generation.created_at >= since_10m,
                )
            )
        ) or 0
        wau_7d = (await db.scalar(select(func.count(User.id)).where(User.last_seen_at >= since_7d))) or 0
        mau_30d = (await db.scalar(select(func.count(User.id)).where(User.last_seen_at >= since_30d))) or 0
        high_risk_users = (await db.scalar(select(func.count(User.id)).where(User.risk_score >= 40))) or 0
        frozen_bonus_users = (await db.scalar(select(func.count(User.id)).where(User.bonus_frozen == True))) or 0  # noqa: E712

        messages_today = (await db.scalar(select(func.count(Message.id)).where(Message.created_at >= since_24h))) or 0
        user_messages_today = (
            await db.scalar(select(func.count(Message.id)).where(Message.created_at >= since_24h, Message.role == "user"))
        ) or 0
        generations_today = (await db.scalar(select(func.count(ImageGenerationEvent.id)).where(ImageGenerationEvent.created_at >= since_24h))) or 0
        generations_completed_24h = (await db.scalar(select(func.count(ImageGenerationEvent.id)).where(ImageGenerationEvent.created_at >= since_24h, ImageGenerationEvent.status == "completed"))) or 0
        generations_failed_24h = (await db.scalar(select(func.count(ImageGenerationEvent.id)).where(ImageGenerationEvent.created_at >= since_24h, ImageGenerationEvent.status != "completed"))) or 0
        image_credits_24h = abs(int(
            (await db.scalar(
                select(func.coalesce(func.sum(CreditLedger.amount), 0)).where(
                    CreditLedger.action_type == "image_request",
                    CreditLedger.amount < 0,
                    CreditLedger.created_at >= since_24h,
                )
            )) or 0
        ))
        image_credits_total = abs(int(
            (await db.scalar(
                select(func.coalesce(func.sum(CreditLedger.amount), 0)).where(
                    CreditLedger.action_type == "image_request",
                    CreditLedger.amount < 0,
                )
            )) or 0
        ))

        revenue_total_minor = int(
            (await db.scalar(select(func.coalesce(func.sum(PaymentOrder.amount_minor), 0)).where(PaymentOrder.status == "completed"))) or 0
        )
        revenue_today_minor = int(
            (await db.scalar(select(func.coalesce(func.sum(PaymentOrder.amount_minor), 0)).where(PaymentOrder.status == "completed", PaymentOrder.created_at >= since_24h))) or 0
        )
        revenue_7d_minor = int(
            (await db.scalar(select(func.coalesce(func.sum(PaymentOrder.amount_minor), 0)).where(PaymentOrder.status == "completed", PaymentOrder.created_at >= since_7d))) or 0
        )
        revenue_30d_minor = int(
            (await db.scalar(select(func.coalesce(func.sum(PaymentOrder.amount_minor), 0)).where(PaymentOrder.status == "completed", PaymentOrder.created_at >= since_30d))) or 0
        )
        payments_succeeded = (await db.scalar(select(func.count(PaymentOrder.id)).where(PaymentOrder.status == "completed"))) or 0
        payments_failed = (await db.scalar(select(func.count(PaymentOrder.id)).where(PaymentOrder.status == "failed"))) or 0
        payments_failed_24h = (
            await db.scalar(select(func.count(PaymentOrder.id)).where(PaymentOrder.status == "failed", PaymentOrder.created_at >= since_24h))
        ) or 0

        credits_in_circulation = int(
            (await db.scalar(select(func.coalesce(func.sum(CreditWallet.balance), 0)))) or 0
        )
        credits_sold_total = int(
            (
                await db.scalar(
                    select(func.coalesce(func.sum(CreditLedger.amount), 0)).where(
                        CreditLedger.amount > 0,
                        CreditLedger.source == "payment",
                    )
                )
            )
            or 0
        )
        credits_burned_7d = abs(int(
            (await db.scalar(select(func.coalesce(func.sum(CreditLedger.amount), 0)).where(CreditLedger.amount < 0, CreditLedger.created_at >= since_7d))) or 0
        ))

        moments_unlocks_total = (await db.scalar(select(func.count(MediaUnlock.id)))) or 0
        moments_favorites_total = (await db.scalar(select(func.count(MediaFavorite.id)))) or 0
        emails_pending = (await db.scalar(select(func.count(EmailOutbox.id)))) or 0
        failed_admin_logins_24h = (await db.scalar(select(func.count(AdminAuditLog.id)).where(AdminAuditLog.created_at >= since_24h, AdminAuditLog.action.ilike("%failed%")))) or 0
        rate_limit_events_24h = (await db.scalar(select(func.count(UserSecurityEvent.id)).where(UserSecurityEvent.created_at >= since_24h, UserSecurityEvent.event_type == "rate_limit_429"))) or 0

        # Email & OTP 24h health
        emails_sent_24h = (
            await db.scalar(
                select(func.count(EmailDeliveryLog.id)).where(
                    EmailDeliveryLog.created_at >= since_24h,
                    EmailDeliveryLog.status == "accepted",
                )
            )
        ) or 0
        emails_failed_24h = (
            await db.scalar(
                select(func.count(EmailDeliveryLog.id)).where(
                    EmailDeliveryLog.created_at >= since_24h,
                    EmailDeliveryLog.status == "failed",
                )
            )
        ) or 0
        otp_verified_24h = (
            await db.scalar(
                select(func.count(OtpChallenge.id)).where(
                    OtpChallenge.created_at >= since_24h,
                    OtpChallenge.verified_at.is_not(None),
                )
            )
        ) or 0
        otp_failed_24h = (
            await db.scalar(
                select(func.count(OtpChallenge.id)).where(
                    OtpChallenge.created_at >= since_24h,
                    OtpChallenge.delivery_status == "failed",
                )
            )
        ) or 0

        smtp_row = await db.get(AppRuntimeSetting, "smtp_config")
        smtp_cfg = smtp_row.value_json if smtp_row and isinstance(smtp_row.value_json, dict) else {}
        smtp_host = str(smtp_cfg.get("host") or settings.smtp_host or "").strip()
        smtp_configured = bool(smtp_host and smtp_host != "127.0.0.1") or bool(settings.smtp_password)

        # AI Providers & Routing Control Tower summary
        raw_pool = await load_llm_pool_from_db(db, settings)
        serialized_accounts = serialize_pool_for_admin(raw_pool)
        next_up_queue = peek_routing_decision(settings)
        next_up = next((x for x in next_up_queue if x.get("state") == "ready"), None)
        enabled_accounts = [a for a in serialized_accounts if a.get("enabled")]
        healthy_keys = sum(1 for a in enabled_accounts if not a.get("in_cooldown") and not a.get("low_quota"))
        cooldown_keys = sum(1 for a in enabled_accounts if a.get("in_cooldown"))
        low_quota_keys = sum(1 for a in enabled_accounts if a.get("low_quota"))

        llm_events_window = (
            await db.scalars(
                select(LlmProviderEvent)
                .where(LlmProviderEvent.created_at >= since_window)
                .order_by(LlmProviderEvent.created_at.desc())
                .limit(2000)
            )
        ).all()
        calls_window = len(llm_events_window)
        failovers_window = sum(1 for ev in llm_events_window if ev.is_failover)
        latencies = sorted(
            int(ev.latency_ms)
            for ev in llm_events_window
            if ev.outcome == "ok" and ev.latency_ms is not None
        )
        p95_latency_ms = latencies[min(len(latencies) - 1, int(len(latencies) * 0.95))] if latencies else None

        oa_anchor_row = await db.get(AppRuntimeSetting, "openai_balance_anchor")
        oa_anchor = oa_anchor_row.value_json if oa_anchor_row and isinstance(oa_anchor_row.value_json, dict) else None
        oa_costs_row = await db.get(AppRuntimeSetting, "openai_costs_cache")
        oa_costs = oa_costs_row.value_json if oa_costs_row and isinstance(oa_costs_row.value_json, dict) else None
        openai_balance_usd: float | None = None
        if oa_anchor and oa_anchor.get("balance_usd") is not None:
            anchor_bal = float(oa_anchor["balance_usd"])
            anchor_spend = float(oa_anchor.get("spend_at_anchor") or 0.0)
            current_spend = float(oa_costs.get("month_spend_usd") or anchor_spend) if oa_costs else anchor_spend
            openai_balance_usd = round(max(0.0, anchor_bal - max(0.0, current_spend - anchor_spend)), 2)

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

        # Trends across window
        hourly = window == "24h"
        steps = 24 if hourly else (30 if window == "30d" else 7)
        buckets: dict[str, dict[str, Any]] = {}
        for i in range(steps - 1, -1, -1):
            dt = now - (timedelta(hours=i) if hourly else timedelta(days=i))
            bkey, blabel = _bucket_label(dt, hourly)
            buckets[bkey] = {
                "key": bkey,
                "label": blabel,
                "signups": 0,
                "messages": 0,
                "revenue_minor": 0,
                "ai_failovers": 0,
            }

        for row_dt in (await db.scalars(select(User.created_at).where(User.created_at >= since_window))).all():
            bkey, _ = _bucket_label(row_dt, hourly)
            if bkey in buckets:
                buckets[bkey]["signups"] += 1

        for row_dt in (await db.scalars(select(Message.created_at).where(Message.created_at >= since_window))).all():
            bkey, _ = _bucket_label(row_dt, hourly)
            if bkey in buckets:
                buckets[bkey]["messages"] += 1

        for amt, row_dt in (
            await db.execute(
                select(PaymentOrder.amount_minor, PaymentOrder.created_at).where(
                    PaymentOrder.status == "completed",
                    PaymentOrder.created_at >= since_window,
                )
            )
        ).all():
            bkey, _ = _bucket_label(row_dt, hourly)
            if bkey in buckets:
                buckets[bkey]["revenue_minor"] += int(amt or 0)

        for ev in llm_events_window:
            if ev.is_failover or ev.outcome != "ok":
                bkey, _ = _bucket_label(ev.created_at, hourly)
                if bkey in buckets:
                    buckets[bkey]["ai_failovers"] += 1

        trends = list(buckets.values())

        # Live Feeds (4 tabs)
        recent_logs = (await db.execute(
            select(AdminAuditLog)
            .order_by(AdminAuditLog.created_at.desc())
            .limit(12)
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

        ai_feed_rows = (
            await db.scalars(
                select(LlmProviderEvent)
                .where((LlmProviderEvent.is_failover == True) | (LlmProviderEvent.outcome != "ok"))  # noqa: E712
                .order_by(LlmProviderEvent.created_at.desc())
                .limit(12)
            )
        ).all()
        ai_events_feed = [
            {
                "id": str(ev.id),
                "provider": ev.provider,
                "account_label": ev.account_label,
                "model": ev.model,
                "outcome": ev.outcome,
                "is_failover": ev.is_failover,
                "status_code": ev.status_code,
                "error_message": (ev.error_message or "")[:120],
                "created_at": ev.created_at.isoformat(),
            }
            for ev in ai_feed_rows
        ]

        sec_rows = (
            await db.scalars(
                select(UserSecurityEvent)
                .order_by(UserSecurityEvent.created_at.desc())
                .limit(12)
            )
        ).all()
        security_events_feed = [
            {
                "id": str(ev.id),
                "event_type": ev.event_type,
                "severity": "high" if (ev.risk_delta or 0) >= 25 else ("medium" if (ev.risk_delta or 0) >= 10 else "low"),
                "user_id": str(ev.user_id) if ev.user_id else None,
                "created_at": ev.created_at.isoformat(),
            }
            for ev in sec_rows
        ]

        pay_rows = (
            await db.execute(
                select(PaymentOrder, User.email)
                .join(User, User.id == PaymentOrder.user_id)
                .order_by(PaymentOrder.created_at.desc())
                .limit(12)
            )
        ).all()
        recent_payments_feed = [
            {
                "id": str(order.id),
                "user_email": email,
                "provider": order.provider,
                "order_kind": order.order_kind,
                "amount_minor": order.amount_minor,
                "currency": order.currency,
                "status": order.status,
                "created_at": order.created_at.isoformat(),
            }
            for order, email in pay_rows
        ]

    discover_pub = 0
    try:
        discover_pub = sum(
            1 for p in load_discover_posts(settings.media_storage_dir)
            if is_post_visible_to_public(p)
        )
    except Exception:
        pass

    services = await probe_all_services(request)

    # Build unified actionable alerts
    alerts: list[dict[str, Any]] = []
    if len(enabled_accounts) > 0 and healthy_keys == 0:
        alerts.append({
            "id": "ai_all_down",
            "severity": "critical",
            "title": "All enabled AI provider keys are in cooldown or exhausted",
            "detail": f"{cooldown_keys} in cooldown · {low_quota_keys} low-quota skipped",
            "href": "/admin/ai-providers",
            "action_label": "Open AI Control Tower",
        })
    elif cooldown_keys > 0 or low_quota_keys > 0:
        alerts.append({
            "id": "ai_degraded",
            "severity": "warning",
            "title": f"{cooldown_keys + low_quota_keys} AI key(s) temporarily bypassed",
            "detail": f"{healthy_keys}/{len(enabled_accounts)} enabled keys healthy",
            "href": "/admin/ai-providers",
            "action_label": "Inspect Keys",
        })

    if openai_balance_usd is not None and openai_balance_usd < 2.0:
        alerts.append({
            "id": "openai_low_balance",
            "severity": "warning",
            "title": f"OpenAI prepaid balance low (${openai_balance_usd:.2f} left)",
            "detail": "Top up OpenAI credits or update balance anchor in AI Providers.",
            "href": "/admin/ai-providers",
            "action_label": "Manage Billing",
        })

    if emails_failed_24h > 0:
        alerts.append({
            "id": "email_failures",
            "severity": "warning",
            "title": f"{emails_failed_24h} transactional email(s) failed in the last 24h",
            "detail": f"{emails_sent_24h} accepted · Check SMTP diagnostics and delivery logs.",
            "href": "/admin/email",
            "action_label": "Inspect Email Logs",
        })

    if payments_failed_24h > 0:
        alerts.append({
            "id": "payments_failed",
            "severity": "warning",
            "title": f"{payments_failed_24h} payment order(s) failed in the last 24h",
            "detail": "Review Cashfree order status and webhook logs.",
            "href": "/admin/payments",
            "action_label": "View Payments",
        })

    if high_risk_users > 0 or failed_admin_logins_24h > 0 or rem_failed > 0:
        parts = []
        if high_risk_users > 0:
            parts.append(f"{high_risk_users} high-risk user(s)")
        if failed_admin_logins_24h > 0:
            parts.append(f"{failed_admin_logins_24h} failed admin login(s)")
        if rem_failed > 0:
            parts.append(f"{rem_failed} failed job(s)")
        alerts.append({
            "id": "security_jobs",
            "severity": "warning",
            "title": "Security or background job attention needed",
            "detail": " · ".join(parts),
            "href": "/admin/users" if high_risk_users > 0 else "/admin/jobs",
            "action_label": "Review",
        })

    payment_mode = "Local Billing Simulator" if settings.billing_simulator_enabled else "Cashfree"
    infra_health = collect_server_infra_health()
    api_monitor = get_api_monitor_snapshot()
    if infra_health.get("disk_percent", 0) >= 85:
        alerts.append({
            "id": "disk_high",
            "severity": "critical" if infra_health["disk_percent"] >= 92 else "warning",
            "title": f"Root disk usage is at {infra_health['disk_percent']}% ({infra_health['disk_free_gb']} GB free)",
            "detail": "Clean up old logs, Docker caches, or media backups before disk fills.",
            "href": "/admin/health",
            "action_label": "System Health",
        })
    vip_subscribers = int(memberships.get("Premium", 0)) + int(memberships.get("Premium Plus", 0))

    async with request.app.state.resources.sessions() as db2:
        conv_gens_total = (await db2.scalar(select(func.count(Generation.id)))) or 0
        conv_gens_failed = (await db2.scalar(select(func.count(Generation.id)).where(Generation.status == "failed"))) or 0
        unexpected_refusals = (
            await db2.scalar(select(func.coalesce(func.sum(ResponseIssue.occurrence_count), 0)).where(ResponseIssue.category == "unexpected_refusal"))
        ) or 0
        provider_refusals = (
            await db2.scalar(select(func.coalesce(func.sum(ResponseIssue.occurrence_count), 0)).where(ResponseIssue.category == "provider_refusal"))
        ) or 0
        repeated_fallbacks = (
            await db2.scalar(select(func.coalesce(func.sum(ResponseIssue.occurrence_count), 0)).where(ResponseIssue.category == "repeated_fallback"))
        ) or 0
        open_high_issues = (
            await db2.scalar(select(func.count(ResponseIssue.id)).where(ResponseIssue.status.in_(("open", "investigating")), ResponseIssue.severity.in_(("high", "critical"))))
        ) or 0
        open_issues_total = (
            await db2.scalar(select(func.count(ResponseIssue.id)).where(ResponseIssue.status.in_(("open", "investigating"))))
        ) or 0
        resolved_issues_total = (
            await db2.scalar(select(func.count(ResponseIssue.id)).where(ResponseIssue.status.in_(("resolved", "false_positive", "expected_behavior"))))
        ) or 0
        mem_ext_failures = (
            await db2.scalar(select(func.count(MemoryExtractionLog.id)).where(MemoryExtractionLog.status == "failed"))
        ) or 0
        mem_ret_degraded = (
            await db2.scalar(select(func.count(MemoryRetrievalDiagnostic.id)).where(MemoryRetrievalDiagnostic.degraded_reason.is_not(None)))
        ) or 0

    ai_conv_health = {
        "total_generations": int(conv_gens_total),
        "failed_generations": int(conv_gens_failed),
        "unexpected_refusals": int(unexpected_refusals),
        "unexpected_refusal_rate": round((int(unexpected_refusals) / max(1, int(conv_gens_total))) * 100.0, 2) if conv_gens_total else 0.0,
        "provider_refusals": int(provider_refusals),
        "provider_refusal_rate": round((int(provider_refusals) / max(1, int(conv_gens_total))) * 100.0, 2) if conv_gens_total else 0.0,
        "open_high_severity_issues": int(open_high_issues),
        "open_issues_total": int(open_issues_total),
        "resolved_issues_total": int(resolved_issues_total),
        "repeated_fallbacks": int(repeated_fallbacks),
        "memory_failures": int(mem_ext_failures) + int(mem_ret_degraded),
    }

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
        user_messages_today=int(user_messages_today),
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
        window=window,
        payment_mode=payment_mode,
        alerts=alerts,
        ai_summary={
            "next_up": next_up,
            "routing_mode": getattr(settings, "llm_routing_mode", "smart_round_robin"),
            "healthy_keys": healthy_keys,
            "total_keys": len(enabled_accounts),
            "cooldown_keys": cooldown_keys,
            "low_quota_keys": low_quota_keys,
            "calls_window": calls_window,
            "failovers_window": failovers_window,
            "p95_latency_ms": p95_latency_ms,
            "openai_balance_usd": openai_balance_usd,
        },
        email_auth_summary={
            "verified_users": u_verified,
            "unverified_users": max(0, u_total - u_verified),
            "emails_sent_24h": emails_sent_24h,
            "emails_failed_24h": emails_failed_24h,
            "otp_verified_24h": otp_verified_24h,
            "otp_failed_24h": otp_failed_24h,
            "smtp_configured": smtp_configured,
            "smtp_host": smtp_host or "Not configured",
        },
        trends=trends,
        live_feeds={
            "ai_events": ai_events_feed,
            "security_events": security_events_feed,
            "recent_payments": recent_payments_feed,
        },
        online_now=int(online_now),
        active_streams=int(active_streams),
        vip_subscribers=vip_subscribers,
        credits_sold_total=credits_sold_total,
        infra_health=infra_health,
        api_monitor=api_monitor,
        ai_conversation_health=ai_conv_health,
        image_summary={
            "mode": getattr(settings, "image_provider_mode", "disabled"),
            "model": getattr(settings, "pixverse_image_model", "seedream-4.0"),
            "relax_mode": bool(getattr(settings, "pixverse_relax_mode", True)),
            "requested_24h": int(generations_today),
            "completed_24h": int(generations_completed_24h),
            "failed_24h": int(generations_failed_24h),
            "credits_24h": image_credits_24h,
            "credits_total": image_credits_total,
            "queue": get_pixverse_queue_snapshot(),
        },
    )
