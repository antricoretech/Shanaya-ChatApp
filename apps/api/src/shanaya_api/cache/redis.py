import asyncio

from redis.exceptions import RedisError


async def redis_available(client, timeout: float) -> bool:
    try:
        async with asyncio.timeout(timeout):
            return bool(await client.ping())
    except (RedisError, OSError, TimeoutError):
        return False
