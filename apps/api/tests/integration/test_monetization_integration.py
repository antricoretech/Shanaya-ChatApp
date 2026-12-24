"""Integration tests for Access & Monetization Control Center against real PostgreSQL & Redis."""
from __future__ import annotations

import asyncio
from datetime import timedelta
from uuid import uuid4

import httpx
import pytest
from sqlalchemy import func, select

from shanaya_api.credits.service import (
    authorize_and_reserve_turn,
    ensure_wallet,
    finalize_turn_charge,
    refund_generation_charge,
)
from shanaya_api.db.models import (
    CatalogMedia,
    ContentPack,
    ContentPackItem,
    ContentPackUnlock,
    CreditLedger,
    MediaUnlock,
    MonetizationCampaign,
    MonetizationFeatureRule,
    MonetizationUsage,
    User,
    utcnow,
)
from shanaya_api.main import create_app
from shanaya_api.monetization.policy import (
    check_or_grant_resource_access,
    resolve_effective_access,
)
from shanaya_api.monetization.quotas import ALL_FEATURES

pytestmark = pytest.mark.integration


async def _seed_user(db, *, credits: int = 100) -> User:
    now = utcnow()
    em = f"mon-{uuid4().hex[:8]}@example.com"
    u = User(
        id=uuid4(), email=em, email_normalized=em, password_hash="x",
        display_name="Mon User", status="active", created_at=now, updated_at=now,
    )
    db.add(u)
    await db.flush()
    w = await ensure_wallet(db, u.id, lock=True)
    w.balance = credits
    await db.flush()
    return u


async def _seed_campaign(db, *, mode_map: dict[str, tuple[str, int | None]], status: str = "active") -> MonetizationCampaign:
    now = utcnow()
    camp = MonetizationCampaign(
        id=uuid4(),
        name=f"Camp-{uuid4().hex[:6]}",
        preset="custom",
        status=status,
        duration_type="fixed_window",
        audience_type="all_authenticated",
        timezone_name="Asia/Kolkata",
        starts_at=now - timedelta(hours=1),
        ends_at=now + timedelta(days=2),
        created_at=now,
        updated_at=now,
    )
    db.add(camp)
    await db.flush()
    for fk in ALL_FEATURES:
        mode, limit = mode_map.get(fk, ("original", None))
        db.add(MonetizationFeatureRule(
            id=uuid4(), campaign_id=camp.id, feature_key=fk,
            access_mode=mode, quota_limit=limit,
            quota_period="unlimited" if mode == "unlimited_free" else "campaign_lifetime",
        ))
    await db.flush()
    return camp


@pytest.mark.asyncio
async def test_chat_and_image_unlimited_limited_exhaustion_refund_and_inflight(integration_settings, schema_at_head):
    app = create_app(integration_settings.model_copy(update={"rate_limit_prefix": f"mon:{uuid4()}"}))
    async with app.router.lifespan_context(app):
        async with app.state.resources.sessions() as db, db.begin():
            user = await _seed_user(db, credits=50)
            camp = await _seed_campaign(db, mode_map={
                "chat": ("limited_free", 2),
                "image_requests": ("unlimited_free", None),
            })

            # B02: First 2 chat messages use promotional quota, zero credits deducted
            g1, g2, g3, g_fail = uuid4(), uuid4(), uuid4(), uuid4()
            a1, s1, c1 = await authorize_and_reserve_turn(db, user.id, generation_id=g1, is_image_request=False)
            assert (a1, s1, c1) == ("chat_message", "promotional_limited_free", 0)
            await finalize_turn_charge(db, user.id, generation_id=g1, billing_action=a1, billing_source=s1, credits_charged=c1)

            # B04/B05: Failed generation releases promotional quota
            af, sf, cf = await authorize_and_reserve_turn(db, user.id, generation_id=g_fail, is_image_request=False)
            assert sf == "promotional_limited_free"
            await refund_generation_charge(db, user.id, generation_id=g_fail)

            # 2nd successful message consumes slot 2/2
            a2, s2, c2 = await authorize_and_reserve_turn(db, user.id, generation_id=g2, is_image_request=False)
            assert s2 == "promotional_limited_free"
            await finalize_turn_charge(db, user.id, generation_id=g2, billing_action=a2, billing_source=s2, credits_charged=c2)

            # B03: 3rd message exhausts promotional quota -> falls back to original free_allowance/credits
            a3, s3, _ = await authorize_and_reserve_turn(db, user.id, generation_id=g3, is_image_request=False)
            assert s3 in ("free_allowance", "purchased_credits", "subscription_allowance")

            # C01/C08: Image requests remain unlimited_free even after chat quota exhausted!
            gi = uuid4()
            ai, si, ci = await authorize_and_reserve_turn(db, user.id, generation_id=gi, is_image_request=True)
            assert (ai, si, ci) == ("image_request", "promotional_unlimited_free", 0)

            # B10/C07: Campaign expires while gi is in-flight -> finalizes as free!
            camp.status = "expired"
            await db.flush()
            await finalize_turn_charge(db, user.id, generation_id=gi, billing_action=ai, billing_source=si, credits_charged=ci)

            w = await ensure_wallet(db, user.id)
            assert w.balance == 50  # Zero wallet deductions!


@pytest.mark.asyncio
async def test_moments_content_packs_and_no_permanent_unlocks(integration_settings, schema_at_head):
    app = create_app(integration_settings.model_copy(update={"rate_limit_prefix": f"mon:{uuid4()}"}))
    async with app.router.lifespan_context(app):
        async with app.state.resources.sessions() as db, db.begin():
            u1 = await _seed_user(db, credits=20)
            u2 = await _seed_user(db, credits=20)
            m1 = CatalogMedia(id=uuid4(), title="M1", collection="Launch", kind="photo", category="Date", description="Test photo 1", preview_asset_key="p1", full_asset_key="f1", content_type="image/jpeg", required_plan="Premium", status="published", synthetic=True, provenance="Synthetic test")
            m2 = CatalogMedia(id=uuid4(), title="M2", collection="Launch", kind="photo", category="Date", description="Test photo 2", preview_asset_key="p2", full_asset_key="f2", content_type="image/jpeg", required_plan="Premium", status="published", synthetic=True, provenance="Synthetic test")
            pack1 = ContentPack(id=uuid4(), title="Pack1", description="D", credit_price=25, required_plan="Free", is_active=True)
            pack2 = ContentPack(id=uuid4(), title="Pack2", description="D", credit_price=25, required_plan="Free", is_active=True)
            db.add_all([m1, m2, pack1, pack2])
            await db.flush()
            db.add(ContentPackItem(pack_id=pack1.id, media_id=m1.id))

            camp = await _seed_campaign(db, mode_map={
                "moments_photos": ("limited_free", 1),
                "content_packs": ("limited_free", 1),
            })

            # D05/D06: 1st distinct Moment allowed; reopening same Moment consumes 0 extra quota; 2nd Moment denied
            ok1, _ = await check_or_grant_resource_access(db, u1.id, feature_key="moments_photos", resource_id=m1.id)
            ok1_reopen, _ = await check_or_grant_resource_access(db, u1.id, feature_key="moments_photos", resource_id=m1.id)
            ok2, _ = await check_or_grant_resource_access(db, u1.id, feature_key="moments_photos", resource_id=m2.id)
            assert ok1 is True and ok1_reopen is True and ok2 is False

            # D11: User 2 cannot consume/bypass via User 1's grant (each user has independent quota)
            ok_u2, _ = await check_or_grant_resource_access(db, u2.id, feature_key="moments_photos", resource_id=m1.id)
            assert ok_u2 is True

            # E02/E03/E07: Content pack limit 1; no permanent ContentPackUnlock or MediaUnlock created!
            p1_ok, _ = await check_or_grant_resource_access(db, u1.id, feature_key="content_packs", resource_id=pack1.id)
            p2_ok, _ = await check_or_grant_resource_access(db, u1.id, feature_key="content_packs", resource_id=pack2.id)
            assert p1_ok is True and p2_ok is False
            perm_media = await db.scalar(select(func.count()).select_from(MediaUnlock).where(MediaUnlock.owner_id == u1.id))
            perm_packs = await db.scalar(select(func.count()).select_from(ContentPackUnlock).where(ContentPackUnlock.owner_id == u1.id))
            assert perm_media == 0 and perm_packs == 0

            # D09/E05: When campaign expires, temporary access is revoked
            camp.status = "expired"
            await db.flush()
            ok_after_exp, _ = await check_or_grant_resource_access(db, u1.id, feature_key="moments_photos", resource_id=m1.id)
            assert ok_after_exp is False


@pytest.mark.asyncio
@pytest.mark.parametrize("concurrency", [1, 5, 10, 20])
async def test_monetization_concurrency_policy_evaluation(integration_settings, schema_at_head, concurrency):
    app = create_app(integration_settings.model_copy(update={"rate_limit_prefix": f"mon-perf:{uuid4()}"}))
    async with app.router.lifespan_context(app):
        async with app.state.resources.sessions() as db, db.begin():
            u = await _seed_user(db, credits=10)
            await _seed_campaign(db, mode_map={"chat": ("unlimited_free", None)})

        async def _check():
            async with app.state.resources.sessions() as db:
                d = await resolve_effective_access(db, u.id, "chat")
                assert d.promotional_access is True and d.access_mode == "unlimited_free"

        await asyncio.gather(*[_check() for _ in range(concurrency)])
