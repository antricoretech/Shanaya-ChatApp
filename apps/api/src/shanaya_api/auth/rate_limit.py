import asyncio
import base64
import hashlib
import hmac
from ipaddress import ip_address, ip_network

from redis.exceptions import RedisError

from shanaya_api.core.errors import ApiError

COUNTER = """
local count = redis.call('INCR', KEYS[1])
if count == 1 then redis.call('EXPIRE', KEYS[1], ARGV[1]) end
return {count, redis.call('TTL', KEYS[1])}
"""


def client_address(request, settings) -> str:
    peer = request.client.host if request.client else "unknown"
    try:
        current = ip_address(peer)
        trusted = [ip_network(value, strict=False) for value in settings.trusted_proxy_addresses]
        forwarded = request.headers.get("x-forwarded-for", "")
        if len(forwarded) > 512:
            return str(current)
        chain = forwarded.split(",") if forwarded else []
        for value in reversed(chain[-10:]):
            if not any(current in network for network in trusted):
                break
            current = ip_address(value.strip())
        return str(current)
    except ValueError:
        return peer


async def enforce_limit(request, operation: str, identifier: str = "", *, email=False, limit=None, window=None):
    settings = request.app.state.settings
    if settings.outbox_key is None:
        raise ApiError(503, "auth_unavailable", "Authentication is temporarily unavailable.")
    key = hashlib.sha256(base64.urlsafe_b64decode(settings.outbox_key.get_secret_value()) + b"rate-limit").digest()
    maximum = limit or (settings.email_rate_limit if email else settings.auth_rate_limit)
    duration = window or (settings.email_rate_window if email else settings.auth_rate_window)
    subjects = [("ip", client_address(request, settings), maximum * 10)]
    if identifier:
        subjects.append(("account", identifier, maximum))
    try:
        async with asyncio.timeout(settings.dependency_timeout):
            for kind, value, allowed in subjects:
                fingerprint = hmac.new(key, value.encode(), hashlib.sha256).hexdigest()
                bucket = f"{settings.rate_limit_prefix}:{operation}:{kind}:{fingerprint}"
                count, ttl = await request.app.state.resources.redis.eval(COUNTER, 1, bucket, duration)
                if count > allowed:
                    raise ApiError(429, "rate_limited", "Please wait before trying again.", headers={"Retry-After": str(max(1, ttl))})
    except (RedisError, OSError, TimeoutError):
        raise ApiError(503, "rate_limit_unavailable", "Authentication is temporarily unavailable.") from None
