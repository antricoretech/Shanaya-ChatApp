"""Unit tests for Moments collections, search, library, and private chat photo isolation."""
from __future__ import annotations

from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

from cryptography.fernet import Fernet
import httpx

from shanaya_api.api.v1.catalog import _collection_is_public
from shanaya_api.auth.security import token_digest
from shanaya_api.core.resources import Resources
from shanaya_api.core.settings import Environment, Settings
from shanaya_api.db.models import (
    CatalogMedia,
    MomentCollection,
    User,
    utcnow,
)
from shanaya_api.main import create_app


def _test_settings(media_dir: Path) -> Settings:
    return Settings(
        environment=Environment.TEST,
        db_user="unit",
        db_name="unit_test",
        db_password="unit_password",
        redis_password="unit_password",
        outbox_key=Fernet.generate_key().decode(),
        llm_enabled=False,
        media_storage_dir=media_dir,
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


def test_collection_visibility_rules():
    now = utcnow()
    assert _collection_is_public(MomentCollection(slug="a", title="A", status="published"), now) is True
    assert _collection_is_public(MomentCollection(slug="b", title="B", status="draft"), now) is False
    assert _collection_is_public(MomentCollection(slug="c", title="C", status="archived"), now) is False
    assert _collection_is_public(MomentCollection(slug="d", title="D", status="scheduled", publish_at=now - timedelta(minutes=1)), now) is True
    assert _collection_is_public(MomentCollection(slug="e", title="E", status="scheduled", publish_at=now + timedelta(hours=1)), now) is False
    assert _collection_is_public(MomentCollection(slug="f", title="F", status="scheduled", publish_at=None), now) is False


async def test_moments_collections_library_and_chat_photo_isolation(tmp_path: Path):
    settings = _test_settings(tmp_path)
    u1_id, u2_id = uuid4(), uuid4()
    t1, t2 = "token-u1-0000000000000000", "token-u2-0000000000000000"
    users = {
        u1_id: User(id=u1_id, email_normalized="u1@example.com", display_name="U1", password_hash="h", status="active", email_verified_at=utcnow()),
        u2_id: User(id=u2_id, email_normalized="u2@example.com", display_name="U2", password_hash="h", status="active", email_verified_at=utcnow()),
    }
    sessions = {
        token_digest(t1): SimpleNamespace(
            id=uuid4(), user_id=u1_id, kind="authenticated", token_digest=token_digest(t1),
            csrf_secret="csrf-1", expires_at=utcnow() + timedelta(hours=1), last_seen_at=utcnow(),
            reauthenticated_at=None, revoked_at=None,
        ),
        token_digest(t2): SimpleNamespace(
            id=uuid4(), user_id=u2_id, kind="authenticated", token_digest=token_digest(t2),
            csrf_secret="csrf-2", expires_at=utcnow() + timedelta(hours=1), last_seen_at=utcnow(),
            reauthenticated_at=None, revoked_at=None,
        ),
    }

    conv_u1, conv_u2 = uuid4(), uuid4()
    gen_dir = tmp_path / "generated"
    (gen_dir / str(conv_u1)).mkdir(parents=True, exist_ok=True)
    (gen_dir / str(conv_u2)).mkdir(parents=True, exist_ok=True)
    (gen_dir / str(conv_u1) / "u1-private.png").write_bytes(b"png")
    (gen_dir / str(conv_u2) / "u2-private.png").write_bytes(b"png")

    col_pub = MomentCollection(
        id=uuid4(), slug="delhi-looks", title="Delhi Looks", description="Editorial",
        featured=True, featured_order=0, sort_order=0, status="published",
        created_at=utcnow(), updated_at=utcnow(),
    )
    col_draft = MomentCollection(
        id=uuid4(), slug="secret-draft", title="Secret Draft", description="Hidden",
        featured=False, featured_order=1, sort_order=1, status="draft",
        created_at=utcnow(), updated_at=utcnow(),
    )
    m1 = CatalogMedia(
        id=uuid4(), title="Morning Silk", collection="Delhi Looks", kind="photo",
        required_plan="Free", credit_price=0, category="Looks", description="Desc 1",
        preview_asset_key="m1.jpg", full_asset_key="m1.jpg", status="published",
        synthetic=True, created_at=utcnow(), updated_at=utcnow(),
    )

    def _make_db():
        db = MagicMock()
        db.begin = MagicMock(return_value=_SessionCtx(db))
        db.get = AsyncMock(side_effect=lambda model, pk: users.get(pk) if model is User else None)

        async def _scalar(stmt):
            sql = str(stmt)
            params = stmt.compile().params
            if "FROM sessions" in sql:
                for v in params.values():
                    if isinstance(v, str) and v in sessions:
                        return sessions[v]
                return None
            if "FROM moment_collections" in sql:
                for v in params.values():
                    if v == col_pub.slug or v == col_pub.id:
                        return col_pub
                    if v == col_draft.slug or v == col_draft.id:
                        return col_draft
                return None
            return None

        async def _scalars(stmt):
            sql = str(stmt)
            res = MagicMock()
            if "FROM moment_collections" in sql:
                res.all.return_value = [col_pub]
            elif "FROM catalog_media" in sql:
                res.all.return_value = [m1]
            elif "FROM media_favorites" in sql or "FROM media_unlocks" in sql:
                res.all.return_value = []
            else:
                res.all.return_value = []
            return res

        async def _execute(stmt):
            sql = str(stmt)
            params = stmt.compile().params
            res = MagicMock()
            if "FROM moment_collection_items" in sql:
                res.all.return_value = [(col_pub.id, m1)]
            elif "FROM conversations" in sql:
                if u1_id in params.values():
                    res.all.return_value = [(conv_u1, "U1 Chat")]
                elif u2_id in params.values():
                    res.all.return_value = [(conv_u2, "U2 Chat")]
                else:
                    res.all.return_value = []
            else:
                res.all.return_value = []
            return res

        db.scalar = AsyncMock(side_effect=_scalar)
        db.scalars = AsyncMock(side_effect=_scalars)
        db.execute = AsyncMock(side_effect=_execute)
        return db

    resources = Resources(engine=MagicMock(), sessions=lambda: _SessionCtx(_make_db()), redis=MagicMock())
    app = create_app(settings, lambda _: resources)
    app.state.settings = settings
    app.state.resources = resources

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        # Collections list + detail + draft 404
        cols_resp = await client.get("/v1/moments/collections")
        assert cols_resp.status_code == 200
        assert len(cols_resp.json()) == 1
        assert cols_resp.json()[0]["photo_count"] == 1

        pub_detail = await client.get("/v1/moments/collections/delhi-looks")
        assert pub_detail.status_code == 200
        assert len(pub_detail.json()["items"]) == 1

        draft_detail = await client.get("/v1/moments/collections/secret-draft")
        assert draft_detail.status_code == 404

        # Search & library auth gates
        search_resp = await client.get("/v1/moments/search?q=Silk")
        assert search_resp.status_code == 200
        assert search_resp.json()["total"] == 1
        assert (await client.get("/v1/moments/library/saved")).status_code == 401
        assert (await client.get("/v1/moments/library/unlocked")).status_code == 401

        # Private chat photo isolation: U1 only sees U1's photo, never U2's
        client.cookies.set(settings.cookie_name, t1)
        u1_gen = await client.get("/v1/media/generated")
        assert u1_gen.status_code == 200
        assert [p["filename"] for p in u1_gen.json()] == ["u1-private.png"]

        client.cookies.set(settings.cookie_name, t2)
        u2_gen = await client.get("/v1/media/generated")
        assert u2_gen.status_code == 200
        assert [p["filename"] for p in u2_gen.json()] == ["u2-private.png"]
