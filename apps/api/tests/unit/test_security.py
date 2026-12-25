from types import SimpleNamespace
import pytest
from shanaya_api.auth.security import validated_password, normalize_email, random_token, token_digest
from shanaya_api.auth.rate_limit import client_address
from shanaya_api.core.errors import ApiError


@pytest.mark.parametrize("value", ["short", "123456789012345", "passwordpasswordpassword"])
def test_password_policy(value):
    with pytest.raises(ApiError):
        validated_password(value)


def test_normalization_and_random_digests():
    assert normalize_email("Friend@EXAMPLE.com") == "friend@example.com"
    assert validated_password("fifteen characters are required")
    raw = random_token()
    assert len(token_digest(raw)) == 64 and token_digest(raw) != raw
    assert random_token() != raw


def test_only_explicit_proxy_addresses_are_trusted():
    request = SimpleNamespace(client=SimpleNamespace(host="127.0.0.1"), headers={"x-forwarded-for": "203.0.113.4"})
    assert client_address(request, SimpleNamespace(trusted_proxy_addresses=[])) == "127.0.0.1"
    assert client_address(request, SimpleNamespace(trusted_proxy_addresses=["127.0.0.1/32"])) == "203.0.113.4"


def test_production_cookie_and_configuration(settings):
    production = type(settings)(**{**settings.model_dump(), 'environment': 'production',
        'public_origin': 'https://shanaya.example', 'cors_origins': ['https://shanaya.example'],
        'smtp_sender': 'no-reply@shanaya.example', 'smtp_start_tls': True})
    assert production.cookie_name == '__Host-shanaya_session'
    assert production.secure_cookies
    from starlette.responses import Response
    from shanaya_api.auth.sessions import clear_cookie
    response = Response()
    clear_cookie(response, production)
    cookie = response.headers['set-cookie']
    assert 'HttpOnly' in cookie and 'Secure' in cookie and 'Domain=' not in cookie and 'Path=/' in cookie
    assert 'Max-Age=0' in cookie


def test_local_billing_simulator_cannot_be_enabled_in_production(settings):
    from pydantic import ValidationError
    with pytest.raises(ValidationError):
        type(settings)(**{**settings.model_dump(), 'environment': 'production',
            'public_origin': 'https://shanaya.example', 'cors_origins': ['https://shanaya.example'],
            'smtp_sender': 'no-reply@shanaya.example', 'smtp_start_tls': True,
            'billing_simulator_enabled': True})


def test_reject_universal_trusted_proxies(settings):
    from pydantic import ValidationError
    with pytest.raises(ValidationError):
        type(settings)(**{**settings.model_dump(), 'trusted_proxy_addresses': ['0.0.0.0/0']})


def test_private_memory_requires_owner_gate_and_separate_valid_key(settings):
    from cryptography.fernet import Fernet
    from pydantic import SecretStr, ValidationError

    base = settings.model_dump()
    with pytest.raises(ValidationError, match="explicit privacy/security owner gate"):
        type(settings)(**{**base, 'private_memory_enabled': True,
            'private_memory_privacy_gate_approved': False,
            'memory_encryption_key': SecretStr(Fernet.generate_key().decode())})
    with pytest.raises(ValidationError, match="separate encryption key"):
        type(settings)(**{**base, 'private_memory_enabled': True,
            'private_memory_privacy_gate_approved': True, 'memory_encryption_key': None})
    with pytest.raises(ValidationError, match="must be a Fernet key"):
        type(settings)(**{**base, 'private_memory_enabled': False,
            'memory_encryption_key': SecretStr('not-a-valid-fernet-key')})
    # Production allows private_memory_enabled with privacy gate + Fernet key, while still blocking billing_simulator
    prod_ok = type(settings)(**{
        **base,
        'environment': 'production',
        'public_origin': 'https://shanaya.quietchat.in',
        'cors_origins': ['https://shanaya.quietchat.in'],
        'smtp_encryption': 'starttls',
        'smtp_sender': 'noreply@shanaya.quietchat.in',
        'private_memory_enabled': True,
        'private_memory_privacy_gate_approved': True,
        'memory_encryption_key': SecretStr(Fernet.generate_key().decode()),
        'billing_simulator_enabled': False,
    })
    assert prod_ok.private_memory_enabled is True
    with pytest.raises(ValidationError, match="Local billing simulator"):
        type(settings)(**{**prod_ok.model_dump(), 'billing_simulator_enabled': True})


def test_semantic_memory_is_off_by_default_and_requires_gates(settings):
    from cryptography.fernet import Fernet
    from pydantic import SecretStr, ValidationError

    assert settings.private_memory_semantic_enabled is False
    base = settings.model_dump()
    with pytest.raises(ValidationError, match="owner privacy gate"):
        type(settings)(**{**base, 'private_memory_semantic_enabled': True,
            'knowledge_embedding_worker_url': 'http://127.0.0.1:19102'})
    with pytest.raises(ValidationError, match="approved loopback embedding worker"):
        type(settings)(**{**base, 'private_memory_semantic_enabled': True,
            'private_memory_enabled': True, 'private_memory_privacy_gate_approved': True,
            'memory_encryption_key': SecretStr(Fernet.generate_key().decode())})


@pytest.mark.asyncio
async def test_request_body_is_bounded(settings, resources):
    import httpx
    from shanaya_api.main import create_app
    app = create_app(settings, resource_factory=lambda _: resources)
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url='http://test') as client:
            response = await client.post('/v1/auth/register', content=b'x' * 65537)
    assert response.status_code == 413
    assert response.json()['error']['code'] == 'request_too_large'


@pytest.mark.asyncio
@pytest.mark.parametrize('origin,expected', [('http://localhost:3000', 200), ('https://evil.example', 400)])
async def test_auth_preflight_credentials(settings, resources, origin, expected):
    import httpx
    from shanaya_api.main import create_app
    settings = settings.model_copy(update={'cors_credentials': True, 'cors_methods': ['GET', 'POST']})
    app = create_app(settings, resource_factory=lambda _: resources)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url='http://test') as client:
        response = await client.options('/v1/auth/login', headers={'Origin': origin, 'Access-Control-Request-Method': 'POST', 'Access-Control-Request-Headers': 'x-csrf-token,content-type'})
    assert response.status_code == expected
    if expected == 200:
        assert response.headers['access-control-allow-credentials'] == 'true'
        assert response.headers['access-control-allow-origin'] == origin
    else:
        assert 'access-control-allow-origin' not in response.headers


@pytest.mark.asyncio
async def test_issued_production_cookie_is_secure_host_only(settings):
    from unittest.mock import AsyncMock
    from starlette.responses import Response
    from shanaya_api.core.settings import Environment
    from shanaya_api.auth.sessions import new_session
    response = Response()
    settings = settings.model_copy(update={'environment': Environment.PRODUCTION})
    db = SimpleNamespace(add=lambda _: None, flush=AsyncMock())
    csrf = await new_session(db, settings, response)
    cookie = response.headers['set-cookie']
    assert '__Host-shanaya_session=' in cookie and 'Secure' in cookie and 'HttpOnly' in cookie
    assert 'Domain=' not in cookie and 'Path=/' in cookie and len(csrf) >= 40


@pytest.mark.asyncio
async def test_startup_rejects_missing_outbox_key(settings, resources):
    from shanaya_api.main import create_app
    app = create_app(settings.model_copy(update={'outbox_key': None}), resource_factory=lambda _: resources)
    with pytest.raises(RuntimeError, match='SHANAYA_OUTBOX_KEY'):
        async with app.router.lifespan_context(app):
            pass
