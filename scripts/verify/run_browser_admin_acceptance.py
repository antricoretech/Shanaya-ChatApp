"""Authoritative Browser Acceptance Runner for Shanaya Admin Panel V1.

Provisions a disposable, marked PostgreSQL database, migrates to head (including Migration 0014),
pre-provisions 4 role-based administrator accounts with known TOTP MFA secrets,
seeds synthetic operational data (consumer users, moments media, scheduled releases),
executes Playwright browser test suite with automated screenshots,
and safely drops the disposable database.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import UUID, uuid4

ROOT = Path(__file__).resolve().parents[1]
API = ROOT / "apps" / "api"
sys.path.insert(0, str(API / "src"))
sys.path.insert(0, str(API / "tests"))
sys.path.insert(0, str(ROOT / "scripts"))

from migration_safety import (
    DisposableMigrationDatabase,
    integration_protected_urls,
)
from redis.asyncio import Redis
from shanaya_api.auth.security import hash_password
from shanaya_api.core.settings import Settings
from sqlalchemy import URL, text
from sqlalchemy.ext.asyncio import create_async_engine

TEST_TOTP_SECRET = "JBSWY3DPEHPK3PXP"


async def seed_admin_and_operational_data(engine):
    now = datetime.now(timezone.utc)
    future = now + timedelta(days=7)

    async with engine.begin() as conn:
        # 1. Provision 4 Administrator Accounts
        admin_specs = [
            ("superadmin@shanaya.local", "AdminSecure123!@#", "Super Administrator", "super_admin"),
            ("editor@shanaya.local", "EditorSecure123!@#", "Content Editor", "content_editor"),
            ("support@shanaya.local", "SupportSecure123!@#", "Support Operator", "support_operator"),
            ("auditor@shanaya.local", "AuditorSecure123!@#", "Read-Only Auditor", "auditor"),
        ]

        for email, pwd, name, role in admin_specs:
            admin_id = uuid4()
            pwd_hash = await hash_password(pwd)
            # Recovery code
            rec_code = "TEST-RECO-VERY-CODE"
            rec_hash = hashlib.sha256(rec_code.encode("utf-8")).hexdigest()

            await conn.execute(text("""
                INSERT INTO admin_users (
                    id, email, email_normalized, display_name, password_hash,
                    role, status, mfa_secret, mfa_enabled, mfa_recovery_codes,
                    failed_login_attempts, created_at, updated_at
                ) VALUES (
                    :id, :email, :norm, :name, :hash,
                    :role, 'active', :totp, true, :recs,
                    0, :now, :now
                );
            """), {
                "id": admin_id,
                "email": email,
                "norm": email.lower(),
                "name": name,
                "hash": pwd_hash,
                "role": role,
                "totp": TEST_TOTP_SECRET,
                "recs": json.dumps([rec_hash]),
                "now": now,
            })

        # 2. Seed Consumer Users
        user_specs = [
            ("aarav.sharma@example.com", "Aarav Sharma", "active", "free"),
            ("rohan.mehta@example.com", "Rohan Mehta", "active", "premium"),
            ("priya.patel@example.com", "Priya Patel", "active", "premium_plus"),
            ("vikram.singh@example.com", "Vikram Singh", "pending_verification", "free"),
            ("sneha.deshmukh@example.com", "Sneha Deshmukh", "deactivated", "free"),
        ]

        for email, name, status, plan in user_specs:
            uid = uuid4()
            pwd_hash = await hash_password("ConsumerSecure123!@#")
            await conn.execute(text("""
                INSERT INTO users (
                    id, email, email_normalized, display_name, password_hash,
                    credential_version, status, email_verified_at, created_at, updated_at
                ) VALUES (
                    :id, :email, :norm, :name, :hash,
                    1, :status, :verified, :now, :now
                );
            """), {
                "id": uid,
                "email": email,
                "norm": email.lower(),
                "name": name,
                "hash": pwd_hash,
                "status": status,
                "verified": now if status != "pending_verification" else None,
                "now": now,
            })

            # Membership Subscription
            await conn.execute(text("""
                INSERT INTO membership_subscriptions (
                    user_id, plan_code, status, payment_status,
                    current_period_start, current_period_end, cancel_at_period_end, updated_at
                ) VALUES (
                    :uid, :plan, 'active', 'not_required',
                    :start, :end, false, :now
                );
            """), {
                "uid": uid,
                "plan": plan,
                "start": now,
                "end": future,
                "now": now,
            })

        # 3. Seed Moments Media Items
        media_specs = [
            ("Midnight Reverie", "Noir Collection", "lifestyle", "Free", "published"),
            ("Golden Hour Serenade", "Aesthetic Moments", "creative", "Premium", "published"),
            ("Velvet Dusk Vignette", "Exclusive Noir", "lifestyle", "Premium Plus", "draft"),
        ]
        for title, col, cat, plan, stat in media_specs:
            mid = uuid4()
            key = f"moments/{mid}.svg"
            await conn.execute(text("""
                INSERT INTO catalog_media (
                    id, title, collection, kind, required_plan, category,
                    description, preview_asset_key, full_asset_key, content_type,
                    status, synthetic, created_at, updated_at
                ) VALUES (
                    :id, :title, :col, 'photo', :plan, :cat,
                    :desc, :key, :key, 'image/svg+xml',
                    :status, true, :now, :now
                );
            """), {
                "id": mid,
                "title": title,
                "col": col,
                "cat": cat,
                "plan": plan,
                "desc": f"Synthetic moment {title}",
                "key": key,
                "status": stat,
                "now": now,
            })

        # 4. Seed Discover Releases
        rel_specs = [
            ("Winter Noir Unveiled", "announcement", "Release", "Free", "published"),
            ("Acoustic Candlelight Session", "exclusive_preview", "Music", "Premium", "scheduled"),
        ]
        for title, kind, cat, plan, stat in rel_specs:
            rid = uuid4()
            await conn.execute(text("""
                INSERT INTO releases (
                    id, title, kind, category, release_at, required_plan,
                    description, hero_asset_key, status, synthetic,
                    provenance, created_at, updated_at
                ) VALUES (
                    :id, :title, :kind, :cat, :rel_at, :plan,
                    :desc, 'releases/hero.svg', :status, true,
                    'Synthetic local announcement', :now, :now
                );
            """), {
                "id": rid,
                "title": title,
                "kind": kind,
                "cat": cat,
                "rel_at": future if stat == "scheduled" else now,
                "plan": plan,
                "desc": f"Editorial announcement for {title}",
                "status": stat,
                "now": now,
            })

    print("Pre-provisioned 4 admin accounts, 5 consumer users, 3 media items, and 2 releases.")


async def run():
    print("=" * 80)
    print("AUTHORITATIVE BROWSER ADMIN PANEL V1 ACCEPTANCE TEST")
    print("=" * 80)

    env_path = API / ".env.test"
    values = {}
    for line in env_path.read_text().splitlines():
        if line.strip() and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            values[k.strip()] = v.strip().strip("'\"")

    settings = Settings(_env_file=env_path)
    admin_url = URL.create(
        "postgresql+asyncpg",
        username=values["SHANAYA_POSTGRES_USER"],
        password=values["SHANAYA_POSTGRES_PASSWORD"],
        host=settings.db_host,
        port=settings.db_port,
        database="postgres",
    )
    protected = integration_protected_urls(env_path)

    os.environ["SHANAYA_ENABLE_DISPOSABLE_MIGRATION_TESTS"] = "1"
    os.environ["SHANAYA_MIGRATION_TEST_ADMIN_URL"] = admin_url.render_as_string(hide_password=False)
    os.environ["SHANAYA_TEST_ENV_FILE"] = str(env_path)

    database = DisposableMigrationDatabase.from_environment()
    await database.create(protected)
    print(f"Created marked disposable database: {database.database_name} (OID {database.database_oid})")

    try:
        # Step 1: Migrate to head (includes Migration 0014)
        await database.run("upgrade", "head", protected)
        print("Alembic schema migrated to head (including Migration 0014).")

        # Step 2: Seed admin accounts and operational test data
        db_url = URL.create(
            "postgresql+asyncpg",
            username=values["SHANAYA_POSTGRES_USER"],
            password=values["SHANAYA_POSTGRES_PASSWORD"],
            host=settings.db_host,
            port=settings.db_port,
            database=database.database_name,
        )
        engine = create_async_engine(db_url, echo=False)
        await seed_admin_and_operational_data(engine)
        await engine.dispose()

        # Step 3: Check redis and mailpit
        redis = Redis.from_url(settings.redis_url, socket_connect_timeout=2, socket_timeout=2)
        await redis.ping()
        await redis.aclose()

        mailpit_port = values["SHANAYA_MAILPIT_UI_PORT"]
        mailpit_url = f"http://127.0.0.1:{mailpit_port}"

        # Step 4: Write temporary environment file
        with tempfile.TemporaryDirectory(prefix="shanaya-admin-acceptance-") as temp_dir:
            temp_path = Path(temp_dir)
            temp_path.chmod(0o700)
            env_test_file = temp_path / "browser_admin.env"

            lines = env_path.read_text().splitlines()
            out_lines = []
            for line in lines:
                if line.startswith("SHANAYA_DB_NAME="):
                    out_lines.append(f"SHANAYA_DB_NAME={database.database_name}")
                elif line.startswith("SHANAYA_KNOWLEDGE_RAG_ENABLED="):
                    out_lines.append("SHANAYA_KNOWLEDGE_RAG_ENABLED=false")
                elif line.startswith("SHANAYA_PRIVATE_MEMORY_ENABLED="):
                    out_lines.append("SHANAYA_PRIVATE_MEMORY_ENABLED=false")
                else:
                    out_lines.append(line)

            env_test_file.write_text("\n".join(out_lines) + "\n")
            env_test_file.chmod(0o600)

            child_env = {
                **os.environ,
                "SHANAYA_ENV_FILE": str(env_test_file),
                "SHANAYA_TEST_ENV_FILE": str(env_test_file),
                "SHANAYA_ADMIN_E2E_ENV_FILE": str(env_test_file),
                "SHANAYA_ADMIN_E2E_MAILPIT_URL": mailpit_url,
                "SHANAYA_MAILPIT_URL": mailpit_url,
            }

            command = ["npx", "playwright", "test", "--config", "playwright.admin.config.ts"]
            print("\nLaunching Playwright browser Admin Panel V1 acceptance test...")
            t0 = time.monotonic()
            proc = subprocess.run(command, cwd=ROOT, env=child_env, check=False)
            duration = time.monotonic() - t0
            print(f"\nPlaywright execution completed in {duration:.2f}s with exit code {proc.returncode}")

            if proc.returncode != 0:
                raise RuntimeError(f"Playwright test failed with exit code {proc.returncode}")

    finally:
        if database.created:
            try:
                import asyncpg
                admin_conn = await asyncpg.connect(
                    user=values["SHANAYA_POSTGRES_USER"],
                    password=values["SHANAYA_POSTGRES_PASSWORD"],
                    database="postgres",
                    host=settings.db_host,
                    port=settings.db_port,
                )
                try:
                    await admin_conn.execute(
                        "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = $1 AND pid <> pg_backend_pid();",
                        database.database_name,
                    )
                finally:
                    await admin_conn.close()
            except Exception:
                pass
            await database.drop(protected)
            print(f"Dropped disposable database {database.database_name} safely.")


def main():
    try:
        asyncio.run(run())
        sys.exit(0)
    except Exception as exc:
        print(f"Admin acceptance suite failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
