"""Server-side ASGI Launch Gate middleware for HTTP and WebSocket connections."""
from __future__ import annotations

from datetime import datetime
from fastapi.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from shanaya_api.launch.service import get_cached_gate_status

_BYPASS_PREFIXES = (
    "/v1/health",
    "/v1/ready",
    "/v1/live",
    "/v1/admin",
    "/v1/public/launch-status",
    "/v1/public/launch-media",
    "/v1/promotions/media",
    "/v1/seo",
)


def _is_exempt_path(path: str) -> bool:
    return any(path == p or path.startswith(p + "/") for p in _BYPASS_PREFIXES)


class LaunchGateMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        scope_type = scope.get("type")
        if scope_type not in ("http", "websocket"):
            await self.app(scope, receive, send)
            return

        path = scope.get("path", "")
        method = scope.get("method", "GET")
        if method == "OPTIONS" or _is_exempt_path(path):
            await self.app(scope, receive, send)
            return

        app = scope.get("app")
        state = getattr(app, "state", None)
        resources = getattr(state, "resources", None)
        settings = getattr(state, "settings", None)
        if resources is None or settings is None:
            await self.app(scope, receive, send)
            return

        clock_fn = getattr(state, "launch_clock", None)
        now = clock_fn() if callable(clock_fn) else None
        try:
            async with resources.sessions() as db:
                gate = await get_cached_gate_status(db, settings, now=now)
        except Exception:
            # Never break requests if launch_configs table hasn't been migrated in unit tests
            await self.app(scope, receive, send)
            return

        if gate.get("publicAvailable", True):
            await self.app(scope, receive, send)
            return

        if scope_type == "websocket":
            await send({"type": "websocket.close", "code": 4403, "reason": "prelaunch_gated"})
            return

        retry_after = 60
        try:
            launch_at = datetime.fromisoformat(gate["launchAt"])
            server_now = datetime.fromisoformat(gate["serverNow"])
            retry_after = max(1, min(3600, int((launch_at - server_now).total_seconds())))
        except Exception:
            pass

        response = JSONResponse(
            status_code=503,
            content={
                "error": {
                    "code": "prelaunch_gated",
                    "message": "Shanaya is launching soon. Public access will open automatically at launch time.",
                    "launchAt": gate.get("launchAt"),
                    "serverNow": gate.get("serverNow"),
                }
            },
            headers={
                "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
                "Pragma": "no-cache",
                "Retry-After": str(retry_after),
            },
        )
        await response(scope, receive, send)
