"""Unit tests for Access & Monetization Control Center: Scheduling, Audience, RBAC, and Validation."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest

from shanaya_api.auth.admin_security import has_permission
from shanaya_api.core.errors import ApiError
from shanaya_api.db.models import MonetizationCampaign, User, utcnow
from shanaya_api.monetization.policy import is_campaign_active_for_user
from shanaya_api.monetization.quotas import MAX_QUOTA_LIMIT, compute_quota_window
from shanaya_api.api.v1.admin.monetization import FeatureRuleInput, _validate_rules_and_dates


def test_scheduling_boundaries_and_registration_window():
    now = datetime(2026, 12, 25, 0, 0, 0, tzinfo=timezone.utc)
    user = User(
        id=uuid4(), email="u@example.com", email_normalized="u@example.com",
        password_hash="x", display_name="U", created_at=now - timedelta(hours=10), updated_at=now,
    )
    camp = MonetizationCampaign(
        id=uuid4(), name="Launch", preset="everything_free", status="active",
        duration_type="fixed_window", audience_type="all_authenticated", timezone_name="Asia/Kolkata",
        starts_at=now, ends_at=now + timedelta(days=7), created_at=now, updated_at=now,
    )
    # F01: 1s before start -> inactive
    assert is_campaign_active_for_user(camp, user, now - timedelta(seconds=1)) is False
    # F02: exact start -> active
    assert is_campaign_active_for_user(camp, user, now) is True
    # F03: 1s before end -> active
    assert is_campaign_active_for_user(camp, user, camp.ends_at - timedelta(seconds=1)) is True
    # F04: exact end -> exclusive -> inactive
    assert is_campaign_active_for_user(camp, user, camp.ends_at) is False

    # F09: registration-based window (24h from signup)
    reg_camp = MonetizationCampaign(
        id=uuid4(), name="Reg24h", preset="everything_free", status="active",
        duration_type="registration_window", registration_window_hours=24,
        audience_type="all_authenticated", timezone_name="Asia/Kolkata",
        created_at=now, updated_at=now,
    )
    assert is_campaign_active_for_user(reg_camp, user, now) is True
    assert is_campaign_active_for_user(reg_camp, user, now + timedelta(hours=14)) is False


def test_audience_segmentation_and_quota_windows():
    now = datetime(2026, 12, 25, 10, 0, 0, tzinfo=timezone.utc)
    cutoff = now - timedelta(days=1)
    new_u = User(id=uuid4(), email="n@e.com", email_normalized="n@e.com", password_hash="x", display_name="N", created_at=now, updated_at=now)
    old_u = User(id=uuid4(), email="o@e.com", email_normalized="o@e.com", password_hash="x", display_name="O", created_at=cutoff - timedelta(days=2), updated_at=now)

    c_new = MonetizationCampaign(id=uuid4(), name="New", status="active", duration_type="ongoing", audience_type="new_users", audience_cutoff_at=cutoff, created_at=now, updated_at=now)
    assert is_campaign_active_for_user(c_new, new_u, now) is True
    assert is_campaign_active_for_user(c_new, old_u, now) is False

    c_sel = MonetizationCampaign(id=uuid4(), name="Sel", status="active", duration_type="ongoing", audience_type="selected_users", allowed_user_ids=[str(old_u.id)], created_at=now, updated_at=now)
    assert is_campaign_active_for_user(c_sel, old_u, now) is True
    assert is_campaign_active_for_user(c_sel, new_u, now) is False

    # F07/F08: daily & weekly windows in Asia/Kolkata
    assert compute_quota_window("daily", now=now, timezone_name="Asia/Kolkata") == "2026-12-25"
    assert compute_quota_window("weekly", now=now, timezone_name="Asia/Kolkata").startswith("2026-W")
    assert compute_quota_window("campaign_lifetime", now=now, timezone_name="Asia/Kolkata") == "lifetime"


def test_admin_rbac_and_input_validation():
    assert has_permission("super_admin", "monetization:activate") is True
    assert has_permission("content_editor", "monetization:read") is True
    assert has_permission("content_editor", "monetization:activate") is False
    assert has_permission("auditor", "monetization:write") is False

    now = utcnow()
    with pytest.raises(ApiError):
        _validate_rules_and_dates(now, now - timedelta(minutes=1), [])
    with pytest.raises(ApiError):
        _validate_rules_and_dates(now, now + timedelta(days=1), [FeatureRuleInput(feature_key="chat", access_mode="limited_free", quota_limit=None)])
    with pytest.raises(ValueError):
        FeatureRuleInput(feature_key="invalid_feature", access_mode="unlimited_free")
    with pytest.raises(ValueError):
        FeatureRuleInput(feature_key="chat", access_mode="limited_free", quota_limit=MAX_QUOTA_LIMIT + 1)
