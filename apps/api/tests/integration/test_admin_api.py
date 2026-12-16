"""Integration tests for Shanaya Admin V1 Security, RBAC, MFA, and Audit Logging."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from uuid import uuid4

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select

from shanaya_api.auth.admin_security import (
    ADMIN_COOKIE_NAME,
    ADMIN_CSRF_HEADER,
    compute_totp_code,
    generate_recovery_codes,
    generate_totp_secret,
    hash_recovery_code,
)
from shanaya_api.auth.security import hash_password
from shanaya_api.db.models import AdminAuditLog, AdminSession, AdminUser, User, utcnow
from shanaya_api.main import create_app


@pytest_asyncio.fixture
async def admin_test_setup(integration_settings, live_resources):
    settings = integration_settings.model_copy(update={"rate_limit_prefix": f"admin_test:{uuid4()}"})
    app = create_app(settings, resource_factory=lambda _: live_resources)
    async with app.router.lifespan_context(app):
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://127.0.0.1:8000",
            headers={"Origin": "http://localhost:3000"},
        ) as client:
            yield client, live_resources


@pytest.mark.asyncio
async def test_admin_login_and_totp_flow(admin_test_setup):
    client, resources = admin_test_setup
    now = utcnow()

    # 1. Provision a test Super Admin directly in DB
    email = f"super_{uuid4().hex[:8]}@shanaya.local"
    password = "SuperSecurePassword123!@#"
    pwd_hash = await hash_password(password)
    totp_secret = generate_totp_secret()
    recovery_codes = generate_recovery_codes(3)
    hashed_rec = [hash_recovery_code(c) for c in recovery_codes]

    admin_id = uuid4()
    async with resources.sessions() as db, db.begin():
        admin = AdminUser(
            id=admin_id,
            email=email,
            email_normalized=email.lower(),
            display_name="Test Super Admin",
            password_hash=pwd_hash,
            role="super_admin",
            status="active",
            mfa_secret=totp_secret,
            mfa_enabled=True,
            mfa_recovery_codes=hashed_rec,
            created_at=now,
            updated_at=now,
        )
        db.add(admin)

    # 2. Test wrong password
    resp = await client.post("/v1/admin/auth/login", json={"email": email, "password": "WrongPassword123!"})
    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "invalid_credentials"

    # 3. Test correct password -> returns challenge
    resp = await client.post("/v1/admin/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200
    challenge_data = resp.json()
    assert challenge_data["mfa_required"] is True
    challenge_token = challenge_data["challenge_token"]

    # 4. Test invalid TOTP code
    resp = await client.post("/v1/admin/auth/mfa/verify", json={"challenge_token": challenge_token, "code": "000000"})
    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "invalid_mfa_code"

    # 5. Test valid TOTP code
    valid_code = compute_totp_code(totp_secret)
    resp = await client.post("/v1/admin/auth/mfa/verify", json={"challenge_token": challenge_token, "code": valid_code})
    assert resp.status_code == 200
    session_data = resp.json()
    assert session_data["admin"]["email"] == email
    assert session_data["admin"]["role"] == "super_admin"
    csrf_token = session_data["csrf_token"]
    assert ADMIN_COOKIE_NAME in resp.cookies

    # Set cookie on client for subsequent requests
    client.cookies.set(ADMIN_COOKIE_NAME, resp.cookies[ADMIN_COOKIE_NAME])

    # 6. Test accessing /v1/admin/dashboard
    resp = await client.get("/v1/admin/dashboard")
    assert resp.status_code == 200
    dash_data = resp.json()
    assert "users_total" in dash_data
    assert "services" in dash_data

    # 7. Test mutating endpoint with valid CSRF token
    headers = {ADMIN_CSRF_HEADER: csrf_token}
    resp = await client.post(
        "/v1/admin/media",
        headers=headers,
        json={
            "title": "Admin Test Media",
            "collection": "Noir Collection",
            "category": "lifestyle",
            "required_plan": "Free",
            "description": "Test media added via admin panel",
            "color_start": "#112233",
            "color_end": "#445566",
        },
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "created"

    # 8. Test mutating endpoint with MISSING CSRF token -> Rejected (403)
    resp = await client.post(
        "/v1/admin/media",
        json={
            "title": "CSRF Attack Attempt",
            "collection": "Noir Collection",
            "category": "lifestyle",
            "required_plan": "Free",
            "description": "Should fail",
        },
    )
    assert resp.status_code == 403
    assert resp.json()["error"]["code"] == "admin_csrf_rejected"

    # 9. Verify Action was logged in admin_audit_logs
    async with resources.sessions() as db:
        logs = (await db.execute(
            select(AdminAuditLog)
            .where(AdminAuditLog.admin_email == email)
            .order_by(AdminAuditLog.created_at.desc())
        )).scalars().all()
        actions = [l.action for l in logs]
        assert "login_success" in actions
        assert "media_create" in actions


@pytest.mark.asyncio
async def test_admin_rbac_enforcement(admin_test_setup):
    client, resources = admin_test_setup
    now = utcnow()

    # 1. Provision a Content Editor (No users:read or users:suspend permissions)
    editor_email = f"editor_{uuid4().hex[:8]}@shanaya.local"
    editor_pwd = "EditorPassword123!@#"
    editor_totp = generate_totp_secret()

    async with resources.sessions() as db, db.begin():
        editor = AdminUser(
            id=uuid4(),
            email=editor_email,
            email_normalized=editor_email.lower(),
            display_name="Content Editor",
            password_hash=await hash_password(editor_pwd),
            role="content_editor",
            status="active",
            mfa_secret=editor_totp,
            mfa_enabled=True,
            mfa_recovery_codes=[],
            created_at=now,
            updated_at=now,
        )
        db.add(editor)

    # Login as Content Editor
    login_resp = await client.post("/v1/admin/auth/login", json={"email": editor_email, "password": editor_pwd})
    challenge = login_resp.json()["challenge_token"]
    code = compute_totp_code(editor_totp)
    verify_resp = await client.post("/v1/admin/auth/mfa/verify", json={"challenge_token": challenge, "code": code})
    csrf = verify_resp.json()["csrf_token"]
    client.cookies.set(ADMIN_COOKIE_NAME, verify_resp.cookies[ADMIN_COOKIE_NAME])

    # Allowed: Knowledge list
    resp = await client.get("/v1/admin/knowledge/items")
    assert resp.status_code == 200

    # Denied: User management (content_editor lacks users:read)
    resp = await client.get("/v1/admin/users")
    assert resp.status_code == 403
    assert resp.json()["error"]["code"] == "admin_forbidden"

    # Denied: Membership plan update (content_editor lacks super_admin)
    resp = await client.put(
        "/v1/admin/membership/plans/free",
        headers={ADMIN_CSRF_HEADER: csrf},
        json={"price_inr": 100, "photos": 5, "videos": 2},
    )
    assert resp.status_code == 403
    assert resp.json()["error"]["code"] == "admin_forbidden"


@pytest.mark.asyncio
async def test_consumer_denied_admin_access(admin_test_setup):
    client, resources = admin_test_setup

    # Attempt to access admin dashboard with no credentials
    resp = await client.get("/v1/admin/dashboard")
    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "admin_unauthorized"

    # Attempt to access with random fake session token
    client.cookies.set(ADMIN_COOKIE_NAME, "a" * 32)
    resp = await client.get("/v1/admin/dashboard")
    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "admin_unauthorized"
