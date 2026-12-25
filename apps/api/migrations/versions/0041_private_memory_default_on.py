"""Enable private memory by default for existing and future users."""

from alembic import op
import sqlalchemy as sa

revision = "0041_private_memory_default_on"
down_revision = "0040_launch_management"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column("user_preferences", "private_memory_enabled", server_default=sa.text("true"))
    op.alter_column("user_preferences", "private_memory_consent_at", server_default=sa.text("NOW()"))
    op.alter_column("user_preferences", "private_memory_consent_version", server_default="default-on-v1")
    op.execute(
        """
        UPDATE user_preferences
        SET private_memory_enabled = true,
            automatic_memory_enabled = true,
            private_memory_consent_at = COALESCE(private_memory_consent_at, NOW()),
            private_memory_consent_version = COALESCE(private_memory_consent_version, 'default-on-v1')
        WHERE private_memory_enabled = false
           OR private_memory_consent_at IS NULL
           OR private_memory_consent_version IS NULL
        """
    )
    op.execute(
        """
        INSERT INTO user_preferences (
            user_id,
            release_notifications,
            private_memory_enabled,
            private_memory_consent_at,
            private_memory_consent_version,
            automatic_memory_enabled
        )
        SELECT
            u.id,
            false,
            true,
            NOW(),
            'default-on-v1',
            true
        FROM users u
        LEFT JOIN user_preferences p ON p.user_id = u.id
        WHERE p.user_id IS NULL
        """
    )


def downgrade() -> None:
    op.alter_column("user_preferences", "private_memory_consent_version", server_default=None)
    op.alter_column("user_preferences", "private_memory_consent_at", server_default=None)
    op.alter_column("user_preferences", "private_memory_enabled", server_default=sa.text("false"))
