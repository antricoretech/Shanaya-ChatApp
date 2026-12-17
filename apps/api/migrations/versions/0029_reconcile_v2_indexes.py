"""Reconcile V2.0 indexes on content_pack_unlocks, payment_orders, payment_provider_events, and moment_collections.

Revision ID: 0029_reconcile_v2_indexes
Revises: 0028_moment_collections
"""

from __future__ import annotations

from alembic import op

revision = "0029_reconcile_v2_indexes"
down_revision = "0028_moment_collections"
branch_labels = None
depends_on = None


def upgrade():
    op.create_index(
        "ix_content_pack_unlocks_pack_id",
        "content_pack_unlocks",
        ["pack_id"],
        unique=False,
        if_not_exists=True,
    )
    op.create_index(
        "ix_payment_orders_user_id",
        "payment_orders",
        ["user_id"],
        unique=False,
        if_not_exists=True,
    )
    op.create_index(
        "ix_payment_provider_events_order_id",
        "payment_provider_events",
        ["order_id"],
        unique=False,
        if_not_exists=True,
    )
    op.execute(
        "ALTER TABLE moment_collections DROP CONSTRAINT IF EXISTS moment_collections_slug_key"
    )


def downgrade():
    op.execute(
        "ALTER TABLE moment_collections ADD CONSTRAINT moment_collections_slug_key UNIQUE (slug)"
    )
    op.drop_index(
        "ix_payment_provider_events_order_id",
        table_name="payment_provider_events",
        if_exists=True,
    )
    op.drop_index(
        "ix_payment_orders_user_id",
        table_name="payment_orders",
        if_exists=True,
    )
    op.drop_index(
        "ix_content_pack_unlocks_pack_id",
        table_name="content_pack_unlocks",
        if_exists=True,
    )
