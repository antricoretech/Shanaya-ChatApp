from dataclasses import dataclass

from redis.asyncio import Redis
from redis.backoff import NoBackoff
from redis.retry import Retry
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker, create_async_engine

from shanaya_api.core.settings import Settings


@dataclass
class Resources:
    engine: AsyncEngine
    sessions: async_sessionmaker
    redis: Redis

    async def close(self) -> None:
        try:
            await self.redis.aclose()
        finally:
            await self.engine.dispose()


def build_resources(settings: Settings) -> Resources:
    engine = create_async_engine(
        settings.database_url, echo=False, hide_parameters=True,
        pool_pre_ping=True, pool_size=settings.pool_size,
        max_overflow=settings.max_overflow, pool_timeout=settings.dependency_timeout,
        connect_args={"timeout": settings.dependency_timeout,
                      "command_timeout": settings.dependency_timeout},
    )
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    redis = Redis.from_url(
        settings.redis_url, decode_responses=True,
        socket_connect_timeout=settings.dependency_timeout,
        socket_timeout=settings.dependency_timeout, max_connections=10,
        retry=Retry(NoBackoff(), 0), health_check_interval=30,
    )
    return Resources(engine=engine, sessions=sessions, redis=redis)
