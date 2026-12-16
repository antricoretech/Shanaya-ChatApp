"""Automatic private memory support and origin expansion.

Revision ID: 0018_automatic_private_memory
Revises: 0017_reconcile_schema_drift
"""

from alembic import context, op
import sqlalchemy as sa

revision = "0018_automatic_private_memory"
down_revision = "0017_reconcile_schema_drift"
branch_labels = None
depends_on = None


def _app_role(connection):
    role = context.get_context().config.attributes.get("knowledge_application_role")
    if role and isinstance(role, str):
        return connection.dialect.identifier_preparer.quote(role)
    return None


def upgrade():
    connection = op.get_bind()
    app_role = _app_role(connection)

    # 1. Expand ck_private_memory_origin to allow 'auto_extracted'
    connection.execute(sa.text("""
        DO $$
        BEGIN
            IF EXISTS (
                SELECT 1 FROM pg_constraint c
                JOIN pg_class t ON c.conrelid = t.oid
                WHERE t.relname = 'private_memories' AND c.conname = 'ck_private_memory_origin'
            ) THEN
                ALTER TABLE private_memories DROP CONSTRAINT ck_private_memory_origin;
            END IF;
            ALTER TABLE private_memories ADD CONSTRAINT ck_private_memory_origin
                CHECK (origin IN ('user_authored', 'auto_extracted'));
        END $$;
    """))

    # 2. Add automatic_memory_enabled column to user_preferences
    connection.execute(sa.text("""
        DO $$
        BEGIN
            IF NOT EXISTS (
                SELECT 1 FROM information_schema.columns 
                WHERE table_name = 'user_preferences' AND column_name = 'automatic_memory_enabled'
            ) THEN
                ALTER TABLE user_preferences ADD COLUMN automatic_memory_enabled boolean NOT NULL DEFAULT true;
            END IF;
        END $$;
    """))


def downgrade():
    connection = op.get_bind()

    # Refuse rollback if auto_extracted records exist to prevent data loss
    count_auto = connection.scalar(sa.text("SELECT count(*) FROM private_memories WHERE origin = 'auto_extracted'"))
    if count_auto and count_auto > 0:
        raise RuntimeError(f"Refusing downgrade: {count_auto} auto_extracted private memory records exist.")

    connection.execute(sa.text("""
        DO $$
        BEGIN
            IF EXISTS (
                SELECT 1 FROM pg_constraint c
                JOIN pg_class t ON c.conrelid = t.oid
                WHERE t.relname = 'private_memories' AND c.conname = 'ck_private_memory_origin'
            ) THEN
                ALTER TABLE private_memories DROP CONSTRAINT ck_private_memory_origin;
            END IF;
            ALTER TABLE private_memories ADD CONSTRAINT ck_private_memory_origin
                CHECK (origin = 'user_authored');
        END $$;
    """))

    connection.execute(sa.text("""
        ALTER TABLE user_preferences DROP COLUMN IF EXISTS automatic_memory_enabled;
    """))
