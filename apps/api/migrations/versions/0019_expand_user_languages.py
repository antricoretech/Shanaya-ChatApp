"""Expand supported user language preferences for Indian and global languages.

Revision ID: 0019_expand_user_languages
Revises: 0018_automatic_private_memory
"""

from alembic import op
import sqlalchemy as sa

revision = "0019_expand_user_languages"
down_revision = "0018_automatic_private_memory"
branch_labels = None
depends_on = None

_OLD_LANGS = "('auto','english','hindi','hinglish','gujarati')"
_NEW_LANGS = (
    "('auto','english','hindi','hinglish','gujarati',"
    "'marathi','punjabi','bengali','tamil','telugu','urdu',"
    "'spanish','french','german','portuguese','arabic')"
)


def upgrade():
    op.alter_column(
        "user_preferences",
        "language_preference",
        existing_type=sa.String(length=12),
        type_=sa.String(length=24),
        existing_nullable=False,
        existing_server_default="auto",
    )
    op.drop_constraint("ck_user_preferences_language", "user_preferences", type_="check")
    op.create_check_constraint(
        "ck_user_preferences_language",
        "user_preferences",
        f"language_preference IN {_NEW_LANGS}",
    )


def downgrade():
    op.execute(
        "UPDATE user_preferences SET language_preference = 'auto' "
        f"WHERE language_preference NOT IN {_OLD_LANGS}"
    )
    op.drop_constraint("ck_user_preferences_language", "user_preferences", type_="check")
    op.create_check_constraint(
        "ck_user_preferences_language",
        "user_preferences",
        f"language_preference IN {_OLD_LANGS}",
    )
    op.alter_column(
        "user_preferences",
        "language_preference",
        existing_type=sa.String(length=24),
        type_=sa.String(length=12),
        existing_nullable=False,
        existing_server_default="auto",
    )
