"""Public Launch status and responsive launch media endpoints."""
from __future__ import annotations

import re
from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.responses import FileResponse, JSONResponse

from shanaya_api.core.errors import ApiError
from shanaya_api.launch.service import get_cached_gate_status

router = APIRouter(prefix="/public", tags=["public-launch"])

_ASSET_KEY_RE = re.compile(r"^launch-[a-f0-9]{16}$")
_FILENAME_RE = re.compile(r"^(master|480|768|1080|1440|2048)\.webp$")


@router.get("/launch-status")
async def get_public_launch_status(request: Request):
    settings = request.app.state.settings
    clock_fn = getattr(request.app.state, "launch_clock", None)
    now = clock_fn() if callable(clock_fn) else None
    async with request.app.state.resources.sessions() as db:
        payload = await get_cached_gate_status(db, settings, now=now)
    return JSONResponse(
        content=payload,
        headers={
            "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
            "Pragma": "no-cache",
        },
    )


@router.get("/launch-media/{asset_key}/{filename}")
async def get_public_launch_media(asset_key: str, filename: str, request: Request):
    if not _ASSET_KEY_RE.match(asset_key) or not _FILENAME_RE.match(filename):
        raise ApiError(404, "launch_media_not_found", "Launch media asset not found.")
    media_root: Path = request.app.state.settings.media_storage_dir
    base_dir = (media_root / "launch").resolve()
    target = (base_dir / asset_key / filename).resolve()
    if base_dir not in target.parents or not target.is_file():
        raise ApiError(404, "launch_media_not_found", "Launch media asset not found.")
    return FileResponse(
        target,
        media_type="image/webp",
        headers={
            "Cache-Control": "public, max-age=31536000, immutable",
            "X-Content-Type-Options": "nosniff",
        },
    )
