"""Phase 4 closure integration tests against an isolated PostgreSQL database."""
from __future__ import annotations

from datetime import timedelta
from uuid import uuid4

import pytest
from sqlalchemy import func, select

from shanaya_api.auth.security import hash_password, random_token, token_digest
from shanaya_api.db.models import (
    AdminAuditLog,
    AdminSession,
    AdminUser,
    CatalogMedia,
    Conversation,
    CreditLedger,
    CreditWallet,
    MediaUnlock,
    MomentCollection,
    Session,
    User,
    utcnow,
)
from test_auth import auth_app, client

pytestmark = pytest.mark.integration


def _make_media(root, *, title: str, credit_price: int = 10, plan: str = "Free"):
    prev_key = f"prev-{uuid4()}.svg"
    full_key = f"full-{uuid4()}.svg"
    (root / prev_key).write_text('<svg xmlns="http://www.w3.org/2000/svg"><rect width="1" height="1"/></svg>')
    (root / full_key).write_text('<svg xmlns="http://www.w3.org/2000/svg"><rect width="2" height="2"/></svg>')
    return CatalogMedia(
        id=uuid4(),
        title=title,
        collection="Phase4 Integration",
        kind="photo",
        required_plan=plan,
        credit_price=credit_price,
        category="Stories",
        description="integration test",
        preview_asset_key=prev_key,
        full_asset_key=full_key,
        content_type="image/svg+xml",
        status="published",
        synthetic=True,
        provenance="Integration fixture",
        created_at=utcnow(),
        updated_at=utcnow(),
    )


async def _seed_user_session(db, *, balance: int = 30) -> tuple[User, str, str]:
    now = utcnow()
    email = f"{uuid4()}@example.com"
    user = User(
        id=uuid4(),
        email=email,
        email_normalized=email,
        display_name="Integration User",
        password_hash=await hash_password("ShanayaTest123!"),
        status="active",
        email_verified_at=now,
        created_at=now,
        updated_at=now,
    )
    db.add(user)
    await db.flush()
    db.add(CreditWallet(user_id=user.id, balance=balance))
    raw_token = random_token()
    csrf = random_token()[:24]
    db.add(
        Session(
            id=uuid4(),
            user_id=user.id,
            kind="authenticated",
            token_digest=token_digest(raw_token),
            csrf_secret=csrf,
            expires_at=now + timedelta(hours=2),
            last_seen_at=now,
        )
    )
    return user, raw_token, csrf


@pytest.mark.asyncio
async def test_phase4_unlock_idempotency_protected_media_and_chat_photo_isolation(client, auth_app, tmp_path):
    auth_app.state.settings.media_storage_dir = tmp_path
    item = _make_media(tmp_path, title="Paid Sunset", credit_price=15, plan="Free")
    async with auth_app.state.resources.sessions() as db, db.begin():
        db.add(item)
        u1, tok1, csrf1 = await _seed_user_session(db, balance=30)
        u2, tok2, _csrf2 = await _seed_user_session(db, balance=0)
        conv1 = Conversation(owner_id=u1.id, client_request_id=uuid4(), title="Private U1", created_at=utcnow(), updated_at=utcnow())
        db.add(conv1)
        await db.flush()
        conv1_id = conv1.id

    # Guest cannot access full protected media
    assert (await client.get(f"/v1/media/{item.id}/asset?variant=full")).status_code == 401

    # Authenticate as User 1
    cookie_name = auth_app.state.settings.cookie_name
    client.cookies.set(cookie_name, tok1)

    # Before unlock -> 403
    assert (await client.get(f"/v1/media/{item.id}/asset?variant=full")).status_code == 403

    # Unlock twice -> charged only once (15 credits remaining)
    origin_headers = {"X-CSRF-Token": csrf1, "Origin": auth_app.state.settings.public_origin}
    r1 = await client.post(f"/v1/membership/media/{item.id}/unlock", headers=origin_headers)
    assert r1.status_code == 201
    r2 = await client.post(f"/v1/membership/media/{item.id}/unlock", headers=origin_headers)
    assert r2.status_code == 201

    async with auth_app.state.resources.sessions() as db:
        wallet = await db.scalar(select(CreditWallet).where(CreditWallet.user_id == u1.id))
        assert wallet.balance == 15
        unlock_count = await db.scalar(
            select(func.count()).select_from(MediaUnlock).where(MediaUnlock.owner_id == u1.id, MediaUnlock.media_id == item.id)
        )
        assert unlock_count == 1
        ledger_debits = await db.scalar(
            select(func.count()).select_from(CreditLedger).where(
                CreditLedger.user_id == u1.id, CreditLedger.action_type == "content_unlock"
            )
        )
        assert ledger_debits == 1

    # Reopening protected full asset returns 200 without charging
    assert (await client.get(f"/v1/media/{item.id}/asset?variant=full")).status_code == 200

    # Private generated chat photo for User 1
    gen_dir = tmp_path / "generated" / str(conv1_id)
    gen_dir.mkdir(parents=True, exist_ok=True)
    (gen_dir / "secret-u1.png").write_bytes(b"png-u1")

    u1_gen = await client.get("/v1/media/generated")
    assert u1_gen.status_code == 200
    assert any(p["filename"] == "secret-u1.png" for p in u1_gen.json())

    # User 2 cannot see User 1's chat photo or unlocked asset
    client.cookies.set(cookie_name, tok2)
    assert (await client.get(f"/v1/media/{item.id}/asset?variant=full")).status_code == 403
    u2_gen = await client.get("/v1/media/generated")
    assert u2_gen.status_code == 200
    assert not any(p["filename"] == "secret-u1.png" for p in u2_gen.json())
    assert (await client.get(f"/v1/conversations/{conv1_id}/generated-images/secret-u1.png")).status_code in (403, 404)


@pytest.mark.asyncio
async def test_phase4_collection_cover_scheduling_and_admin_audit(client, auth_app, tmp_path):
    auth_app.state.settings.media_storage_dir = tmp_path
    cover_pub = "cover-pub.svg"
    cover_draft = "cover-draft.svg"
    (tmp_path / cover_pub).write_text('<svg xmlns="http://www.w3.org/2000/svg"><rect width="1" height="1"/></svg>')
    (tmp_path / cover_draft).write_text('<svg xmlns="http://www.w3.org/2000/svg"><rect width="1" height="1"/></svg>')

    now = utcnow()
    c_pub = MomentCollection(
        id=uuid4(), slug=f"pub-{uuid4().hex[:6]}", title="Due Scheduled", description="Public",
        cover_asset_key=cover_pub, status="scheduled", publish_at=now - timedelta(minutes=5),
        created_at=now, updated_at=now,
    )
    c_draft = MomentCollection(
        id=uuid4(), slug=f"draft-{uuid4().hex[:6]}", title="Hidden Draft", description="Draft",
        cover_asset_key=cover_draft, status="draft",
        created_at=now, updated_at=now,
    )
    c_arch = MomentCollection(
        id=uuid4(), slug=f"arch-{uuid4().hex[:6]}", title="Archived", description="Archived",
        cover_asset_key=cover_draft, status="archived",
        created_at=now, updated_at=now,
    )
    admin_email = f"admin-{uuid4().hex[:8]}@example.com"
    pw_hash = await hash_password("StrongAdminPass123!")
    raw_admin_token = random_token()
    admin_csrf = random_token()[:24]
    async with auth_app.state.resources.sessions() as db, db.begin():
        admin_user = AdminUser(
            id=uuid4(),
            email=admin_email,
            email_normalized=admin_email,
            display_name="Integration Admin",
            password_hash=pw_hash,
            role="super_admin",
            status="active",
        )
        db.add_all([c_pub, c_draft, c_arch, admin_user])
        await db.flush()
        db.add(
            AdminSession(
                id=uuid4(),
                admin_user_id=admin_user.id,
                session_token_hash=token_digest(raw_admin_token),
                role="super_admin",
                csrf_token=admin_csrf,
                expires_at=now + timedelta(hours=2),
                last_seen_at=now,
            )
        )

    # Cover authorization
    assert (await client.get(f"/v1/moments/collections/{c_pub.id}/cover")).status_code == 200
    assert (await client.get(f"/v1/moments/collections/{c_draft.id}/cover")).status_code == 404
    assert (await client.get(f"/v1/moments/collections/{c_arch.id}/cover")).status_code == 404

    # Non-admin cannot access admin collections
    assert (await client.get("/v1/admin/moments/collections")).status_code in (401, 403)

    # Admin create collection + audit log verification
    from shanaya_api.auth.admin_security import ADMIN_COOKIE_NAME
    client.cookies.set(ADMIN_COOKIE_NAME, raw_admin_token)
    create_res = await client.post(
        "/v1/admin/moments/collections",
        data={"title": "Admin Created Shelf", "status": "published"},
        headers={"X-CSRF-Token": admin_csrf, "Origin": auth_app.state.settings.public_origin},
    )
    assert create_res.status_code == 200
    created_id = create_res.json()["id"]

    async with auth_app.state.resources.sessions() as db:
        audit = await db.scalar(
            select(AdminAuditLog).where(
                AdminAuditLog.action == "moment_collection_create",
                AdminAuditLog.resource_id == created_id,
            )
        )
        assert audit is not None
