from datetime import timedelta
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select

from shanaya_api.auth.sessions import authenticated, lock_identity, mutation
from shanaya_api.core.errors import ApiError
from shanaya_api.db.models import CatalogMedia, MediaUnlock, utcnow
from shanaya_api.membership.plans import effective_plan
from shanaya_api.membership.service import (ensure_subscription, event,
    membership_output, plan_output, subscription_event, usage_for)
from shanaya_api.schemas.membership import (MediaUnlockOutput, MembershipPlansOutput,
    MembershipOutput, SimulatorEventInput, SimulatorSwitchInput)

router = APIRouter(prefix="/membership", tags=["Membership and local billing simulator"])


def simulator_only(request: Request):
    if not request.app.state.settings.billing_simulator_enabled:
        raise ApiError(403, "billing_simulator_disabled", "The local billing simulator is not enabled.")


@router.get("/plans", response_model=MembershipPlansOutput)
async def plans(request: Request):
    return MembershipPlansOutput(plans=[plan_output(plan) for plan in request.app.state.plan_catalog.plans],
                                 billing_simulator_enabled=request.app.state.settings.billing_simulator_enabled)


@router.get("/me", response_model=MembershipOutput)
async def current_membership(request: Request, identity=Depends(authenticated)):
    async with request.app.state.resources.sessions() as db, db.begin():
        await lock_identity(db, identity, request.app.state.settings)
        subscription = await ensure_subscription(db, identity.user_id, lock=True)
        return await membership_output(db, subscription, identity.user_id,
                                       request.app.state.settings.billing_simulator_enabled,
                                       request.app.state.plan_catalog)


@router.post("/simulator/switch", response_model=MembershipOutput)
async def simulator_switch(body: SimulatorSwitchInput, request: Request,
                           identity=Depends(mutation)):
    simulator_only(request)
    async with request.app.state.resources.sessions() as db, db.begin():
        await lock_identity(db, identity, request.app.state.settings)
        subscription = await ensure_subscription(db, identity.user_id, lock=True)
        prior = await subscription_event(db, identity.user_id, body.client_event_id)
        if prior is None:
            before = subscription.plan_code
            plan = request.app.state.plan_catalog.by_code[body.plan_code]
            now = utcnow()
            subscription.plan_code = plan.code
            subscription.status = "active"
            subscription.payment_status = "not_required" if plan.code == "free" else "simulated_success"
            subscription.current_period_start = now
            subscription.current_period_end = now + timedelta(days=30)
            subscription.cancel_at_period_end = False
            subscription.updated_at = now
            event(db, identity.user_id, body.client_event_id, "simulated_checkout", before,
                  plan.code, subscription.payment_status)
        return await membership_output(db, subscription, identity.user_id,
                                       request.app.state.settings.billing_simulator_enabled,
                                       request.app.state.plan_catalog)


@router.post("/simulator/payment-failure", response_model=MembershipOutput)
async def simulator_payment_failure(body: SimulatorEventInput, request: Request,
                                    identity=Depends(mutation)):
    simulator_only(request)
    async with request.app.state.resources.sessions() as db, db.begin():
        await lock_identity(db, identity, request.app.state.settings)
        subscription = await ensure_subscription(db, identity.user_id, lock=True)
        prior = await subscription_event(db, identity.user_id, body.client_event_id)
        if prior is None:
            if subscription.plan_code == "free" or subscription.status != "active":
                raise ApiError(409, "membership_transition_invalid", "There is no active simulated paid plan to fail.")
            before = subscription.plan_code
            subscription.status = "past_due"
            subscription.payment_status = "simulated_failure"
            subscription.updated_at = utcnow()
            event(db, identity.user_id, body.client_event_id, "simulated_payment_failure",
                  before, before, subscription.payment_status)
        return await membership_output(db, subscription, identity.user_id,
                                       request.app.state.settings.billing_simulator_enabled,
                                       request.app.state.plan_catalog)


@router.post("/simulator/payment-success", response_model=MembershipOutput)
async def simulator_payment_success(body: SimulatorEventInput, request: Request,
                                    identity=Depends(mutation)):
    simulator_only(request)
    async with request.app.state.resources.sessions() as db, db.begin():
        await lock_identity(db, identity, request.app.state.settings)
        subscription = await ensure_subscription(db, identity.user_id, lock=True)
        prior = await subscription_event(db, identity.user_id, body.client_event_id)
        if prior is None:
            if subscription.plan_code == "free" or subscription.status != "past_due":
                raise ApiError(409, "membership_transition_invalid", "There is no failed simulated payment to recover.")
            before = subscription.plan_code
            subscription.status = "active"
            subscription.payment_status = "simulated_success"
            subscription.updated_at = utcnow()
            event(db, identity.user_id, body.client_event_id, "simulated_payment_success",
                  before, before, subscription.payment_status)
        return await membership_output(db, subscription, identity.user_id,
                                       request.app.state.settings.billing_simulator_enabled,
                                       request.app.state.plan_catalog)


@router.post("/simulator/cancel", response_model=MembershipOutput)
async def simulator_cancel(body: SimulatorEventInput, request: Request,
                           identity=Depends(mutation)):
    simulator_only(request)
    async with request.app.state.resources.sessions() as db, db.begin():
        await lock_identity(db, identity, request.app.state.settings)
        subscription = await ensure_subscription(db, identity.user_id, lock=True)
        prior = await subscription_event(db, identity.user_id, body.client_event_id)
        if prior is None:
            if subscription.plan_code == "free" or subscription.status not in {"active", "past_due"}:
                raise ApiError(409, "membership_transition_invalid", "There is no paid simulated plan to cancel.")
            before = subscription.plan_code
            subscription.cancel_at_period_end = True
            subscription.updated_at = utcnow()
            event(db, identity.user_id, body.client_event_id, "cancel_scheduled",
                  before, before, subscription.payment_status)
        return await membership_output(db, subscription, identity.user_id,
                                       request.app.state.settings.billing_simulator_enabled,
                                       request.app.state.plan_catalog)


@router.post("/media/{media_id}/unlock", response_model=MediaUnlockOutput, status_code=201)
async def unlock_media(media_id: UUID, request: Request, identity=Depends(mutation)):
    async with request.app.state.resources.sessions() as db, db.begin():
        await lock_identity(db, identity, request.app.state.settings)
        subscription = await ensure_subscription(db, identity.user_id, lock=True)
        item = await db.scalar(select(CatalogMedia).where(
            CatalogMedia.id == media_id, CatalogMedia.status == "published").with_for_update())
        if item is None:
            raise ApiError(404, "not_found", "Moment not found.")
        existing = await db.scalar(select(MediaUnlock).where(
            MediaUnlock.owner_id == identity.user_id, MediaUnlock.media_id == media_id))
        if existing:
            usage = await usage_for(db, identity.user_id, subscription,
                                    catalog=request.app.state.plan_catalog)
            return MediaUnlockOutput(media_id=existing.media_id, unlocked_at=existing.created_at,
                                     plan_code=existing.plan_code, usage=usage)
        if getattr(item, "credit_price", 0) > 0:
            from shanaya_api.credits.service import unlock_media_with_credits
            unlocked = await unlock_media_with_credits(db, identity.user_id, item)
            usage = await usage_for(db, identity.user_id, subscription,
                                    catalog=request.app.state.plan_catalog)
            return MediaUnlockOutput(media_id=item.id, unlocked_at=unlocked.created_at,
                                     plan_code=unlocked.plan_code, usage=usage)
        catalog = request.app.state.plan_catalog
        plan = effective_plan(subscription, catalog)
        required = catalog.by_label.get(item.required_plan)
        if required is None or catalog.plans.index(plan) < catalog.plans.index(required):
            raise ApiError(403, "entitlement_required", "This Moment requires an eligible active membership.")
        usage = await usage_for(db, identity.user_id, subscription, plan)
        limit, used = ((usage.photos_limit, usage.photos_used) if item.kind == "photo"
                       else (usage.videos_limit, usage.videos_used))
        if used >= limit:
            raise ApiError(409, "usage_limit_reached", "This period's media unlock limit has been reached.")
        unlocked = MediaUnlock(owner_id=identity.user_id, media_id=item.id, plan_code=plan.code,
            period_start=subscription.current_period_start,
            period_end=subscription.current_period_end, created_at=utcnow())
        db.add(unlocked)
        await db.flush()
        usage = await usage_for(db, identity.user_id, subscription, plan)
        return MediaUnlockOutput(media_id=item.id, unlocked_at=unlocked.created_at,
                                 plan_code=plan.code, usage=usage)


async def access_is_unlocked(db, owner_id, media_id) -> bool:
    return await db.scalar(select(MediaUnlock.id).where(
        MediaUnlock.owner_id == owner_id, MediaUnlock.media_id == media_id)) is not None
