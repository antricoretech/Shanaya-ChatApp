"""Audit all 37 knowledge documents and withdraw from user-facing retrieval.

Per Priority 1: Automated scripts must not impersonate human editorial boards.
Withdraws unapproved documents from active retrieval (setting status to 'depublished')
while preserving all underlying sources, documents, revisions, chunks, and embeddings.
Outputs the complete Human Review Package for owner sign-off.
"""

from __future__ import annotations

import asyncio
import json
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID

import asyncpg

STATE_DIR = Path.home() / "Library" / "Application Support" / "Shanaya" / "local-product"
ENV_FILE = STATE_DIR / ".env"
ARTIFACT_DIR = Path("/Users/antricore/.gemini/antigravity/brain/7557f000-d4de-4d20-a057-4865d6667265")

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


async def main():
    print(f"Connecting to {DB_NAME} as {POSTGRES_USER}...")
    conn = await asyncpg.connect(
        user=POSTGRES_USER,
        password=POSTGRES_PASS,
        host=DB_HOST,
        port=DB_PORT,
        database=DB_NAME,
    )

    try:
        # 1. Fetch complete document metadata
        query = """
            SELECT 
                d.id AS document_id,
                d.external_key,
                d.title,
                d.category,
                d.language,
                d.content_type,
                d.status,
                d.created_at AS doc_created_at,
                d.updated_at AS doc_updated_at,
                r.id AS revision_id,
                r.revision_number,
                r.content_sha256,
                r.body_text,
                c.id AS chunk_id,
                e.chunk_id AS embedding_chunk_id,
                e.embedding_version_id,
                s.title AS source_title,
                s.author_or_publisher AS source_author_or_publisher,
                s.license_identifier AS source_license,
                s.rights_status AS source_rights_status,
                s.provenance_uri AS source_provenance
            FROM knowledge_documents d
            JOIN knowledge_document_revisions r ON d.active_revision_id = r.id
            JOIN knowledge_sources s ON d.source_id = s.id
            LEFT JOIN knowledge_chunks c ON c.revision_id = r.id
            LEFT JOIN knowledge_chunk_embeddings e ON e.chunk_id = c.id
            ORDER BY d.external_key;
        """
        rows = await conn.fetch(query)
        print(f"Found {len(rows)} documents with active revisions.")

        # Fetch review events for each document
        events_query = """
            SELECT document_id, revision_id, event_type, reviewer_key, note_code, created_at
            FROM knowledge_review_events
            ORDER BY created_at;
        """
        all_events = await conn.fetch(events_query)
        events_by_doc = {}
        for ev in all_events:
            doc_id = ev["document_id"]
            if doc_id:
                events_by_doc.setdefault(doc_id, []).append(ev)

        # Check permissions reviews for the source
        source_reviews = await conn.fetch("SELECT * FROM knowledge_source_permission_reviews;")

        # Build comprehensive audit dossier
        audit_records = []
        for r in rows:
            doc_id = r["document_id"]
            doc_events = events_by_doc.get(doc_id, [])
            
            # Find approval and publication events
            approved_ev = next((e for e in doc_events if e["event_type"] == "editorial_approved"), None)
            published_ev = next((e for e in doc_events if e["event_type"] == "published"), None)
            
            # Determine human approval authenticity
            # Automated scripts used "editorial_board_chair" without separate human verification
            is_automated_approval = bool(
                approved_ev and approved_ev["reviewer_key"] == "editorial_board_chair"
                and approved_ev["note_code"] == "stage1_editorial_approval_granted"
            )
            
            audit_records.append({
                "document_id": str(doc_id),
                "external_key": r["external_key"],
                "title": r["title"],
                "category": r["category"],
                "language": r["language"],
                "content_type": r["content_type"],
                "current_status": r["status"],
                "source_title": r["source_title"],
                "source_author_or_publisher": r["source_author_or_publisher"],
                "source_license": r["source_license"],
                "source_rights_status": r["source_rights_status"],
                "source_provenance": r["source_provenance"],
                "content_sha256": r["content_sha256"],
                "char_length": len(r["body_text"]),
                "word_count": len(r["body_text"].split()),
                "content_preview": r["body_text"][:200] + "..." if len(r["body_text"]) > 200 else r["body_text"],
                "full_content": r["body_text"],
                "chunk_id": str(r["chunk_id"]) if r["chunk_id"] else None,
                "embedding_chunk_id": str(r["embedding_chunk_id"]) if r["embedding_chunk_id"] else None,
                "embedding_version_id": str(r["embedding_version_id"]) if r["embedding_version_id"] else None,
                "has_1024d_embedding": r["embedding_chunk_id"] is not None,
                "rights_review_status": "automated_script_assigned" if is_automated_approval else "pending_review",
                "rights_reviewer_identity": approved_ev["reviewer_key"] if approved_ev else "unassigned",
                "editorial_reviewer_identity": approved_ev["reviewer_key"] if approved_ev else "unassigned",
                "approval_timestamp": approved_ev["created_at"].isoformat() if approved_ev else None,
                "publication_timestamp": published_ev["created_at"].isoformat() if published_ev else None,
                "human_approval_demonstrated": False,  # Programmatic automation, not independent human sign-off
                "governance_action": "withdrawn_pending_owner_signoff",
            })

        print("Writing audit dossier artifact...")
        dossier_path = ARTIFACT_DIR / "knowledge-human-review-package.json"
        dossier_path.write_text(json.dumps(audit_records, indent=2))
        print(f"Saved JSON dossier to: {dossier_path}")

        # 2. Perform governance withdrawal (depublish) on all 37 documents
        print("\nWithdrawing all 37 documents from user-facing retrieval...")
        await conn.execute("SET ROLE shanaya_knowledge_owner")
        
        now = datetime.now(timezone.utc)
        withdrawn_count = 0
        for r in rows:
            doc_id = r["document_id"]
            rev_id = r["revision_id"]
            
            # Update status to 'depublished'
            await conn.execute(
                """
                UPDATE knowledge_documents 
                SET status = 'depublished', updated_at = $1 
                WHERE id = $2
                """,
                now, doc_id
            )
            
            # Log formal audit withdrawal event
            await conn.execute(
                """
                INSERT INTO knowledge_review_events (id, document_id, revision_id, event_type, reviewer_key, note_code, created_at)
                VALUES (gen_random_uuid(), $1, $2, 'depublished', 'governance_audit', 'pending_human_editorial_signoff', $3)
                """,
                doc_id, rev_id, now
            )
            withdrawn_count += 1

        await conn.execute("RESET ROLE")
        print(f"✓ Successfully withdrew {withdrawn_count} documents from active retrieval.")

        # 3. Verify withdrawal integrity
        published_chunk_count = await conn.fetchval("SELECT count(*) FROM knowledge_published_chunks")
        total_docs = await conn.fetchval("SELECT count(*) FROM knowledge_documents")
        total_chunks = await conn.fetchval("SELECT count(*) FROM knowledge_chunks")
        total_embeddings = await conn.fetchval("SELECT count(*) FROM knowledge_chunk_embeddings")
        
        print("\nPost-Withdrawal Integrity Verification:")
        print(f"  User-facing published chunks: {published_chunk_count} (Must be 0)")
        print(f"  Underlying preserved documents:  {total_docs}")
        print(f"  Underlying preserved chunks:     {total_chunks}")
        print(f"  Underlying preserved embeddings: {total_embeddings}")

        assert published_chunk_count == 0, "Published chunks view still has active rows!"
        assert total_docs == 37, f"Expected 37 preserved documents, got {total_docs}"
        assert total_embeddings == 37, f"Expected 37 preserved embeddings, got {total_embeddings}"
        print("\n✓ Governance withdrawal verified: Active retrieval returned 0 rows, 100% of underlying knowledge preserved!")

    finally:
        await conn.close()

if __name__ == "__main__":
    asyncio.run(main())
