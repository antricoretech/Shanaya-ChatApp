"""Unit tests for all 8 branded transactional email templates."""
from __future__ import annotations

import re

import pytest

from shanaya_api.email.templates import DEFAULT_TEMPLATES, render_template


@pytest.mark.asyncio
@pytest.mark.parametrize("template_key", list(DEFAULT_TEMPLATES.keys()))
async def test_all_default_email_templates_render_without_unreplaced_placeholders(template_key: str):
    vars_payload = {
        "display_name": "Aarav",
        "otp_code": "482910",
        "expiry_minutes": 10,
        "new_email": "aarav.new@example.com",
        "event_title": "New sign-in detected",
        "event_detail": "All older sessions were revoked.",
    }
    subject, html_body, text_body = await render_template(
        None,
        template_key,
        vars_payload,
        website_url="https://shanaya.quietchat.in",
    )
    assert subject
    assert "{{" not in subject
    assert "{{" not in html_body
    assert "{{" not in text_body
    assert 'name="color-scheme"' in html_body
    assert "/legal/support" in html_body
    assert "/legal/privacy" in html_body
    assert "/legal/terms" in html_body

    if "otp" in template_key:
        assert "482910" in subject
        assert "482910" in html_body
        assert "482910" in text_body
        assert "user-select:all" in html_body
        assert re.search(r"Your .*code is 482910", html_body, re.IGNORECASE)
    if template_key == "welcome":
        assert "Start Your First Chat" in html_body
        assert "https://shanaya.quietchat.in/chat" in html_body
        assert "https://shanaya.quietchat.in/chat" in text_body
    if template_key == "security_alert":
        assert "Review Active Sessions" in html_body
        assert "https://shanaya.quietchat.in/profile" in text_body
