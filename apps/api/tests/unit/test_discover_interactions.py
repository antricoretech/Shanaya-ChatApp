"""Unit tests for Discover feed visibility, synthetic-like removal, and durable per-user interactions."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

from cryptography.fernet import Fernet
import httpx
import pytest

from shanaya_api.core.resources import Resources
from shanaya_api.core.settings import Environment, Settings
from shanaya_api.db.models import DiscoverUserInteraction, User, utcnow
from shanaya_api.discover_daily import initial_discover_likes, maybe_run_daily_discover_likes_job
from shanaya_api.discover_feed import (
    is_post_visible_to_public,
    save_discover_posts,
    sort_discover_posts_newest_first,
    upload_dir,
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


def _build_discover_app(tmp_path: Path, interactions: dict[tuple, DiscoverUserInteraction], users: dict):
    settings = _test_settings(tmp_path)
    sessions_by_token = {}
    sessions_by_id = {}
    for uid, info in users.items():
        s_id = uuid4()
        row = SimpleNamespace(
            id=s_id,
            user_id=uid,
            kind="authenticated",
            token_digest=info["token_digest"],
            csrf_secret=info["csrf"],
            expires_at=utcnow() + timedelta(hours=1),
            last_seen_at=utcnow(),
            reauthenticated_at=None,
            revoked_at=None,
        )
        sessions_by_token[info["token_digest"]] = row
        sessions_by_id[s_id] = row

    def _make_db():
        db = MagicMock()
        db.begin = MagicMock(return_value=_SessionCtx(db))
        db.get = AsyncMock(side_effect=lambda model, key: users[key]["user"] if model is User and key in users else None)

        async def _scalar(stmt):
            sql = str(stmt)
            params = stmt.compile().params
            if "FROM sessions" in sql:
                for v in params.values():
                    if isinstance(v, str) and v in sessions_by_token:
                        return sessions_by_token[v]
                    if v in sessions_by_id:
                        return sessions_by_id[v]
                return None
            if "FROM users" in sql:
                for u in users.values():
                    if u["user"].id in params.values():
                        return u["user"]
                return None
            if "count(" in sql.lower() and "discover_user_interactions" in sql:
                pid = next((v for v in params.values() if isinstance(v, str)), None)
                return sum(1 for (uid, p), row in interactions.items() if p == pid and row.liked)
            if "FROM discover_user_interactions" in sql:
                uid = next((v for v in params.values() if hasattr(v, "hex") or v in users), None)
                pid = next((v for v in params.values() if isinstance(v, str)), None)
                return interactions.get((uid, pid))
            return None

        async def _execute(stmt):
            sql = str(stmt)
            params = stmt.compile().params
            if "INSERT INTO discover_user_interactions" in sql:
                uid = params.get("user_id")
                pid = params.get("post_id")
                existing = interactions.get((uid, pid))
                if existing is None:
                    interactions[(uid, pid)] = DiscoverUserInteraction(
                        id=uuid4(),
                        user_id=uid,
                        post_id=pid,
                        liked=bool(params.get("liked", False)),
                        saved=bool(params.get("saved", False)),
                        liked_at=params.get("liked_at"),
                        saved_at=params.get("saved_at"),
                        created_at=utcnow(),
                        updated_at=utcnow(),
                    )
                else:
                    do_update_sql = sql.split("DO UPDATE SET")[1]
                    for col, val in getattr(stmt._post_values_clause, "update_values_to_set", []):
                        col_name = getattr(col, "key", str(col))
                        raw_val = getattr(val, "value", val)
                        if col_name == "liked":
                            existing.liked = bool(raw_val)
                        elif col_name == "saved":
                            existing.saved = bool(raw_val)
                        elif col_name == "liked_at":
                            existing.liked_at = raw_val
                        elif col_name == "saved_at":
                            existing.saved_at = raw_val
                    existing.updated_at = utcnow()
                res = MagicMock()
                return res

            res = MagicMock()
            if "count(" in sql.lower() and "discover_user_interactions" in sql:
                counts: dict[str, int] = {}
                for (_, pid), row in interactions.items():
                    if row.liked:
                        counts[pid] = counts.get(pid, 0) + 1
                res.all.return_value = list(counts.items())
                return res
            if "FROM discover_user_interactions" in sql:
                uid = next((v for v in params.values() if v in users), None)
                rows = [
                    (row.post_id, row.liked, row.saved)
                    for (u, _), row in interactions.items()
                    if u == uid
                ]
                res.all.return_value = rows
                return res
            res.all.return_value = []
            return res

        db.scalar = AsyncMock(side_effect=_scalar)
        db.execute = AsyncMock(side_effect=_execute)
        return db

    resources = Resources(
        engine=MagicMock(),
        sessions=lambda: _SessionCtx(_make_db()),
        redis=MagicMock(),
    )
    app = create_app(settings, lambda _: resources)
    app.state.settings = settings
    app.state.resources = resources
    return app, settings


def test_discover_visibility_and_sort_order():
    now = datetime(2026, 12, 18, 12, 0, tzinfo=timezone.utc)
    assert is_post_visible_to_public({"status": "published"}, now=now) is True
    assert is_post_visible_to_public({"status": "draft"}, now=now) is False
    assert is_post_visible_to_public({"status": "archived"}, now=now) is False
    assert is_post_visible_to_public({"status": "scheduled", "publish_at": "2026-12-18T11:00:00+00:00"}, now=now) is True
    assert is_post_visible_to_public({"status": "scheduled", "publish_at": "2026-12-18T13:00:00+00:00"}, now=now) is False
    assert is_post_visible_to_public({"status": "scheduled"}, now=now) is False

    ordered = sort_discover_posts_newest_first([
        {"id": "old", "created_at": "2026-12-15T10:00:00+00:00", "sort_order": 0},
        {"id": "new", "created_at": "2026-12-17T10:00:00+00:00", "sort_order": 0},
        {"id": "pinned", "created_at": "2026-12-10T10:00:00+00:00", "sort_order": -10},
    ])
    assert [p["id"] for p in ordered] == ["pinned", "new", "old"]


async def test_synthetic_likes_disabled(tmp_path: Path):
    settings = _test_settings(tmp_path)
    assert initial_discover_likes(settings) == 0
    assert await maybe_run_daily_discover_likes_job(MagicMock(), settings) is False


async def test_discover_media_guard_and_interactions(tmp_path: Path):
    dest = upload_dir(tmp_path)
    (dest / "pub.jpg").write_bytes(b"pub-bytes")
    (dest / "draft.jpg").write_bytes(b"draft-bytes")
    (dest / "future.jpg").write_bytes(b"future-bytes")

    save_discover_posts(tmp_path, [
        {
            "id": "post-pub",
            "title": "Public Look",
            "caption": "Hello",
            "kind": "photo",
            "media_urls": ["/api/v1/discover/media/pub.jpg"],
            "status": "published",
            "created_at": "2026-12-18T08:00:00+00:00",
        },
        {
            "id": "post-draft",
            "title": "Draft Look",
            "caption": "Hidden",
            "kind": "photo",
            "media_urls": ["/api/v1/discover/media/draft.jpg"],
            "status": "draft",
            "created_at": "2026-12-18T09:00:00+00:00",
        },
        {
            "id": "post-future",
            "title": "Future Scheduled Look",
            "caption": "Later",
            "kind": "photo",
            "media_urls": ["/api/v1/discover/media/future.jpg"],
            "status": "scheduled",
            "publish_at": (utcnow() + timedelta(days=2)).isoformat(),
            "created_at": "2026-12-18T10:00:00+00:00",
        },
    ])

    from shanaya_api.auth.security import token_digest

    u1_id, u2_id = uuid4(), uuid4()
    t1, t2 = "token-u1-0000000000000000", "token-u2-0000000000000000"
    users = {
        u1_id: {
            "user": User(id=u1_id, email_normalized="u1@example.com", display_name="U1", password_hash="h", status="active", email_verified_at=utcnow()),
            "token_digest": token_digest(t1),
            "csrf": "csrf-u1",
        },
        u2_id: {
            "user": User(id=u2_id, email_normalized="u2@example.com", display_name="U2", password_hash="h", status="active", email_verified_at=utcnow()),
            "token_digest": token_digest(t2),
            "csrf": "csrf-u2",
        },
    }
    interactions: dict[tuple, DiscoverUserInteraction] = {}
    app, settings = _build_discover_app(tmp_path, interactions, users)
    cookie_name = settings.cookie_name
    origin_headers = {"Origin": settings.public_origin}

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        # Media guard: published OK, draft & future scheduled 404
        assert (await client.get("/v1/discover/media/pub.jpg")).status_code == 200
        assert (await client.get("/v1/discover/media/draft.jpg")).status_code == 404
        assert (await client.get("/v1/discover/media/future.jpg")).status_code == 404

        # Guest feed shows only published post and 0 likes; kind=saved requires auth
        feed_guest = await client.get("/v1/discover/feed")
        assert feed_guest.status_code == 200
        assert [p["id"] for p in feed_guest.json()["items"]] == ["post-pub"]
        assert feed_guest.json()["items"][0]["likes"] == 0
        assert (await client.get("/v1/discover/feed?kind=saved")).status_code == 401

        # Guest cannot mutate; missing CSRF fails
        assert (await client.put("/v1/discover/feed/post-pub/like", headers=origin_headers)).status_code == 401
        assert (
            await client.put(
                "/v1/discover/feed/post-pub/like",
                cookies={cookie_name: t1},
                headers=origin_headers,
            )
        ).status_code == 403

        # Cannot like draft/unpublished post
        assert (
            await client.put(
                "/v1/discover/feed/post-draft/like",
                cookies={cookie_name: t1},
                headers={**origin_headers, "X-CSRF-Token": "csrf-u1"},
            )
        ).status_code == 404

        # User 1 likes idempotently (PUT twice + POST compatibility alias) -> likes == 1
        for method in ("PUT", "PUT", "POST"):
            resp = await client.request(
                method,
                "/v1/discover/feed/post-pub/like",
                cookies={cookie_name: t1},
                headers={**origin_headers, "X-CSRF-Token": "csrf-u1"},
            )
            assert resp.status_code == 200
            assert resp.json() == {"id": "post-pub", "liked": True, "saved": False, "likes": 1}

        # User 1 saves -> saved == True
        save_resp = await client.put(
            "/v1/discover/feed/post-pub/save",
            cookies={cookie_name: t1},
            headers={**origin_headers, "X-CSRF-Token": "csrf-u1"},
        )
        assert save_resp.status_code == 200
        assert save_resp.json() == {"id": "post-pub", "liked": True, "saved": True, "likes": 1}

        # User 2 sees likes == 1, liked == False, saved == False (account isolation)
        feed_u2 = await client.get("/v1/discover/feed", cookies={cookie_name: t2})
        assert feed_u2.status_code == 200
        assert feed_u2.json()["items"][0]["likes"] == 1
        assert feed_u2.json()["items"][0]["liked"] is False
        assert feed_u2.json()["items"][0]["saved"] is False
        saved_u2 = await client.get("/v1/discover/saved", cookies={cookie_name: t2})
        assert saved_u2.status_code == 200
        assert saved_u2.json()["items"] == []

        # User 1 sees saved post in /discover/saved
        saved_u1 = await client.get("/v1/discover/saved", cookies={cookie_name: t1})
        assert saved_u1.status_code == 200
        assert [p["id"] for p in saved_u1.json()["items"]] == ["post-pub"]

        # User 1 unlikes and unsaves
        unlike_resp = await client.delete(
            "/v1/discover/feed/post-pub/like",
            cookies={cookie_name: t1},
            headers={**origin_headers, "X-CSRF-Token": "csrf-u1"},
        )
        assert unlike_resp.status_code == 200
        assert unlike_resp.json() == {"id": "post-pub", "liked": False, "saved": True, "likes": 0}
        unsave_resp = await client.delete(
            "/v1/discover/feed/post-pub/save",
            cookies={cookie_name: t1},
            headers={**origin_headers, "X-CSRF-Token": "csrf-u1"},
        )
        assert unsave_resp.status_code == 200
        assert unsave_resp.json() == {"id": "post-pub", "liked": False, "saved": False, "likes": 0}

        # Concurrent likes & saves from same user stay idempotent (likes == 1)
        import asyncio
        concurrent_likes = await asyncio.gather(*[
            client.put(
                "/v1/discover/feed/post-pub/like",
                cookies={cookie_name: t1},
                headers={**origin_headers, "X-CSRF-Token": "csrf-u1"},
            )
            for _ in range(5)
        ])
        assert all(r.status_code == 200 for r in concurrent_likes)
        assert concurrent_likes[-1].json()["likes"] == 1

        # Backward compatibility: feed items include legacy keys expected by older consumers
        compat_feed = await client.get("/v1/discover/feed", cookies={cookie_name: t1})
        assert compat_feed.status_code == 200
        item = compat_feed.json()["items"][0]
        for key in ("id", "title", "caption", "kind", "media_urls", "likes", "status", "created_at"):
            assert key in item
