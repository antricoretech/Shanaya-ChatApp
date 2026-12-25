from __future__ import annotations

import io
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from PIL import Image

from shanaya_api.auth.admin_security import ADMIN_COOKIE_NAME, AdminIdentity
from shanaya_api.auth.security import token_digest
from shanaya_api.core.resources import Resources
from shanaya_api.core.settings import Environment, Settings
from shanaya_api.db.models import AdminAuditLog, AdminSession, AdminUser, LaunchConfig, utcnow
from shanaya_api.launch.service import invalidate_launch_gate_cache
from shanaya_api.main import create_app


def _make_image_bytes(fmt: str = "WEBP", size: tuple[int, int] = (2048, 2048)) -> bytes:
    img = Image.new("RGB", size, color=(143, 53, 87))
    buf = io.BytesIO()
    img.save(buf, format=fmt)
    return buf.getvalue()


class _FakeScalars:
    def __init__(self, items):
        self._items = items

    def all(self):
        return list(self._items)


class _SessionCtx:
    def __init__(self, db):
        self.db = db

    async def __aenter__(self):
        return self.db

    async def __aexit__(self, exc_type, exc, tb):
        return False


class _FakeDb:
    def __init__(self, admin_user: AdminUser, admin_session: AdminSession):
        self.launch_config: LaunchConfig | None = None
        self.audits: list[AdminAuditLog] = []
        self.admin_user = admin_user
        self.admin_session = admin_session

    def begin(self):
        return _SessionCtx(self)

    def add(self, obj):
        if isinstance(obj, LaunchConfig):
            self.launch_config = obj
        elif isinstance(obj, AdminAuditLog):
            self.audits.append(obj)

    async def flush(self):
        return None

    async def commit(self):
        return None

    async def execute(self, stmt):
        text_sql = str(stmt)
        if "admin_sessions" in text_sql:
            return SimpleNamespace(first=lambda: (self.admin_session, self.admin_user))
        return SimpleNamespace(first=lambda: None)

    async def get(self, model, pk):
        if model is AdminUser and pk == self.admin_user.id:
            return self.admin_user
        return None

    async def scalar(self, stmt):
        text_sql = str(stmt)
        if "launch_configs" in text_sql:
            return self.launch_config
        if "admin_sessions" in text_sql:
            return self.admin_session
        if "admin_users" in text_sql:
            return self.admin_user
        return None

    async def scalars(self, stmt):
        text_sql = str(stmt)
        if "admin_audit_logs" in text_sql:
            return _FakeScalars(list(reversed(self.audits)))
        return _FakeScalars([])


@pytest.fixture()
def launch_client(tmp_path: Path):
    invalidate_launch_gate_cache()
    media_dir = tmp_path / "media"
    settings = Settings(
        environment=Environment.TEST,
        db_user="unit",
        db_name="unit_test",
        db_password="unit_password",
        redis_password="unit_password",
        media_storage_dir=media_dir,
        outbox_key=Fernet.generate_key().decode(),
        llm_enabled=False,
        admin_allow_remote=True,
    )
    from datetime import timedelta
    admin_id = uuid4()
    raw_token = "test-admin-session-token-1234567890"
    csrf_token = "test-admin-csrf-token"
    admin_user = AdminUser(
        id=admin_id,
        email="launch-admin@shanaya.local",
        email_normalized="launch-admin@shanaya.local",
        password_hash="hash",
        display_name="Launch Admin",
        role="super_admin",
        status="active",
        mfa_enabled=False,
        created_at=utcnow(),
        updated_at=utcnow(),
    )
    admin_session = AdminSession(
        id=uuid4(),
        admin_user_id=admin_id,
        session_token_hash=token_digest(raw_token),
        role="super_admin",
        csrf_token=csrf_token,
        expires_at=utcnow() + timedelta(hours=4),
        last_seen_at=utcnow(),
        created_at=utcnow(),
    )
    fake_db = _FakeDb(admin_user, admin_session)
    fake_redis = SimpleNamespace(
        ping=AsyncMock(return_value=True),
        aclose=AsyncMock(),
        get=AsyncMock(return_value=None),
        set=AsyncMock(return_value=True),
        incr=AsyncMock(return_value=1),
        expire=AsyncMock(return_value=True),
    )

    def _resource_factory(_settings):
        return Resources(
            engine=MagicMock(dispose=AsyncMock()),
            sessions=lambda: _SessionCtx(fake_db),
            redis=fake_redis,
        )

    clock_state = {"now": datetime(2026, 12, 25, 12, 29, 0, tzinfo=timezone.utc)}  # 17:59:00 IST
    app = create_app(settings=settings, resource_factory=_resource_factory)
    app.state.launch_clock = lambda: clock_state["now"]

    with TestClient(app) as client:
        client.cookies.set(ADMIN_COOKIE_NAME, raw_token)
        client.headers.update({"X-Admin-CSRF-Token": csrf_token})
        yield client, app, clock_state, media_dir, fake_db
    invalidate_launch_gate_cache()


def test_launch_lifecycle_and_server_gate(launch_client, tmp_path: Path):
    client, app, clock_state, _, fake_db = launch_client

    # Anonymous access to admin launch API (separate app without overrides) is rejected 401
    unauth_app = create_app(
        settings=app.state.settings,
        resource_factory=lambda _s: app.state.resources,
    )
    with TestClient(unauth_app) as anon:
        assert anon.get("/v1/admin/launch").status_code == 401

    # Initially draft: public app is open
    pub = client.get("/v1/public/launch-status")
    assert pub.status_code == 200
    assert pub.headers["cache-control"].startswith("no-store")
    assert pub.json()["publicAvailable"] is True

    # Save draft with XSS payload and enabled=True for 25 Dec 2026 18:00 IST
    draft_res = client.put(
        "/v1/admin/launch/draft",
        json={
            "enabled": True,
            "launch_date": "2026-12-25",
            "launch_time": "18:00",
            "display_timezone": "Asia/Kolkata",
            "headline": "<script>alert(1)</script>Something special is coming… ♡",
            "subtitle": "Bas thoda sa intezaar… 6 baje milte hain! ❤️",
            "secondary_text": "Your private world is almost here.",
            "countdown_enabled": True,
            "automatic_launch_enabled": True,
            "automatic_redirect_enabled": True,
            "text_alignment": "center",
            "overlay_opacity": 0.45,
            "focal_point_x": 50,
            "focal_point_y": 50,
        },
    )
    assert draft_res.status_code == 200
    assert "<script>" not in draft_res.json()["draft"]["headline"]

    # Draft edits must NOT affect published state yet
    assert client.get("/v1/public/launch-status").json()["publicAvailable"] is True

    # Publish launch gate
    pub_res = client.post("/v1/admin/launch/publish", json={"confirm_disable_prelaunch": False})
    assert pub_res.status_code == 200
    assert pub_res.json()["status"] == "prelaunch_active"
    assert pub_res.json()["public_available"] is False

    # 17:59:59 IST -> still gated
    clock_state["now"] = datetime(2026, 12, 25, 12, 29, 59, tzinfo=timezone.utc)
    invalidate_launch_gate_cache()
    assert client.get("/v1/public/launch-status").json()["publicAvailable"] is False
    gated = client.get("/v1/catalog/releases")
    assert gated.status_code == 503
    assert gated.json()["error"]["code"] == "prelaunch_gated"
    assert gated.headers["cache-control"].startswith("no-store")
    assert client.get("/v1/health").status_code == 200

    # 18:00:00 IST -> automatic release without restart or admin action
    clock_state["now"] = datetime(2026, 12, 25, 12, 30, 0, tzinfo=timezone.utc)
    invalidate_launch_gate_cache()
    released = client.get("/v1/public/launch-status")
    assert released.status_code == 200
    assert released.json()["publicAvailable"] is True
    assert released.json()["launched"] is True
    assert released.json()["status"] == "live"
    assert fake_db.launch_config is not None
    assert fake_db.launch_config.launch_completed_at is not None

    # Editing schedule after completed launch must NOT re-gate live app
    client.put(
        "/v1/admin/launch/draft",
        json={
            "enabled": True,
            "launch_date": "2026-12-30",
            "launch_time": "18:00",
            "display_timezone": "Asia/Kolkata",
            "headline": "Updated post-launch",
            "subtitle": "",
            "secondary_text": "",
            "countdown_enabled": True,
            "automatic_launch_enabled": True,
            "automatic_redirect_enabled": True,
            "text_alignment": "center",
            "overlay_opacity": 0.45,
            "focal_point_x": 50,
            "focal_point_y": 50,
        },
    )
    post_pub = client.post("/v1/admin/launch/publish", json={})
    assert post_pub.status_code == 200
    assert post_pub.json()["public_available"] is True

    # Emergency close & emergency open
    ec = client.post("/v1/admin/launch/emergency-close", json={"confirm": True, "reason": "Hotfix"})
    assert ec.status_code == 200
    assert ec.json()["status"] == "emergency_closed"
    assert client.get("/v1/catalog/releases").status_code == 503

    eo = client.post("/v1/admin/launch/emergency-open", json={"confirm": True})
    assert eo.status_code == 200
    assert eo.json()["public_available"] is True


def test_launch_image_upload_optimization_and_validation(launch_client):
    client, _, _, media_dir, _ = launch_client

    # Upload 2048x2048 WebP
    webp_bytes = _make_image_bytes("WEBP", (2048, 2048))
    up = client.post(
        "/v1/admin/launch/image",
        files={"file": ("launch.webp", webp_bytes, "image/webp")},
    )
    assert up.status_code == 200, up.text
    meta = up.json()["draft"]["image_metadata"]
    assert meta["width"] == 2048
    assert meta["height"] == 2048
    assert set(meta["variants"].keys()) == {"480", "768", "1080", "1440", "2048"}
    assert meta["warning"] is None

    # Serve responsive variant publicly
    asset_key = up.json()["draft"]["image_storage_key"]
    media_res = client.get(f"/v1/public/launch-media/{asset_key}/768.webp")
    assert media_res.status_code == 200
    assert media_res.headers["content-type"] == "image/webp"

    # Non-square JPG accepted with warning
    jpg_bytes = _make_image_bytes("JPEG", (1200, 800))
    up2 = client.post(
        "/v1/admin/launch/image",
        files={"file": ("wide.jpg", jpg_bytes, "image/jpeg")},
    )
    assert up2.status_code == 200
    assert up2.json()["draft"]["image_metadata"]["warning"]
    # Previous un-published draft asset cleaned up
    assert not (media_dir / "launch" / asset_key).exists()

    # Reject corrupt/non-image upload
    bad = client.post(
        "/v1/admin/launch/image",
        files={"file": ("fake.webp", b"not-an-image", "image/webp")},
    )
    assert bad.status_code == 422

    # Delete draft image
    rem = client.delete("/v1/admin/launch/image")
    assert rem.status_code == 200
    assert rem.json()["draft"]["image_storage_key"] is None


def test_admin_discover_media_preview_bypasses_prelaunch_gate(launch_client):
    from shanaya_api.discover_feed import upload_dir

    client, _, _, media_dir, _ = launch_client

    # Enable and publish launch gate so publicAvailable == False
    draft_res = client.put(
        "/v1/admin/launch/draft",
        json={
            "enabled": True,
            "launch_date": "2026-12-25",
            "launch_time": "18:00",
            "display_timezone": "Asia/Kolkata",
            "headline": "Coming soon",
            "subtitle": "",
            "secondary_text": "",
            "countdown_enabled": True,
            "automatic_launch_enabled": True,
            "automatic_redirect_enabled": True,
            "text_alignment": "center",
            "overlay_opacity": 0.45,
            "focal_point_x": 50,
            "focal_point_y": 50,
        },
    )
    assert draft_res.status_code == 200
    pub_res = client.post("/v1/admin/launch/publish", json={"confirm_disable_prelaunch": False})
    assert pub_res.status_code == 200
    assert pub_res.json()["public_available"] is False

    # Place a discover media file on disk (simulating photo or reel upload)
    dest_dir = upload_dir(media_dir)
    sample_bytes = _make_image_bytes("JPEG", (64, 64))
    (dest_dir / "sample_preview.jpg").write_bytes(sample_bytes)

    # Public discover media route remains gated during prelaunch
    public_res = client.get("/v1/discover/media/sample_preview.jpg")
    assert public_res.status_code == 503
    assert public_res.json()["error"]["code"] == "prelaunch_gated"

    # Admin discover media route bypasses prelaunch gate for authenticated admins
    admin_res = client.get("/v1/admin/discover/media/sample_preview.jpg")
    assert admin_res.status_code == 200
    assert admin_res.content == sample_bytes

    # Preview variant also works
    thumb_res = client.get("/v1/admin/discover/media/sample_preview.jpg?variant=preview")
    assert thumb_res.status_code == 200
    assert thumb_res.headers["content-type"] == "image/webp"
