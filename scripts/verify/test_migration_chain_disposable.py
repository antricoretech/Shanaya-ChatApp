import asyncio
import os
import subprocess
import uuid
from pathlib import Path
import asyncpg

ROOT = Path(__file__).resolve().parent.parent
STATE_DIR = Path.home() / "Library" / "Application Support" / "Shanaya" / "local-product"
ENV_FILE = STATE_DIR / ".env"

env_values = dict(
    line.strip().split("=", 1)
    for line in ENV_FILE.read_text().splitlines()
    if "=" in line and not line.startswith("#")
)

DB_USER = env_values["SHANAYA_DB_USER"]
DB_PASS = env_values["SHANAYA_DB_PASSWORD"]
POSTGRES_USER = env_values.get("SHANAYA_POSTGRES_USER", "postgres")
POSTGRES_PASS = env_values.get("SHANAYA_POSTGRES_PASSWORD", DB_PASS)
DB_HOST = env_values.get("SHANAYA_DB_HOST", "127.0.0.1")
DB_PORT = int(env_values.get("SHANAYA_DB_PORT", 55450))

async def main():
    test_db_name = f"shanaya_disposable_m16_{uuid.uuid4().hex[:12]}"
    print(f"Provisioning disposable database: {test_db_name}...")

    # Connect to postgres maintenance DB
    admin_conn = await asyncpg.connect(
        user=POSTGRES_USER,
        password=POSTGRES_PASS,
        host=DB_HOST,
        port=DB_PORT,
        database="postgres",
    )
    await admin_conn.execute(f'CREATE DATABASE "{test_db_name}" OWNER "{DB_USER}"')
    await admin_conn.close()

    try:
        # Create a temp env file pointing to the disposable DB
        temp_env_path = ROOT / f".env.test_{test_db_name}"
        temp_env_content = ENV_FILE.read_text().replace(
            f"SHANAYA_DB_NAME={env_values['SHANAYA_DB_NAME']}",
            f"SHANAYA_DB_NAME={test_db_name}",
        )
        temp_env_path.write_text(temp_env_content)

        print("Running Alembic upgrade head on disposable DB...")
        alembic_res = subprocess.run(
            ["uv", "run", "alembic", "-c", "apps/api/alembic.ini", "upgrade", "head"],
            cwd=ROOT,
            env={**os.environ, "SHANAYA_ENV_FILE": str(temp_env_path)},
            capture_output=True,
            text=True,
        )
        print("Alembic stdout:\n", alembic_res.stdout)
        if alembic_res.returncode != 0:
            print("Alembic stderr:\n", alembic_res.stderr)
            raise RuntimeError(f"Alembic upgrade failed with code {alembic_res.returncode}")

        # Connect to disposable DB
        conn = await asyncpg.connect(
            user=DB_USER,
            password=DB_PASS,
            host=DB_HOST,
            port=DB_PORT,
            database=test_db_name,
        )

        rev = await conn.fetchval("SELECT version_num FROM alembic_version")
        print("Disposable DB upgraded to revision:", rev)
        assert rev == "0018_automatic_private_memory"

        # Create a test user
        user_id = uuid.uuid4()
        dummy_hash = "$argon2id$v=19$m=65536,t=3,p=1$CMe1n6B/t1+NDlPrJnc0+g$PVuF6QIP98e6mSb2s41MjDFPTLVdeFpK//GuUHrVDk0"
        await conn.execute(
            """INSERT INTO users (id, email, email_normalized, display_name, password_hash, credential_version, status, email_verified_at, created_at, updated_at)
               VALUES ($1, $2, $2, 'Tester', $3, 1, 'active', NOW(), NOW(), NOW())""",
            user_id,
            f"test-{user_id}@example.com",
            dummy_hash,
        )

        # Test inserting all 6 conversation modes
        all_modes = ["auto", "romantic", "playful", "deep_connection", "sensual_romance", "adult_intimacy"]
        for mode in all_modes:
            conv_id = uuid.uuid4()
            req_id = uuid.uuid4()
            await conn.execute(
                """INSERT INTO conversations (id, owner_id, client_request_id, title, mode, version, next_sequence, created_at, updated_at)
                   VALUES ($1, $2, $3, $4, $5, 1, 1, NOW(), NOW())""",
                conv_id, user_id, req_id, f"Conv {mode}", mode,
            )
            print(f"✓ Successfully inserted conversation with mode: {mode}")

        # Test invalid mode rejection
        try:
            async with conn.transaction():
                await conn.execute(
                    """INSERT INTO conversations (id, owner_id, client_request_id, title, mode, version, next_sequence, created_at, updated_at)
                       VALUES ($1, $2, $3, 'Invalid', 'erotic_unrestricted', 1, 1, NOW(), NOW())""",
                    uuid.uuid4(), user_id, uuid.uuid4(),
                )
            raise AssertionError("Invalid mode was unexpectedly accepted!")
        except asyncpg.exceptions.CheckViolationError:
            print("✓ Invalid conversation mode 'erotic_unrestricted' was correctly rejected by check constraint.")

        # Test UserPreferences constraints
        # 1. Opted in with consent pair: should succeed
        await conn.execute(
            """INSERT INTO user_preferences (user_id, release_notifications, default_conversation_mode, language_preference,
                                            adult_intimacy_opt_in, adult_intimacy_confirmed_at, adult_intimacy_confirmed_version)
               VALUES ($1, false, 'adult_intimacy', 'auto', true, NOW(), 'development-v1')""",
            user_id,
        )
        print("✓ Successfully inserted UserPreferences with adult_intimacy_opt_in=True and default_conversation_mode='adult_intimacy'")

        # Create a second user to test violation: adult_intimacy mode without opt-in
        user_2_id = uuid.uuid4()
        await conn.execute(
            """INSERT INTO users (id, email, email_normalized, display_name, password_hash, credential_version, status, email_verified_at, created_at, updated_at)
               VALUES ($1, $2, $2, 'Tester 2', $3, 1, 'active', NOW(), NOW(), NOW())""",
            user_2_id,
            f"test-{user_2_id}@example.com",
            dummy_hash,
        )
        try:
            async with conn.transaction():
                await conn.execute(
                    """INSERT INTO user_preferences (user_id, release_notifications, default_conversation_mode, language_preference,
                                                    adult_intimacy_opt_in, adult_intimacy_confirmed_at, adult_intimacy_confirmed_version)
                       VALUES ($1, false, 'adult_intimacy', 'auto', false, NULL, NULL)""",
                    user_2_id,
                )
            raise AssertionError("adult_intimacy mode without opt-in was unexpectedly accepted!")
        except asyncpg.exceptions.CheckViolationError:
            print("✓ Guard rejected adult_intimacy mode when adult_intimacy_opt_in=False.")

        # Test downgrade to 0017
        print("Testing downgrade to 0017_reconcile_schema_drift...")
        downgrade_res = subprocess.run(
            ["uv", "run", "alembic", "-c", "apps/api/alembic.ini", "downgrade", "-1"],
            cwd=ROOT,
            env={**os.environ, "SHANAYA_ENV_FILE": str(temp_env_path)},
            capture_output=True,
            text=True,
        )
        if downgrade_res.returncode != 0:
            print("Downgrade stderr:\n", downgrade_res.stderr)
            raise RuntimeError(f"Downgrade failed with code {downgrade_res.returncode}")

        rev_down = await conn.fetchval("SELECT version_num FROM alembic_version")
        print("Successfully downgraded to revision:", rev_down)
        assert rev_down == "0017_reconcile_schema_drift"

        # Test re-upgrade to head
        reup_res = subprocess.run(
            ["uv", "run", "alembic", "-c", "apps/api/alembic.ini", "upgrade", "head"],
            cwd=ROOT,
            env={**os.environ, "SHANAYA_ENV_FILE": str(temp_env_path)},
            capture_output=True,
            text=True,
        )
        assert reup_res.returncode == 0
        rev_reup = await conn.fetchval("SELECT version_num FROM alembic_version")
        print("Successfully re-upgraded to revision:", rev_reup)
        assert rev_reup == "0018_automatic_private_memory"

        await conn.close()
        temp_env_path.unlink(missing_ok=True)
        print("All disposable migration lifecycle tests passed successfully!")

    finally:
        admin_conn = await asyncpg.connect(
            user=POSTGRES_USER,
            password=POSTGRES_PASS,
            host=DB_HOST,
            port=DB_PORT,
            database="postgres",
        )
        # Terminate active connections
        await admin_conn.execute(
            f"""SELECT pg_terminate_backend(pid) FROM pg_stat_activity
               WHERE datname = '{test_db_name}' AND pid <> pg_backend_pid()"""
        )
        await admin_conn.execute(f'DROP DATABASE IF EXISTS "{test_db_name}"')
        await admin_conn.close()
        print(f"Cleanly dropped disposable database {test_db_name}.")

if __name__ == "__main__":
    asyncio.run(main())
