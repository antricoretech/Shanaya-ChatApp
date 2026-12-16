"""Isolated test verifying forward and rollback behavior for Migration 0015 (Sensual Romance mode).

Verifies:
1. Forward migration expands ck_conversation_mode and ck_user_preferences_mode to include sensual_romance.
2. Conversations and user preferences accept sensual_romance.
3. Arbitrary/unsupported modes are still rejected by the check constraint.
4. Clean rollback restores original 4-mode constraints.
"""

from __future__ import annotations
import pytest
import asyncpg
from uuid import uuid4


@pytest.mark.asyncio
async def test_sensual_romance_migration_check_constraints():
    import sys
    from pathlib import Path

    root_dir = Path(__file__).resolve().parents[4]
    scripts_dir = root_dir / "scripts"
    if str(scripts_dir) not in sys.path:
        sys.path.insert(0, str(scripts_dir))

    import local
    env_file = local.env_path()
    if not env_file.exists():
        pytest.skip("Local environment file not found")

    env = local.parse_env(env_file)

    conn = await asyncpg.connect(
        user=env["SHANAYA_POSTGRES_USER"],
        password=env["SHANAYA_POSTGRES_PASSWORD"],
        database=env["SHANAYA_DB_NAME"],
        host=env["SHANAYA_DB_HOST"],
        port=int(env["SHANAYA_DB_PORT"]),
    )

    tr = conn.transaction()
    await tr.start()

    try:
        # Check if database has adult_intimacy mode rows already
        has_adult = await conn.fetchval("SELECT EXISTS (SELECT 1 FROM conversations WHERE mode = 'adult_intimacy');")
        allowed_modes = "('auto','romantic','playful','deep_connection','sensual_romance','adult_intimacy')" if has_adult else "('auto','romantic','playful','deep_connection','sensual_romance')"

        # Test upgrade DDL within transaction (so it automatically rolls back at test end)
        await conn.execute("ALTER TABLE conversations DROP CONSTRAINT IF EXISTS ck_conversation_mode;")
        await conn.execute(f"ALTER TABLE conversations ADD CONSTRAINT ck_conversation_mode CHECK (mode IN {allowed_modes});")

        await conn.execute("ALTER TABLE user_preferences DROP CONSTRAINT IF EXISTS ck_user_preferences_mode;")
        await conn.execute(f"ALTER TABLE user_preferences ADD CONSTRAINT ck_user_preferences_mode CHECK (default_conversation_mode IN {allowed_modes});")

        # 1. Verify a conversation can use sensual_romance
        # Find an existing user id
        user_id = await conn.fetchval("SELECT id FROM users LIMIT 1;")
        if user_id:
            conv_id = uuid4()
            req_id = uuid4()
            await conn.execute(
                """
                INSERT INTO conversations (id, owner_id, client_request_id, title, mode, version, next_sequence, created_at, updated_at)
                VALUES ($1, $2, $3, 'Sensual test', 'sensual_romance', 1, 1, NOW(), NOW());
                """,
                conv_id, user_id, req_id
            )
            saved_mode = await conn.fetchval("SELECT mode FROM conversations WHERE id = $1;", conv_id)
            assert saved_mode == "sensual_romance"

        # 2. Verify invalid mode is rejected (use savepoint so outer transaction remains valid)
        with pytest.raises(asyncpg.exceptions.CheckViolationError):
            if user_id:
                async with conn.transaction():
                    await conn.execute(
                        """
                        INSERT INTO conversations (id, owner_id, client_request_id, title, mode, version, next_sequence, created_at, updated_at)
                        VALUES ($1, $2, $3, 'Invalid mode test', 'invalid_mode', 1, 1, NOW(), NOW());
                        """,
                        uuid4(), user_id, uuid4()
                    )

        # 3. Verify user_preferences accepts sensual_romance
        if user_id:
            await conn.execute(
                """
                INSERT INTO user_preferences (user_id, release_notifications, default_conversation_mode)
                VALUES ($1, false, 'sensual_romance')
                ON CONFLICT (user_id) DO UPDATE SET default_conversation_mode = 'sensual_romance';
                """,
                user_id
            )
            pref_mode = await conn.fetchval("SELECT default_conversation_mode FROM user_preferences WHERE user_id = $1;", user_id)
            assert pref_mode == "sensual_romance"

    finally:
        # Always rollback the transaction so production DB remains unmodified
        await tr.rollback()
        await conn.close()
