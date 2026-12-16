"""Add adult_intimacy to conversation mode check constraints and opt-in preferences.

Revision ID: 0016_add_adult_intimacy_mode
Revises: 0015_add_sensual_romance_mode
"""

from alembic import op
import sqlalchemy as sa

revision = "0016_add_adult_intimacy_mode"
down_revision = "0015_add_sensual_romance_mode"
branch_labels = None
depends_on = None

OLD_CONV_CONSTRAINT = "mode IN ('auto','romantic','playful','deep_connection','sensual_romance')"
NEW_CONV_CONSTRAINT = "mode IN ('auto','romantic','playful','deep_connection','sensual_romance','adult_intimacy')"

OLD_PREF_CONSTRAINT = "default_conversation_mode IN ('auto','romantic','playful','deep_connection','sensual_romance')"
NEW_PREF_CONSTRAINT = "default_conversation_mode IN ('auto','romantic','playful','deep_connection','sensual_romance','adult_intimacy')"

CONSENT_PAIR_CONSTRAINT = "(adult_intimacy_opt_in = false AND adult_intimacy_confirmed_at IS NULL AND adult_intimacy_confirmed_version IS NULL) OR (adult_intimacy_opt_in = true AND adult_intimacy_confirmed_at IS NOT NULL AND adult_intimacy_confirmed_version IS NOT NULL)"
ADULT_MODE_GUARD_CONSTRAINT = "(adult_intimacy_opt_in = true) OR (default_conversation_mode != 'adult_intimacy')"


def upgrade():
    # Update conversations check constraint
    op.drop_constraint("ck_conversation_mode", "conversations", type_="check")
    op.create_check_constraint("ck_conversation_mode", "conversations", NEW_CONV_CONSTRAINT)

    # Add adult intimacy columns to user_preferences
    op.add_column("user_preferences", sa.Column("adult_intimacy_opt_in", sa.Boolean(), server_default="false", nullable=False))
    op.add_column("user_preferences", sa.Column("adult_intimacy_confirmed_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("user_preferences", sa.Column("adult_intimacy_confirmed_version", sa.String(length=40), nullable=True))

    # Update preferences check constraints
    op.drop_constraint("ck_user_preferences_mode", "user_preferences", type_="check")
    op.create_check_constraint("ck_user_preferences_mode", "user_preferences", NEW_PREF_CONSTRAINT)
    op.create_check_constraint("ck_adult_intimacy_consent_pair", "user_preferences", CONSENT_PAIR_CONSTRAINT)
    op.create_check_constraint("ck_user_preferences_adult_mode_guard", "user_preferences", ADULT_MODE_GUARD_CONSTRAINT)


def downgrade():
    # Remove preferences check constraints
    op.drop_constraint("ck_user_preferences_adult_mode_guard", "user_preferences", type_="check")
    op.drop_constraint("ck_adult_intimacy_consent_pair", "user_preferences", type_="check")
    op.drop_constraint("ck_user_preferences_mode", "user_preferences", type_="check")
    op.create_check_constraint("ck_user_preferences_mode", "user_preferences", OLD_PREF_CONSTRAINT)

    # Remove columns
    op.drop_column("user_preferences", "adult_intimacy_confirmed_version")
    op.drop_column("user_preferences", "adult_intimacy_confirmed_at")
    op.drop_column("user_preferences", "adult_intimacy_opt_in")

    # Revert conversations check constraint
    op.drop_constraint("ck_conversation_mode", "conversations", type_="check")
    op.create_check_constraint("ck_conversation_mode", "conversations", OLD_CONV_CONSTRAINT)
