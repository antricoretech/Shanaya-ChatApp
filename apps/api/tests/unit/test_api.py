import asyncio
from uuid import UUID, uuid4
from unittest.mock import AsyncMock

import httpx
import pytest
from fastapi import HTTPException
from pydantic import BaseModel, Field

from shanaya_api.api.v1 import health as health_module
from shanaya_api.core.errors import request_id_context
from shanaya_api.main import create_app


async def request(app, method="GET", path="/v1/health", **kwargs):
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            return await client.request(method, path, **kwargs)


async def test_health_uses_no_external_services(settings, resources):
    response = await request(create_app(settings, lambda _: resources))
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    resources.engine.connect.assert_not_called()
    resources.redis.ping.assert_not_awaited()
    resources.redis.aclose.assert_awaited_once()
    resources.engine.dispose.assert_awaited_once()


@pytest.mark.parametrize("database,migrations,redis_ok,required,status,label", [
    ("ok", "ok", True, False, 200, "ready"),
    ("ok", "ok", False, False, 200, "degraded"),
    ("ok", "ok", False, True, 503, "not_ready"),
    ("unavailable", "unavailable", True, False, 503, "not_ready"),
    ("ok", "not_current", True, False, 503, "not_ready"),
])
async def test_readiness_policy(settings, resources, monkeypatch, database, migrations, redis_ok, required, status, label):
    settings = settings.model_copy(update={"redis_required": required})
    monkeypatch.setattr(health_module, "database_status", AsyncMock(return_value=(database, migrations)))
    resources.redis.ping.return_value = redis_ok
    response = await request(create_app(settings, lambda _: resources), path="/v1/ready")
    assert response.status_code == status
    if status == 200:
        assert response.json()["status"] == label
        assert response.json()["checks"]["redis"] == ("ok" if redis_ok else "unavailable")
    else:
        assert response.json()["error"]["code"] == label
        assert response.json()["error"]["request_id"] == response.headers["x-request-id"]


@pytest.mark.parametrize("supplied", [None, "invalid", "x" * 200, str(uuid4())])
async def test_request_ids(settings, resources, supplied):
    response = await request(create_app(settings, lambda _: resources), headers={"X-Request-ID": supplied} if supplied else {})
    value = response.headers["x-request-id"]
    UUID(value)
    if supplied and len(supplied) == 36:
        assert value == supplied
    assert request_id_context.get() == ""


async def test_concurrent_request_context_is_isolated(settings, resources):
    app = create_app(settings, lambda _: resources)
    ids = [str(uuid4()), str(uuid4())]
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            responses = await asyncio.gather(*[client.get("/v1/health", headers={"X-Request-ID": value}) for value in ids])
    assert [response.headers["x-request-id"] for response in responses] == ids


@pytest.mark.parametrize("method,path,status", [("GET", "/missing", 404), ("POST", "/v1/health", 405)])
async def test_http_error_envelopes(settings, resources, method, path, status):
    response = await request(create_app(settings, lambda _: resources), method, path)
    assert response.status_code == status
    assert response.headers["content-type"].startswith("application/json")
    assert response.json()["error"]["code"] == "http_error"
    assert response.json()["error"]["request_id"] == response.headers["x-request-id"]
    if status == 405:
        assert "GET" in response.headers["allow"]


@pytest.mark.parametrize("payload", [{"quantity": "private-submitted-value"}, {"quantity": -1}, {}])
async def test_validation_does_not_echo_input(settings, resources, payload):
    class Probe(BaseModel):
        quantity: int = Field(ge=1)

    app = create_app(settings, lambda _: resources)

    @app.post("/test-only/validate")
    async def validate(payload: Probe):
        return payload

    response = await request(app, "POST", "/test-only/validate", json=payload)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"
    assert response.json()["error"]["details"]
    assert "private-submitted-value" not in response.text
    assert "input" not in response.json()["error"]["details"][0]


async def test_unexpected_error_is_safe_and_cors_enabled(settings, resources, capsys):
    app = create_app(settings, lambda _: resources)

    @app.get("/test-only/failure")
    async def failure():
        raise RuntimeError("private-database-password")

    response = await request(app, path="/test-only/failure?token=private-query-value", headers={"Origin": "http://localhost:3000"})
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "internal_error"
    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"
    assert response.json()["error"]["request_id"] == response.headers["x-request-id"]
    output = capsys.readouterr().out
    for private in ("private-database-password", "private-query-value"):
        assert private not in response.text + output
    assert '"exception_type": "RuntimeError"' in output


async def test_response_validation_is_generic_internal_error(settings, resources):
    class Probe(BaseModel):
        count: int

    app = create_app(settings, lambda _: resources)

    @app.get("/test-only/invalid-response", response_model=Probe)
    async def invalid_response():
        return {"count": "private-invalid-value"}

    response = await request(app, path="/test-only/invalid-response")
    assert response.status_code == 500
    assert "private-invalid-value" not in response.text


async def test_http_exception_detail_is_not_public(settings, resources):
    app = create_app(settings, lambda _: resources)

    @app.get("/test-only/http-error")
    async def endpoint():
        raise HTTPException(400, detail="private-internal-detail")

    response = await request(app, path="/test-only/http-error")
    assert response.status_code == 400
    assert "private-internal-detail" not in response.text


@pytest.mark.parametrize("origin,allowed", [("http://localhost:3000", True), ("https://unapproved.example", False)])
async def test_cors_simple_requests(settings, resources, origin, allowed):
    response = await request(create_app(settings, lambda _: resources), headers={"Origin": origin})
    assert response.status_code == 200
    assert ("access-control-allow-origin" in response.headers) == allowed
    assert "access-control-allow-credentials" not in response.headers
    if allowed:
        assert response.headers["access-control-expose-headers"] == "X-Request-ID"


@pytest.mark.parametrize("origin,method,status", [("http://localhost:3000", "GET", 200), ("https://unapproved.example", "GET", 400), ("http://localhost:3000", "POST", 400)])
async def test_cors_preflight(settings, resources, origin, method, status):
    response = await request(create_app(settings, lambda _: resources), "OPTIONS", headers={"Origin": origin, "Access-Control-Request-Method": method, "Access-Control-Request-Headers": "X-Request-ID"})
    assert response.status_code == status
    assert "x-request-id" in response.headers
    if status == 400:
        assert response.json()["error"]["code"] == "cors_rejected"


def test_openapi_contains_only_foundation_endpoints(settings):
    document = create_app(settings).openapi()
    assert {"/v1/health", "/v1/ready", "/v1/auth/login", "/v1/me", "/v1/payments/providers", "/v1/credits/summary"} <= set(document["paths"])
    assert not any("rag" in path for path in document["paths"])
    assert document["paths"]["/v1/ready"]["get"]["responses"]["503"]["content"]["application/json"]["schema"]["$ref"].endswith("/ErrorResponse")
    assert not any(name in document["components"]["schemas"] for name in ("User", "Message", "Subscription"))
