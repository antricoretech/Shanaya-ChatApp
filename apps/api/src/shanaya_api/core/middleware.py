import logging
from time import perf_counter
from uuid import UUID, uuid4

from starlette.datastructures import Headers
from starlette.middleware.cors import CORSMiddleware
from starlette.types import ASGIApp, Receive, Scope, Send

from shanaya_api.core.errors import error_response, request_id_context
from shanaya_api.core.infra_telemetry import record_api_outcome

logger = logging.getLogger("shanaya_api.requests")


class JsonCORSMiddleware(CORSMiddleware):
    def preflight_response(self, request_headers: Headers):
        response = super().preflight_response(request_headers)
        if response.status_code != 400:
            return response
        headers = dict(response.headers)
        headers.pop("content-length", None)
        headers.pop("content-type", None)
        return error_response(400, "cors_rejected", "CORS preflight rejected.", headers=headers)


class RequestContextMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        supplied = Headers(scope=scope).get("x-request-id", "")
        try:
            request_id = str(UUID(supplied)) if len(supplied) <= 36 else str(uuid4())
        except ValueError:
            request_id = str(uuid4())
        token = request_id_context.set(request_id)
        scope.setdefault("state", {})["request_id"] = request_id
        started_at = perf_counter()
        status = 500

        async def capture(message):
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                headers = [(key, value) for key, value in message.get("headers", []) if key.lower() != b"x-request-id"]
                message["headers"] = [*headers, (b"x-request-id", request_id.encode("ascii"))]
            await send(message)

        try:
            await self.app(scope, receive, capture)
        finally:
            route = getattr(scope.get("route"), "path", "unmatched")
            duration_ms = round((perf_counter() - started_at) * 1000, 2)
            record_api_outcome(
                method=scope.get("method", "GET"),
                path=scope.get("path", "/"),
                route=route,
                status=status,
                duration_ms=duration_ms,
            )
            logger.info("request.completed", extra={"request_id": request_id,
                        "method": scope["method"], "route": route, "status": status,
                        "duration_ms": duration_ms})
            request_id_context.reset(token)
