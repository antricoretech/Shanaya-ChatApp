"""Unit tests for OfferWall & Popup creative upload and serving via settings.media_storage_dir."""
from __future__ import annotations

import io
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
from starlette.datastructures import UploadFile

from shanaya_api.api.v1.admin.promotions import upload_promotion_creative
from shanaya_api.api.v1.promotions import serve_promotion_media


@pytest.mark.asyncio
async def test_upload_and_serve_promotion_creative_uses_media_storage_dir(tmp_path):
    settings = SimpleNamespace(media_storage_dir=tmp_path)
    tx_ctx = MagicMock()
    tx_ctx.__aenter__ = AsyncMock(return_value=None)
    tx_ctx.__aexit__ = AsyncMock(return_value=False)
    db = MagicMock()
    db.begin = MagicMock(return_value=tx_ctx)
    db_ctx = MagicMock()
    db_ctx.__aenter__ = AsyncMock(return_value=db)
    db_ctx.__aexit__ = AsyncMock(return_value=False)
    resources = SimpleNamespace(sessions=lambda: db_ctx)
    request = SimpleNamespace(
        app=SimpleNamespace(state=SimpleNamespace(settings=settings, resources=resources)),
        client=SimpleNamespace(host="127.0.0.1"),
        headers={},
    )
    admin = SimpleNamespace(admin_id=uuid4(), email="admin@shanaya.local", role="super_admin")
    upload = UploadFile(filename="launch-banner.jpg", file=io.BytesIO(b"\xff\xd8\xff\xe0" + b"0" * 64))

    with patch("shanaya_api.api.v1.admin.promotions.log_admin_action", new=AsyncMock()):
        res = await upload_promotion_creative(request=request, file=upload, admin=admin)

    assert res["media_key"].startswith("promo-")
    assert res["media_url"] == f"/api/v1/promotions/media/{res['media_key']}"

    served = await serve_promotion_media(filename=res["media_key"], request=request)
    assert served.status_code == 200
