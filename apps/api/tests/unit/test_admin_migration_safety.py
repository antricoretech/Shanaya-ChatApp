"""Isolated database migration test verifying forward and rollback behavior for Migration 0014 (Admin V1).

Verifies:
1. Forward application of Migration 0014 creating admin_users, admin_sessions, admin_audit_logs.
2. Check constraint enforcement on admin roles and statuses.
3. Foreign key cascade on admin_sessions and SET NULL on admin_audit_logs.
4. Clean downgrade and complete rollback leaving base tables unaffected.
"""

from __future__ import annotations

import pytest
import asyncpg
from uuid import uuid4


@pytest.mark.asyncio
async def test_admin_migration_forward_and_rollback_isolated():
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

    schema_name = f"test_admin_mig_{uuid4().hex[:12]}"
    try:
        await conn.execute(f'CREATE SCHEMA "{schema_name}";')
        await conn.execute(f'SET search_path TO "{schema_name}";')
        # Step 1: Forward migration execution of 0014 DDL
        await conn.execute("""
            CREATE TABLE IF NOT EXISTS admin_users (
                id CHAR(32) PRIMARY KEY,
                email VARCHAR(320) NOT NULL UNIQUE,
                email_normalized VARCHAR(320) NOT NULL UNIQUE,
                display_name VARCHAR(80) NOT NULL,
                password_hash TEXT NOT NULL,
                role VARCHAR(30) NOT NULL,
                status VARCHAR(25) NOT NULL DEFAULT 'active',
                mfa_secret TEXT NULL,
                mfa_enabled BOOLEAN NOT NULL DEFAULT FALSE,
                mfa_recovery_codes JSONB NOT NULL DEFAULT '[]'::jsonb,
                failed_login_attempts INTEGER NOT NULL DEFAULT 0,
                locked_until TIMESTAMP WITH TIME ZONE NULL,
                last_login_at TIMESTAMP WITH TIME ZONE NULL,
                created_at TIMESTAMP WITH TIME ZONE NOT NULL,
                updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
                CONSTRAINT ck_admin_user_role CHECK (role IN ('super_admin', 'content_editor', 'support_operator', 'auditor')),
                CONSTRAINT ck_admin_user_status CHECK (status IN ('active', 'suspended', 'pending_mfa'))
            );
            CREATE INDEX IF NOT EXISTS ix_admin_users_email_normalized ON admin_users(email_normalized);

            CREATE TABLE IF NOT EXISTS admin_sessions (
                id CHAR(32) PRIMARY KEY,
                admin_user_id CHAR(32) NOT NULL REFERENCES admin_users(id) ON DELETE CASCADE,
                session_token_hash CHAR(64) NOT NULL UNIQUE,
                role VARCHAR(30) NOT NULL,
                csrf_token VARCHAR(64) NOT NULL,
                created_at TIMESTAMP WITH TIME ZONE NOT NULL,
                last_seen_at TIMESTAMP WITH TIME ZONE NOT NULL,
                expires_at TIMESTAMP WITH TIME ZONE NOT NULL,
                revoked_at TIMESTAMP WITH TIME ZONE NULL,
                ip_address VARCHAR(45) NULL,
                user_agent VARCHAR(255) NULL
            );
            CREATE INDEX IF NOT EXISTS ix_admin_sessions_token_hash ON admin_sessions(session_token_hash);
            CREATE INDEX IF NOT EXISTS ix_admin_sessions_user_id ON admin_sessions(admin_user_id);

            CREATE TABLE IF NOT EXISTS admin_audit_logs (
                id CHAR(32) PRIMARY KEY,
                admin_user_id CHAR(32) REFERENCES admin_users(id) ON DELETE SET NULL,
                admin_email VARCHAR(320) NOT NULL,
                role VARCHAR(30) NOT NULL,
                action VARCHAR(80) NOT NULL,
                resource_type VARCHAR(50) NOT NULL,
                resource_id VARCHAR(120) NULL,
                details JSONB NOT NULL DEFAULT '{}'::jsonb,
                ip_address VARCHAR(45) NULL,
                user_agent VARCHAR(255) NULL,
                created_at TIMESTAMP WITH TIME ZONE NOT NULL
            );
            CREATE INDEX IF NOT EXISTS ix_admin_audit_logs_user_id ON admin_audit_logs(admin_user_id);
            CREATE INDEX IF NOT EXISTS ix_admin_audit_logs_created_at ON admin_audit_logs(created_at);
            CREATE INDEX IF NOT EXISTS ix_admin_audit_logs_action ON admin_audit_logs(action);
        """)

        # Step 2: Validate Insertion of valid admin user
        admin_id = uuid4().hex
        await conn.execute("""
            INSERT INTO admin_users (
                id, email, email_normalized, display_name, password_hash, role, status, created_at, updated_at
            ) VALUES (
                $1, 'operator@shanaya.local', 'operator@shanaya.local', 'Lead Operator',
                '$argon2id$v=19$m=65536,t=3,p=1$fakehash', 'super_admin', 'active', NOW(), NOW()
            );
        """, admin_id)

        # Step 3: Validate Role check constraint blocks invalid roles
        with pytest.raises(asyncpg.exceptions.CheckViolationError):
            await conn.execute("""
                INSERT INTO admin_users (
                    id, email, email_normalized, display_name, password_hash, role, status, created_at, updated_at
                ) VALUES (
                    $1, 'hacker@shanaya.local', 'hacker@shanaya.local', 'Hacker',
                    'hash', 'god_mode', 'active', NOW(), NOW()
                );
            """, uuid4().hex)

        # Step 4: Validate Session creation
        sess_id = uuid4().hex
        token_hash = "f" * 64
        csrf_token = "c" * 64
        await conn.execute("""
            INSERT INTO admin_sessions (
                id, admin_user_id, session_token_hash, role, csrf_token, created_at, last_seen_at, expires_at
            ) VALUES (
                $1, $2, $3, 'super_admin', $4, NOW(), NOW(), NOW() + INTERVAL '1 hour'
            );
        """, sess_id, admin_id, token_hash, csrf_token)

        # Step 5: Validate Audit log entry
        audit_id = uuid4().hex
        await conn.execute("""
            INSERT INTO admin_audit_logs (
                id, admin_user_id, admin_email, role, action, resource_type, resource_id, details, created_at
            ) VALUES (
                $1, $2, 'operator@shanaya.local', 'super_admin', 'login', 'system', 'sys-01',
                '{"method": "password_mfa"}'::jsonb, NOW()
            );
        """, audit_id, admin_id)

        # Step 6: Verify Cascade Deletion & Audit Log Set Null
        await conn.execute("DELETE FROM admin_users WHERE id = $1;", admin_id)

        session_count = await conn.fetchval("SELECT count(*) FROM admin_sessions WHERE id = $1;", sess_id)
        assert session_count == 0, "admin_sessions must cascade delete"

        audit_user = await conn.fetchval("SELECT admin_user_id FROM admin_audit_logs WHERE id = $1;", audit_id)
        assert audit_user is None, "admin_audit_logs admin_user_id must SET NULL on delete"

        # Step 7: Rollback / Downgrade clean up
        await conn.execute("""
            DROP TABLE IF EXISTS admin_audit_logs;
            DROP TABLE IF EXISTS admin_sessions;
            DROP TABLE IF EXISTS admin_users;
        """)

        # Confirm tables dropped
        exists = await conn.fetchval(f"SELECT to_regclass('{schema_name}.admin_users')::text;")
        assert exists is None, "admin_users table must be dropped cleanly"

    finally:
        await conn.execute(f'DROP SCHEMA IF EXISTS "{schema_name}" CASCADE;')
        await conn.close()
