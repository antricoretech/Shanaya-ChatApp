from collections.abc import AsyncIterator

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession


def get_resources(request: Request):
    return request.app.state.resources


async def get_database_session(resources=Depends(get_resources)) -> AsyncIterator[AsyncSession]:
    """The caller owns commits; unfinished transactions always roll back."""
    async with resources.sessions() as session:
        try:
            yield session
        finally:
            if session.in_transaction():
                await session.rollback()
