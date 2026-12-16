"""Add sensual_romance to conversation mode check constraints.

Revision ID: 0015_add_sensual_romance_mode
Revises: 0014_admin_auth_and_audit
"""

from alembic import op

revision = "0015_add_sensual_romance_mode"
down_revision = "0014_admin_auth_and_audit"
branch_labels = None
depends_on = None

OLD_CONV_CONSTRAINT = "mode IN ('auto','romantic','playful','deep_connection')"
NEW_CONV_CONSTRAINT = "mode IN ('auto','romantic','playful','deep_connection','sensual_romance')"

OLD_PREF_CONSTRAINT = "default_conversation_mode IN ('auto','romantic','playful','deep_connection')"
NEW_PREF_CONSTRAINT = "default_conversation_mode IN ('auto','romantic','playful','deep_connection','sensual_romance')"


def upgrade():
    op.drop_constraint("ck_conversation_mode", "conversations", type_="check")
    op.create_check_constraint("ck_conversation_mode", "conversations", NEW_CONV_CONSTRAINT)
    op.drop_constraint("ck_user_preferences_mode", "user_preferences", type_="check")
    op.create_check_constraint("ck_user_preferences_mode", "user_preferences", NEW_PREF_CONSTRAINT)


def downgrade():
    op.drop_constraint("ck_conversation_mode", "conversations", type_="check")
    op.create_check_constraint("ck_conversation_mode", "conversations", OLD_CONV_CONSTRAINT)
    op.drop_constraint("ck_user_preferences_mode", "user_preferences", type_="check")
    op.create_check_constraint("ck_user_preferences_mode", "user_preferences", OLD_PREF_CONSTRAINT)
