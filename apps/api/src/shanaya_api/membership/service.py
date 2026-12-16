from datetime import timedelta
from uuid import uuid4

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from shanaya_api.db.models import (CatalogMedia, MediaUnlock, MembershipEvent,
                                   MembershipSubscription, utcnow)
from shanaya_api.membership.plans import DEFAULT_CATALOG, PlanCatalog, effective_plan
from shanaya_api.schemas.membership import MembershipOutput, PlanOutput, UsageOutput


def plan_output(plan):
    return PlanOutput(code=plan.code, name=plan.label, price_inr_example=plan.price_inr,
                      photo_unlocks_per_period=plan.photos,
                      video_unlocks_per_period=plan.videos, features=list(plan.features))


async def ensure_subscription(db: AsyncSession, owner_id, *, lock=False):
    query = select(MembershipSubscription).where(MembershipSubscription.user_id == owner_id)
    if lock:
        query = query.with_for_update()
    subscription = await db.scalar(query)
    now = utcnow()
    if subscription is None:
        subscription = MembershipSubscription(user_id=owner_id, plan_code="free", status="active",
            payment_status="not_required", current_period_start=now,
            current_period_end=now + timedelta(days=30), updated_at=now)
        db.add(subscription)
        await db.flush()
        return subscription
    if subscription.plan_code != "free" and subscription.current_period_end <= now:
        old_plan = subscription.plan_code
        subscription.plan_code = "free"
        subscription.status = "expired"
        subscription.payment_status = "not_required"
        subscription.cancel_at_period_end = False
        subscription.current_period_start = now
        subscription.current_period_end = now + timedelta(days=30)
        subscription.updated_at = now
        db.add(MembershipEvent(owner_id=owner_id, client_event_id=uuid4(), event_type="expired",
            from_plan=old_plan, to_plan="free", payment_status="not_required", created_at=now))
        await db.flush()
    return subscription


async def usage_for(db: AsyncSession, owner_id, subscription, plan=None,
                    catalog: PlanCatalog = DEFAULT_CATALOG) -> UsageOutput:
    plan = plan or effective_plan(subscription, catalog)
    base = (MediaUnlock.owner_id == owner_id,
            MediaUnlock.period_start == subscription.current_period_start)
    photos = await db.scalar(select(func.count()).select_from(MediaUnlock).join(
        CatalogMedia, CatalogMedia.id == MediaUnlock.media_id).where(*base, CatalogMedia.kind == "photo"))
    videos = await db.scalar(select(func.count()).select_from(MediaUnlock).join(
        CatalogMedia, CatalogMedia.id == MediaUnlock.media_id).where(*base, CatalogMedia.kind == "video"))
    return UsageOutput(photos_used=photos or 0, videos_used=videos or 0,
                       photos_limit=plan.photos, videos_limit=plan.videos)


async def membership_output(db: AsyncSession, subscription, owner_id, simulator_enabled: bool,
                            catalog: PlanCatalog = DEFAULT_CATALOG):
    plan = effective_plan(subscription, catalog)
    return MembershipOutput(recorded_plan=subscription.plan_code, plan=plan_output(plan),
        status=subscription.status, payment_status=subscription.payment_status,
        current_period_start=subscription.current_period_start,
        current_period_end=subscription.current_period_end,
        cancel_at_period_end=subscription.cancel_at_period_end,
        usage=await usage_for(db, owner_id, subscription, plan, catalog),
        billing_simulator_enabled=simulator_enabled)


async def subscription_event(db, owner_id, event_id):
    return await db.scalar(select(MembershipEvent).where(
        MembershipEvent.owner_id == owner_id,
        MembershipEvent.client_event_id == event_id))


def event(db, owner_id, event_id, kind, before, after, payment_status):
    db.add(MembershipEvent(owner_id=owner_id, client_event_id=event_id,
        event_type=kind, from_plan=before, to_plan=after,
        payment_status=payment_status, created_at=utcnow()))


def current_plan_code(subscription, catalog: PlanCatalog = DEFAULT_CATALOG):
    return effective_plan(subscription, catalog).code
