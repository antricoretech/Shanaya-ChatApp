"""Owner Knowledge Activation Tool.

Allows the human repository owner to inspect and formally sign off on the
37 in-house knowledge documents, transitioning them from 'depublished' back
to 'published' in the local product database with human audit accountability.

Usage:
    python scripts/owner_activate_knowledge.py --dry-run
    python scripts/owner_activate_knowledge.py --confirm-owner-signoff --reviewer-name "Niraj Solanki (Owner)"
"""

from __future__ import annotations

import argparse
import asyncio
import json
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import asyncpg

STATE_DIR = Path.home() / "Library" / "Application Support" / "Shanaya" / "local-product"
ENV_FILE = STATE_DIR / ".env"

env_values = dict(
    line.strip().split("=", 1)
    for line in ENV_FILE.read_text().splitlines()
    if "=" in line and not line.startswith("#")
)

POSTGRES_USER = env_values.get("SHANAYA_POSTGRES_USER", "postgres")
POSTGRES_PASS = env_values.get("SHANAYA_POSTGRES_PASSWORD")
DB_HOST = env_values.get("SHANAYA_DB_HOST", "127.0.0.1")
DB_PORT = int(env_values.get("SHANAYA_DB_PORT", "55450"))
DB_NAME = "shanaya_local_product"


async def activate_knowledge(dry_run: bool, reviewer_name: str) -> None:
    print(f"Connecting to {DB_NAME} as {POSTGRES_USER}...")
    conn = await asyncpg.connect(
        user=POSTGRES_USER,
        password=POSTGRES_PASS,
        host=DB_HOST,
        port=DB_PORT,
        database=DB_NAME,
    )

    try:
        # Check current document statuses
        rows = await conn.fetch("""
            SELECT id, external_key, title, language, category, status 
            FROM knowledge_documents 
            ORDER BY external_key ASC;
        """)
        print(f"\nFound {len(rows)} documents in {DB_NAME}:")
        depublished_count = sum(1 for r in rows if r["status"] == "depublished")
        published_count = sum(1 for r in rows if r["status"] == "published")
        print(f"  Published: {published_count}")
        print(f"  Depublished (withdrawn): {depublished_count}")

        if dry_run:
            print("\n[DRY RUN] No changes made. To publish, rerun with --confirm-owner-signoff")
            return

        print(f"\nApplying human owner sign-off by: '{reviewer_name}'...")
        async with conn.transaction():
            now = datetime.now(timezone.utc)
            # Update status to published
            await conn.execute("""
                UPDATE knowledge_documents
                SET status = 'published', updated_at = $1
                WHERE status = 'depublished';
            """, now)

            # Record formal audit event for owner sign-off
            for r in rows:
                if r["status"] == "depublished":
                    await conn.execute("""
                        INSERT INTO knowledge_review_events (
                            id, document_id, event_type, reviewer_key, note_code, created_at
                        ) VALUES ($1, $2, 'published', $3, $4, $5);
                    """, uuid4(), r["id"], reviewer_name, "owner_approved_v1", now)

        # Verify active published count
        active_chunks = await conn.fetchval("SELECT count(*) FROM knowledge_published_chunks;")
        print(f"\n✓ Successfully published all documents!")
        print(f"  Active retrieval view (knowledge_published_chunks): {active_chunks} rows")

        # Enable RAG in local-product .env
        env_text = ENV_FILE.read_text()
        if "SHANAYA_KNOWLEDGE_RAG_ENABLED=false" in env_text:
            new_text = env_text.replace("SHANAYA_KNOWLEDGE_RAG_ENABLED=false", "SHANAYA_KNOWLEDGE_RAG_ENABLED=true")
            ENV_FILE.write_text(new_text)
            print("✓ Updated local-product/.env: SHANAYA_KNOWLEDGE_RAG_ENABLED=true")
        else:
            print("Note: SHANAYA_KNOWLEDGE_RAG_ENABLED is already true or not set to false.")

        print("\nNext step: Restart the backend service to activate live RAG.")
    finally:
        await conn.close()


def main():
    parser = argparse.ArgumentParser(description="Owner Knowledge Activation Tool")
    parser.add_argument("--dry-run", action="store_true", help="Preview changes without modifying DB")
    parser.add_argument("--confirm-owner-signoff", action="store_true", help="Explicit human owner authorization")
    parser.add_argument("--reviewer-name", type=str, default="Human Owner", help="Owner identity or sign-off signature")
    args = parser.parse_args()

    if not args.dry_run and not args.confirm_owner_signoff:
        print("ERROR: Explicit confirmation required. Run with --dry-run or provide --confirm-owner-signoff")
        return

    asyncio.run(activate_knowledge(args.dry_run, args.reviewer_name))


if __name__ == "__main__":
    main()
