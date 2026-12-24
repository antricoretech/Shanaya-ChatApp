"""Integration tests for Promotional OfferWall, Popups, Priority, and Analytics against real PostgreSQL."""
from __future__ import annotations

from datetime import timedelta
from uuid import uuid4

import httpx
import pytest
from sqlalchemy import select

from shanaya_api.db.models import PromotionalOffer, PromotionalPopup, PromotionAnalyticsEvent, utcnow
from shanaya_api.main import create_app
from shanaya_api.promotions.service import summarize_entity_analytics

pytestmark = pytest.mark.integration


@pytest.mark.asyncio
async def test_offerwall_and_popup_delivery_priority_and_analytics(integration_settings, schema_at_head):
    app = create_app(integration_settings.model_copy(update={"rate_limit_prefix": f"promo:{uuid4()}"}))
    async with app.router.lifespan_context(app):
        now = utcnow()
        offer_pub_id = uuid4()
        offer_draft_id = uuid4()
        p_high_id = uuid4()
        p_low_id = uuid4()

        async with app.state.resources.sessions() as db, db.begin():
            db.add_all([
                PromotionalOffer(
                    id=offer_pub_id,
                    slug=f"pub-offer-{offer_pub_id.hex[:8]}",
                    title="Published Offer",
                    description="Visible to all",
                    cta_label="Explore",
                    cta_url="/home",
                    status="published",
                    audience="all",
                    page_targets=["*"],
                    priority=10,
                    display_order=1,
                    created_at=now,
                    updated_at=now,
                ),
                PromotionalOffer(
                    id=offer_draft_id,
                    slug=f"draft-offer-{offer_draft_id.hex[:8]}",
                    title="Draft Offer",
                    description="Must not appear publicly",
                    cta_label="Hidden",
                    cta_url="/home",
                    status="draft",
                    audience="all",
                    page_targets=["*"],
                    priority=1,
                    display_order=0,
                    created_at=now,
                    updated_at=now,
                ),
                PromotionalPopup(
                    id=p_high_id,
                    name="High Priority Popup",
                    title="Top Popup",
                    description="Priority 5",
                    cta_label="Open",
                    cta_url="/offers",
                    page_targets=["/home"],
                    audience="all",
                    device_target="desktop",
                    frequency="once_per_campaign",
                    status="active",
                    priority=5,
                    created_at=now,
                    updated_at=now,
                ),
                PromotionalPopup(
                    id=p_low_id,
                    name="Low Priority Popup",
                    title="Second Popup",
                    description="Priority 50",
                    cta_label="Open",
                    cta_url="/offers",
                    page_targets=["/home"],
                    audience="all",
                    device_target="desktop",
                    frequency="once_per_campaign",
                    status="active",
                    priority=50,
                    created_at=now,
                    updated_at=now,
                ),
            ])

        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            offers_resp = await client.get("/v1/promotions/offers?page=/offers")
            assert offers_resp.status_code == 200
            offer_ids = [o["id"] for o in offers_resp.json()["items"]]
            assert str(offer_pub_id) in offer_ids
            assert str(offer_draft_id) not in offer_ids

            popups_resp = await client.get("/v1/promotions/popups/eligible?page=/home&device=desktop")
            assert popups_resp.status_code == 200
            popup_ids = [p["id"] for p in popups_resp.json()["items"]]
            assert popup_ids.index(str(p_high_id)) < popup_ids.index(str(p_low_id))

            # Mobile device should filter out desktop-only popups
            mob_resp = await client.get("/v1/promotions/popups/eligible?page=/home&device=mobile")
            assert str(p_high_id) not in [p["id"] for p in mob_resp.json()["items"]]

            # Track impression + click
            assert (await client.post("/v1/promotions/events", json={
                "entity_type": "popup", "entity_id": str(p_high_id),
                "event_type": "impression", "device_type": "desktop", "page_path": "/home",
            })).status_code == 202
            assert (await client.post("/v1/promotions/events", json={
                "entity_type": "popup", "entity_id": str(p_high_id),
                "event_type": "click", "device_type": "desktop", "page_path": "/home",
            })).status_code == 202

            # Path traversal on media serving blocked
            bad_media = await client.get("/v1/promotions/media/..%2F..%2Fetc%2Fpasswd")
            assert bad_media.status_code in (400, 404)

        async with app.state.resources.sessions() as db:
            stats = await summarize_entity_analytics(db, "popup", [p_high_id])
            assert stats[p_high_id]["impressions"] >= 1
            assert stats[p_high_id]["clicks"] >= 1
