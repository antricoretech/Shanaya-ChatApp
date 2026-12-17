"""Add nullable appearance_theme to user_preferences.

Revision ID: 0026_user_appearance_theme
Revises: 0025_credits_and_payments
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0026_user_appearance_theme"
down_revision = "0025_credits_and_payments"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("user_preferences", sa.Column("appearance_theme", sa.String(length=24), nullable=True))
    op.create_check_constraint(
        "ck_user_preferences_appearance_theme",
        "user_preferences",
        "appearance_theme IS NULL OR appearance_theme IN ('atelier','rose-midnight')",
    )


def downgrade():
    op.drop_constraint("ck_user_preferences_appearance_theme", "user_preferences", type_="check")
    op.drop_column("user_preferences", "appearance_theme")
