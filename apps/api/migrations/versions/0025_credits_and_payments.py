"""Add credits, ledger, packs, subscription plans, and payment provider tables.

Revision ID: 0025_credits_and_payments
Revises: 0024_message_reaction
"""

from __future__ import annotations

from alembic import context, op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0025_credits_and_payments"
down_revision = "0024_message_reaction"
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

    connection.execute(sa.text("RESET ROLE"))
    if app_role:
        connection.execute(sa.text(f"SET ROLE {app_role}"))

    inspector = sa.inspect(connection)
    existing_tables = set(inspector.get_table_names())

    def add_col_if_missing(table: str, col: sa.Column):
        cols = {c["name"] for c in inspector.get_columns(table)}
        if col.name not in cols:
            op.add_column(table, col)

    add_col_if_missing("media_unlocks", sa.Column("unlock_source", sa.String(24), nullable=False, server_default="subscription"))
    add_col_if_missing("media_unlocks", sa.Column("credits_spent", sa.Integer(), nullable=False, server_default="0"))

    add_col_if_missing("generations", sa.Column("billing_action", sa.String(24), nullable=False, server_default="chat_message"))
    add_col_if_missing("generations", sa.Column("billing_source", sa.String(32), nullable=True))
    add_col_if_missing("generations", sa.Column("credits_charged", sa.Integer(), nullable=False, server_default="0"))

    add_col_if_missing("catalog_media", sa.Column("credit_price", sa.Integer(), nullable=False, server_default="0"))

    if "credit_wallets" not in existing_tables:
        op.create_table(
            "credit_wallets",
            sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
            sa.Column("balance", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("free_messages_used", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.CheckConstraint("balance >= 0", name="ck_credit_wallet_balance_nonneg"),
            sa.CheckConstraint("free_messages_used >= 0", name="ck_credit_wallet_free_used_nonneg"),
        )

    if "credit_ledger" not in existing_tables:
        op.create_table(
            "credit_ledger",
            sa.Column("id", sa.Uuid(), primary_key=True),
            sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("action_type", sa.String(32), nullable=False),
            sa.Column("source", sa.String(32), nullable=False),
            sa.Column("amount", sa.Integer(), nullable=False),
            sa.Column("resulting_balance", sa.Integer(), nullable=False),
            sa.Column("status", sa.String(20), nullable=False, server_default="completed"),
            sa.Column("related_type", sa.String(40), nullable=True),
            sa.Column("related_id", sa.String(120), nullable=True),
            sa.Column("idempotency_key", sa.String(140), nullable=False),
            sa.Column("reason", sa.String(300), nullable=True),
            sa.Column("actor_admin_id", sa.Uuid(), sa.ForeignKey("admin_users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint("idempotency_key", name="uq_credit_ledger_idempotency"),
            sa.CheckConstraint(
                "action_type IN ('chat_message','image_request','content_unlock','pack_unlock','purchase','subscription_grant','admin_adjustment','refund','dispute_reversal')",
                name="ck_credit_ledger_action",
            ),
            sa.CheckConstraint(
                "source IN ('free_allowance','subscription_allowance','purchased_credits','payment','admin')",
                name="ck_credit_ledger_source",
            ),
            sa.CheckConstraint(
                "status IN ('reserved','completed','refunded','reversed','flagged')",
                name="ck_credit_ledger_status",
            ),
        )
        op.create_index("ix_credit_ledger_user_id", "credit_ledger", ["user_id"])
        op.create_index("ix_credit_ledger_user_created", "credit_ledger", ["user_id", "created_at"])

    if "credit_packs" not in existing_tables:
        op.create_table(
            "credit_packs",
            sa.Column("id", sa.Uuid(), primary_key=True),
            sa.Column("name", sa.String(100), nullable=False),
            sa.Column("description", sa.String(400), nullable=False, server_default=""),
            sa.Column("credits", sa.Integer(), nullable=False),
            sa.Column("bonus_credits", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("price_minor", sa.Integer(), nullable=False),
            sa.Column("currency", sa.String(8), nullable=False, server_default="INR"),
            sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("starts_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("ends_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("max_purchases_per_user", sa.Integer(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.CheckConstraint("credits > 0", name="ck_credit_pack_credits_pos"),
            sa.CheckConstraint("bonus_credits >= 0", name="ck_credit_pack_bonus_nonneg"),
            sa.CheckConstraint("price_minor > 0", name="ck_credit_pack_price_pos"),
        )

    if "content_packs" not in existing_tables:
        op.create_table(
            "content_packs",
            sa.Column("id", sa.Uuid(), primary_key=True),
            sa.Column("title", sa.String(120), nullable=False),
            sa.Column("description", sa.String(500), nullable=False, server_default=""),
            sa.Column("credit_price", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("required_plan", sa.String(20), nullable=False, server_default="Free"),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
            sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.CheckConstraint("credit_price >= 0", name="ck_content_pack_price_nonneg"),
        )

    if "content_pack_items" not in existing_tables:
        op.create_table(
            "content_pack_items",
            sa.Column("id", sa.Uuid(), primary_key=True),
            sa.Column("pack_id", sa.Uuid(), sa.ForeignKey("content_packs.id", ondelete="CASCADE"), nullable=False),
            sa.Column("media_id", sa.Uuid(), sa.ForeignKey("catalog_media.id", ondelete="CASCADE"), nullable=False),
            sa.UniqueConstraint("pack_id", "media_id", name="uq_content_pack_item"),
        )
        op.create_index("ix_content_pack_items_pack_id", "content_pack_items", ["pack_id"])
        op.create_index("ix_content_pack_items_media_id", "content_pack_items", ["media_id"])

    if "content_pack_unlocks" not in existing_tables:
        op.create_table(
            "content_pack_unlocks",
            sa.Column("id", sa.Uuid(), primary_key=True),
            sa.Column("owner_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("pack_id", sa.Uuid(), sa.ForeignKey("content_packs.id", ondelete="CASCADE"), nullable=False),
            sa.Column("unlock_source", sa.String(24), nullable=False, server_default="purchased_credits"),
            sa.Column("credits_spent", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint("owner_id", "pack_id", name="uq_content_pack_unlock_owner"),
        )
        op.create_index("ix_content_pack_unlocks_owner_id", "content_pack_unlocks", ["owner_id"])

    if "subscription_plans" not in existing_tables:
        op.create_table(
            "subscription_plans",
            sa.Column("code", sa.String(40), primary_key=True),
            sa.Column("name", sa.String(100), nullable=False),
            sa.Column("description", sa.String(500), nullable=False, server_default=""),
            sa.Column("price_minor", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("currency", sa.String(8), nullable=False, server_default="INR"),
            sa.Column("billing_period_days", sa.Integer(), nullable=False, server_default="30"),
            sa.Column("chat_messages_allowance", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("image_requests_allowance", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("moments_allowance", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("exclusive_content_access", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("included_collections", postgresql.JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
            sa.Column("rollover_enabled", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("rollover_cap", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.CheckConstraint("price_minor >= 0", name="ck_sub_plan_price_nonneg"),
            sa.CheckConstraint("billing_period_days > 0", name="ck_sub_plan_period_pos"),
            sa.CheckConstraint("chat_messages_allowance >= 0", name="ck_sub_plan_chat_nonneg"),
            sa.CheckConstraint("image_requests_allowance >= 0", name="ck_sub_plan_img_nonneg"),
            sa.CheckConstraint("moments_allowance >= 0", name="ck_sub_plan_moments_nonneg"),
        )

    if "subscription_period_allowances" not in existing_tables:
        op.create_table(
            "subscription_period_allowances",
            sa.Column("id", sa.Uuid(), primary_key=True),
            sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("plan_code", sa.String(40), nullable=False),
            sa.Column("period_start", sa.DateTime(timezone=True), nullable=False),
            sa.Column("period_end", sa.DateTime(timezone=True), nullable=False),
            sa.Column("chat_messages_granted", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("chat_messages_used", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("image_requests_granted", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("image_requests_used", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("moments_granted", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("moments_used", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint("user_id", "period_start", name="uq_sub_allowance_user_period"),
            sa.CheckConstraint("chat_messages_used >= 0", name="ck_sub_allow_chat_nonneg"),
            sa.CheckConstraint("image_requests_used >= 0", name="ck_sub_allow_img_nonneg"),
            sa.CheckConstraint("moments_used >= 0", name="ck_sub_allow_moments_nonneg"),
        )
        op.create_index("ix_subscription_period_allowances_user_id", "subscription_period_allowances", ["user_id"])

    if "payment_provider_configs" not in existing_tables:
        op.create_table(
            "payment_provider_configs",
            sa.Column("provider", sa.String(24), primary_key=True),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("mode", sa.String(12), nullable=False, server_default="test"),
            sa.Column("merchant_or_client_id", sa.String(180), nullable=False, server_default=""),
            sa.Column("encrypted_secret", sa.Text(), nullable=True),
            sa.Column("encrypted_webhook_secret", sa.Text(), nullable=True),
            sa.Column("supported_currencies", postgresql.JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
            sa.Column("settings_json", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
            sa.Column("last_validated_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("last_validation_status", sa.String(24), nullable=True),
            sa.Column("last_validation_message", sa.String(300), nullable=True),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_by_admin_id", sa.Uuid(), sa.ForeignKey("admin_users.id", ondelete="SET NULL"), nullable=True),
            sa.CheckConstraint("provider IN ('razorpay','paypal','cashfree')", name="ck_payment_provider_name"),
            sa.CheckConstraint("mode IN ('test','live')", name="ck_payment_provider_mode"),
        )

    if "payment_orders" not in existing_tables:
        op.create_table(
            "payment_orders",
            sa.Column("id", sa.Uuid(), primary_key=True),
            sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("provider", sa.String(24), nullable=False),
            sa.Column("order_kind", sa.String(24), nullable=False),
            sa.Column("target_id", sa.String(120), nullable=False),
            sa.Column("amount_minor", sa.Integer(), nullable=False),
            sa.Column("currency", sa.String(8), nullable=False, server_default="INR"),
            sa.Column("status", sa.String(24), nullable=False, server_default="pending"),
            sa.Column("provider_order_id", sa.String(160), nullable=True),
            sa.Column("provider_payment_id", sa.String(160), nullable=True),
            sa.Column("provider_fee_minor", sa.Integer(), nullable=True),
            sa.Column("checkout_url", sa.String(512), nullable=True),
            sa.Column("metadata_json", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
            sa.Column("idempotency_key", sa.String(140), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint("idempotency_key", name="uq_payment_order_idempotency"),
            sa.CheckConstraint("provider IN ('razorpay','paypal','cashfree')", name="ck_payment_order_provider"),
            sa.CheckConstraint("order_kind IN ('credit_pack','subscription')", name="ck_payment_order_kind"),
            sa.CheckConstraint(
                "status IN ('pending','completed','failed','cancelled','refunded','disputed','flagged_review')",
                name="ck_payment_order_status",
            ),
        )
        op.create_index("ix_payment_orders_user_created", "payment_orders", ["user_id", "created_at"])
        op.create_index("ix_payment_orders_provider_order", "payment_orders", ["provider", "provider_order_id"])

    if "payment_provider_events" not in existing_tables:
        op.create_table(
            "payment_provider_events",
            sa.Column("id", sa.Uuid(), primary_key=True),
            sa.Column("provider", sa.String(24), nullable=False),
            sa.Column("provider_event_id", sa.String(180), nullable=False),
            sa.Column("order_id", sa.Uuid(), sa.ForeignKey("payment_orders.id", ondelete="SET NULL"), nullable=True),
            sa.Column("event_type", sa.String(80), nullable=False),
            sa.Column("status", sa.String(24), nullable=False, server_default="processed"),
            sa.Column("payload_summary", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint("provider", "provider_event_id", name="uq_payment_provider_event"),
        )


def downgrade():
    for tbl in (
        "payment_provider_events",
        "payment_orders",
        "payment_provider_configs",
        "subscription_period_allowances",
        "subscription_plans",
        "content_pack_unlocks",
        "content_pack_items",
        "content_packs",
        "credit_packs",
        "credit_ledger",
        "credit_wallets",
    ):
        op.drop_table(tbl)
