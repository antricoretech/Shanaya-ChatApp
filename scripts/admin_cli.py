"""Local operator CLI tool for Shanaya Admin V1 provisioning and emergency management.

Usage:
    python scripts/admin_cli.py provision --email admin@shanaya.local --role super_admin --name "Lead Operator"
    python scripts/admin_cli.py list
    python scripts/admin_cli.py reset-password --email admin@shanaya.local
    python scripts/admin_cli.py reset-mfa --email admin@shanaya.local
"""

from __future__ import annotations

import argparse
import asyncio
import os
import secrets
import string
import sys
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
API = ROOT / "apps" / "api"
sys.path.insert(0, str(API / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import local
import asyncpg
from shanaya_api.auth.admin_security import (
    compute_totp_code,
    generate_recovery_codes,
    generate_totp_secret,
    hash_recovery_code,
)
from shanaya_api.auth.security import hash_password, normalize_email


def generate_secure_password(length: int = 20) -> str:
    alphabet = string.ascii_letters + string.digits + "!@#$%^&*"
    while True:
        pwd = "".join(secrets.choice(alphabet) for _ in range(length))
        if (any(c.islower() for c in pwd)
                and any(c.isupper() for c in pwd)
                and any(c.isdigit() for c in pwd)
                and any(c in "!@#$%^&*" for c in pwd)):
            return pwd


async def get_db_connection():
    if "SHANAYA_ENV_FILE" in os.environ and Path(os.environ["SHANAYA_ENV_FILE"]).is_file():
        env_file = Path(os.environ["SHANAYA_ENV_FILE"]).resolve()
    elif (ROOT / ".env").is_file():
        env_file = ROOT / ".env"
    else:
        env_file = local.env_path()
    if not env_file.exists():
        raise RuntimeError("Local environment file not found. Run local:init or local:up first, or provide SHANAYA_ENV_FILE.")
    env = local.parse_env(env_file)
    user = env.get("SHANAYA_POSTGRES_USER", env.get("SHANAYA_DB_USER", "postgres"))
    password = env.get("SHANAYA_POSTGRES_PASSWORD", env.get("SHANAYA_DB_PASSWORD", ""))
    return await asyncpg.connect(
        user=user,
        password=password,
        database=env["SHANAYA_DB_NAME"],
        host=env.get("SHANAYA_DB_HOST", "127.0.0.1"),
        port=int(env.get("SHANAYA_DB_PORT", 5432)),
    )


async def provision_admin(email: str, name: str, role: str, password: str | None = None):
    conn = await get_db_connection()
    try:
        try:
            norm_email = normalize_email(email)
        except Exception:
            norm_email = email.strip().lower()
        existing = await conn.fetchval(
            "SELECT id FROM admin_users WHERE email_normalized = $1;", norm_email
        )
        if existing:
            print(f"Error: Administrator with email '{email}' already exists (ID: {existing}).")
            return

        final_pwd = password if password else generate_secure_password(18)
        pwd_hash = await hash_password(final_pwd)
        totp_secret = generate_totp_secret()
        recovery_codes = generate_recovery_codes(5)
        hashed_recovery = [hash_recovery_code(c) for c in recovery_codes]

        admin_id = uuid4()
        import json
        await conn.execute("""
            INSERT INTO admin_users (
                id, email, email_normalized, display_name, password_hash, role, status,
                mfa_secret, mfa_enabled, mfa_recovery_codes, created_at, updated_at
            ) VALUES (
                $1, $2, $3, $4, $5, $6, 'active',
                $7, true, $8::jsonb, NOW(), NOW()
            );
        """, admin_id, email, norm_email, name, pwd_hash, role, totp_secret, json.dumps(hashed_recovery))

        uri = f"otpauth://totp/Shanaya:{email}?secret={totp_secret}&issuer=Shanaya"
        current_code = compute_totp_code(totp_secret)

        print("=" * 70)
        print("  SHANAYA ADMIN V1 — ADMINISTRATOR PROVISIONED SUCCESSFULLY")
        print("=" * 70)
        print(f"Admin ID:         {admin_id}")
        print(f"Email:            {email}")
        print(f"Display Name:     {name}")
        print(f"Role:             {role}")
        print(f"Initial Password: {final_pwd}")
        print("-" * 70)
        print(f"TOTP Secret:      {totp_secret}")
        print(f"Provisioning URI: {uri}")
        print(f"Current Code:     {current_code} (valid for ~30s)")
        print("-" * 70)
        print("One-Time Recovery Codes (store safely):")
        for i, code in enumerate(recovery_codes, 1):
            print(f"  {i}. {code}")
        print("=" * 70)
        print("Note: Log in at http://localhost:3010/admin/login")
    finally:
        await conn.close()


async def list_admins():
    conn = await get_db_connection()
    try:
        rows = await conn.fetch("""
            SELECT id, email, display_name, role, status, mfa_enabled, last_login_at, created_at
            FROM admin_users
            ORDER BY created_at DESC;
        """)
        if not rows:
            print("No administrators provisioned yet.")
            return

        print(f"{'ID':34} | {'Email':28} | {'Role':16} | {'Status':10} | {'MFA':5} | {'Last Login'}")
        print("-" * 110)
        for r in rows:
            last = r["last_login_at"].strftime("%Y-%m-%d %H:%M") if r["last_login_at"] else "Never"
            print(f"{str(r['id']):36} | {r['email']:28} | {r['role']:16} | {r['status']:10} | {str(r['mfa_enabled']):5} | {last}")
    finally:
        await conn.close()


def main():
    parser = argparse.ArgumentParser(description="Shanaya Admin V1 Management CLI")
    subparsers = parser.add_subparsers(dest="command", required=True)

    # provision
    prov_p = subparsers.add_parser("provision", help="Provision a new administrator account")
    prov_p.add_argument("--email", required=True, help="Administrator email address")
    prov_p.add_argument("--name", default="Administrator", help="Display name")
    prov_p.add_argument("--role", default="super_admin", choices=["super_admin", "content_editor", "support_operator", "auditor"])
    prov_p.add_argument("--password", help="Optional initial password (auto-generated if omitted)")

    # list
    subparsers.add_parser("list", help="List all provisioned administrator accounts")

    args = parser.parse_args()

    if args.command == "provision":
        asyncio.run(provision_admin(args.email, args.name, args.role, args.password))
    elif args.command == "list":
        asyncio.run(list_admins())


if __name__ == "__main__":
    main()
