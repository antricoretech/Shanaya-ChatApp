"""Backfill historical chat-generated images into image_generation_events.

Revision ID: 0035_backfill_image_generation_events
Revises: 0034_image_generation_telemetry
Create Date: 2026-12-24 16:38:00.000000
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "0035_backfill_image_events"
down_revision = "0034_image_generation_telemetry"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        sa.text(
            """
            INSERT INTO image_generation_events (
                id,
                user_id,
                conversation_id,
                source,
                provider,
                model_requested,
                model_used,
                aspect_ratio,
                relax_mode,
                status,
                credits_charged,
                latency_ms,
                queue_wait_ms,
                error_message,
                created_at
            )
            SELECT
                m.id,
                m.owner_id,
                m.conversation_id,
                'chat',
                'pixverse',
                'seedream-4.0',
                'seedream-4.0 (historical)',
                '3:4',
                true,
                'completed',
                COALESCE(
                    (
                        SELECT ABS(cl.amount)
                        FROM credit_ledger cl
                        WHERE cl.user_id = m.owner_id
                          AND cl.action_type = 'image_request'
                          AND cl.amount < 0
                          AND cl.created_at BETWEEN m.created_at - INTERVAL '5 minutes'
                                                AND m.created_at + INTERVAL '5 minutes'
                        ORDER BY cl.created_at DESC
                        LIMIT 1
                    ),
                    0
                ),
                NULL,
                0,
                NULL,
                m.created_at
            FROM messages m
            WHERE m.role = 'assistant'
              AND m.content LIKE '%/generated-images/%'
            ON CONFLICT (id) DO NOTHING
            """
        )
    )


def downgrade() -> None:
    op.execute(
        sa.text(
            "DELETE FROM image_generation_events WHERE model_used = 'seedream-4.0 (historical)'"
        )
    )
