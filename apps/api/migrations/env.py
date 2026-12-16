import asyncio
import os
import re
from pathlib import Path

from alembic import context
from dotenv import dotenv_values
from sqlalchemy.engine import make_url
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from shanaya_api.core.settings import load_settings
from shanaya_api.db.base import Base
from shanaya_api.db import models  # Register reviewed models for autogeneration.
import shanaya_api.knowledge.models  # Register the reviewed Task 006 schema.

target_metadata = Base.metadata


def migration_url(settings):
    """Use the bootstrap role only for explicit Alembic commands.

    The application process never calls this function and never needs the
    extension-installation credential.
    """
    env_path = Path(os.environ.get("SHANAYA_ENV_FILE", ".env"))
    values = dotenv_values(env_path) if env_path.exists() else {}
    user = os.environ.get("SHANAYA_POSTGRES_USER", values.get("SHANAYA_POSTGRES_USER"))
    password = os.environ.get("SHANAYA_POSTGRES_PASSWORD", values.get("SHANAYA_POSTGRES_PASSWORD"))
    if not user or not password or password == "REPLACE_ME":
        return settings.database_url
    return make_url(settings.database_url).set(username=user, password=password)


def private_environment_values():
    env_path = Path(os.environ.get("SHANAYA_ENV_FILE", ".env"))
    return dotenv_values(env_path) if env_path.exists() else {}


def configure_and_run(connection):
    app_role = context.config.attributes.get("knowledge_application_role")
    role = connection.dialect.identifier_preparer.quote(app_role) if app_role else None
    context.configure(connection=connection, target_metadata=target_metadata,
                      compare_type=True)
    with context.begin_transaction():
        if role:
            connection.execute(text(f"SET ROLE {role}"))
        context.run_migrations()


async def online():
    settings = load_settings()
    private_values = private_environment_values()
    context.config.attributes["knowledge_application_role"] = settings.db_user
    context.config.attributes["knowledge_operator_password"] = os.environ.get(
        "SHANAYA_KNOWLEDGE_OPERATOR_PASSWORD",
        private_values.get("SHANAYA_KNOWLEDGE_OPERATOR_PASSWORD"),
    )
    engine = create_async_engine(migration_url(settings), poolclass=NullPool, hide_parameters=True)
    try:
        async with engine.connect() as connection:
            await connection.run_sync(configure_and_run)
    finally:
        await engine.dispose()


if context.is_offline_mode():
    context.configure(url=load_settings().database_url, target_metadata=target_metadata,
                      literal_binds=True, dialect_opts={"paramstyle": "named"})
    with context.begin_transaction():
        context.run_migrations()
else:
    asyncio.run(online())
