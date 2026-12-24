"""Unit tests for Promotional OfferWall, Popup Management, Targeting, Upload, and RBAC."""
from __future__ import annotations

import io
from datetime import timedelta
from types import SimpleNamespace
from uuid import uuid4

import pytest
from starlette.datastructures import UploadFile

from shanaya_api.auth.admin_security import has_permission
from shanaya_api.core.errors import ApiError
from shanaya_api.db.models import PromotionalOffer, PromotionalPopup, utcnow
from shanaya_api.promotions.service import (
    audience_matches,
    device_matches,
    effective_offer_status,
    effective_popup_status,
    page_matches,
    save_promotion_creative,
    validate_cta_url,
    validate_schedule,
)


def test_cta_url_validation_rejects_xss_and_allows_safe_routes():
    assert validate_cta_url("/credits") == "/credits"
    assert validate_cta_url("https://shanaya.app/offers") == "https://shanaya.app/offers"
    for bad in ("javascript:alert(1)", "data:text/html,<script>", "//evil.com/phish", ""):
        with pytest.raises(ApiError):
            validate_cta_url(bad)


def test_schedule_validation_and_effective_status():
    now = utcnow()
    validate_schedule(now, now + timedelta(days=1))
    with pytest.raises(ApiError):
        validate_schedule(now, now - timedelta(minutes=1))

    future_offer = PromotionalOffer(
        id=uuid4(), slug="future", title="T", description="D", cta_label="Go", cta_url="/home",
        status="scheduled", starts_at=now + timedelta(hours=2), ends_at=now + timedelta(days=2),
        created_at=now, updated_at=now,
    )
    assert effective_offer_status(future_offer, now) == "scheduled"

    expired_popup = PromotionalPopup(
        id=uuid4(), name="Exp", title="T", description="D", cta_label="Go", cta_url="/home",
        status="active", starts_at=now - timedelta(days=2), ends_at=now - timedelta(minutes=1),
        created_at=now, updated_at=now,
    )
    assert effective_popup_status(expired_popup, now) == "expired"


def test_audience_page_and_device_targeting():
    assert audience_matches("all", is_authenticated=False, is_paid=False) is True
    assert audience_matches("guest", is_authenticated=False, is_paid=False) is True
    assert audience_matches("guest", is_authenticated=True, is_paid=False) is False
    assert audience_matches("authenticated", is_authenticated=True, is_paid=False) is True
    assert audience_matches("paid", is_authenticated=True, is_paid=True) is True
    assert audience_matches("paid", is_authenticated=True, is_paid=False) is False
    assert audience_matches("free", is_authenticated=True, is_paid=False) is True

    assert page_matches(["*"], "/discover") is True
    assert page_matches(["/home", "/moments"], "/moments/library") is True
    assert page_matches(["/home"], "/discover") is False

    assert device_matches("all", "mobile") is True
    assert device_matches("mobile", "mobile") is True
    assert device_matches("mobile", "desktop") is False


@pytest.mark.asyncio
async def test_creative_upload_validation(tmp_path):
    ok_file = UploadFile(filename="banner.png", file=io.BytesIO(b"\x89PNG\r\n\x1a\n1234"))
    key, ct = await save_promotion_creative(tmp_path, ok_file)
    assert key.endswith(".png") and (tmp_path / "promotions" / key).is_file()
    assert ct == "image/png"

    bad_ext = UploadFile(filename="payload.svg", file=io.BytesIO(b"<svg/>"))
    with pytest.raises(ApiError) as exc_info:
        await save_promotion_creative(tmp_path, bad_ext)
    assert exc_info.value.code == "invalid_media_type"

    empty_file = UploadFile(filename="empty.jpg", file=io.BytesIO(b""))
    with pytest.raises(ApiError) as exc2:
        await save_promotion_creative(tmp_path, empty_file)
    assert exc2.value.code == "empty_upload"


def test_promotions_rbac_permissions():
    assert has_permission("super_admin", "promotions:write") is True
    assert has_permission("content_editor", "promotions:read") is True
    assert has_permission("content_editor", "promotions:write") is True
    assert has_permission("auditor", "promotions:write") is False
    assert has_permission("support_operator", "promotions:write") is False
