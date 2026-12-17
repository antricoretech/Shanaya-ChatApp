"""Unit tests for GET/PATCH /v1/me/appearance preference endpoints."""
from __future__ import annotations

from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

from cryptography.fernet import Fernet
import httpx
import pytest

from shanaya_api.core.resources import Resources
from shanaya_api.core.settings import Environment, Settings
from shanaya_api.db.models import User, UserPreferences, utcnow
from shanaya_api.main import create_app


def _test_settings() -> Settings:
    return Settings(
        environment=Environment.TEST,
        db_user="unit",
        db_name="unit_test",
        db_password="unit_password",
        redis_password="unit_password",
        outbox_key=Fernet.generate_key().decode(),
        llm_enabled=False,
    )


class _SessionCtx:
    def __init__(self, db):
        self.db = db

    async def __aenter__(self):
        return self.db

    async def __aexit__(self, exc_type, exc, tb):
        return False

    def begin(self):
        return self


def _fake_app(prefs_by_user: dict, user_id):
    settings = _test_settings()
    user = User(
        id=user_id,
        email_normalized="u@example.com",
        display_name="User",
        password_hash="hash",
        status="active",
        email_verified_at=utcnow(),
    )
    session_row = SimpleNamespace(
        id=uuid4(),
        user_id=user_id,
        token_digest="digest",
        csrf_secret="csrf-ok",
        expires_at=utcnow() + timedelta(hours=1),
        last_seen_at=utcnow(),
        revoked_at=None,
    )

    db = MagicMock()

    async def _get(model, pk):
        if model is UserPreferences:
            return prefs_by_user.get(pk)
        if model is User:
            return user if pk == user_id else None
        return None

    def _add(obj):
        if isinstance(obj, UserPreferences):
            prefs_by_user[obj.user_id] = obj

    db.get = AsyncMock(side_effect=_get)
    db.add = MagicMock(side_effect=_add)
    db.execute = AsyncMock()
    db.scalar = AsyncMock(side_effect=[session_row, user, session_row, user])

    resources = Resources(
        engine=MagicMock(),
        sessions=lambda: _SessionCtx(db),
        redis=MagicMock(),
    )
    app = create_app(settings, lambda _: resources)
    app.state.settings = settings
    app.state.resources = resources
    return app, db


@pytest.mark.asyncio
async def test_appearance_requires_authentication():
    app, _ = _fake_app({}, uuid4())
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.get("/v1/me/appearance")
        assert res.status_code == 401
        res_patch = await client.patch("/v1/me/appearance", json={"theme": "rose-midnight"})
        assert res_patch.status_code in (401, 403)


@pytest.mark.asyncio
async def test_appearance_default_update_and_preserves_other_preferences(monkeypatch):
    from shanaya_api.auth import sessions as auth_sessions

    user_id = uuid4()
    other_user_id = uuid4()
    other_prefs = UserPreferences(
        user_id=other_user_id,
        release_notifications=True,
        default_conversation_mode="romantic",
        language_preference="hindi",
        appearance_theme="rose-midnight",
    )
    user_prefs = UserPreferences(
        user_id=user_id,
        release_notifications=True,
        default_conversation_mode="playful",
        language_preference="hinglish",
        appearance_theme=None,
    )
    store = {user_id: user_prefs, other_user_id: other_prefs}
    app, _ = _fake_app(store, user_id)

    identity = SimpleNamespace(
        user_id=user_id,
        session_id=uuid4(),
        csrf_secret="csrf-ok",
        recent_auth_at=utcnow(),
        email="u@example.com",
        display_name="User",
        email_verified=True,
        credential_version=1,
        created_at=utcnow(),
    )

    async def _fake_auth():
        return identity

    async def _fake_mut():
        return identity

    async def _fake_lock(db, ident, settings):
        return User(id=user_id, email_normalized="u@example.com", display_name="User", password_hash="x", status="active"), None

    app.dependency_overrides[auth_sessions.authenticated] = _fake_auth
    app.dependency_overrides[auth_sessions.mutation] = _fake_mut
    monkeypatch.setattr("shanaya_api.api.v1.accounts.lock_identity", _fake_lock)

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Default when appearance_theme is None -> atelier (source=default)
        r_get = await client.get("/v1/me/appearance")
        assert r_get.status_code == 200
        assert r_get.json() == {"theme": "atelier", "source": "default"}

        # 2. Invalid theme rejected with 422
        r_bad = await client.patch("/v1/me/appearance", json={"theme": "neon-green"})
        assert r_bad.status_code == 422

        # 3. Valid switch to rose-midnight updates only appearance_theme
        r_patch = await client.patch("/v1/me/appearance", json={"theme": "rose-midnight"})
        assert r_patch.status_code == 200
        assert r_patch.json() == {"theme": "rose-midnight", "source": "account"}
        assert user_prefs.appearance_theme == "rose-midnight"
        assert user_prefs.release_notifications is True
        assert user_prefs.default_conversation_mode == "playful"
        assert user_prefs.language_preference == "hinglish"

        # 4. Switch back to atelier
        r_patch2 = await client.patch("/v1/me/appearance", json={"theme": "atelier"})
        assert r_patch2.status_code == 200
        assert r_patch2.json() == {"theme": "atelier", "source": "account"}

        # 5. Other user remains isolated
        assert other_prefs.appearance_theme == "rose-midnight"
