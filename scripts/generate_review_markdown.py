import json
from pathlib import Path

json_path = Path("/Users/antricore/.gemini/antigravity/brain/7557f000-d4de-4d20-a057-4865d6667265/knowledge-human-review-package.json")
md_path = Path("/Users/antricore/.gemini/antigravity/brain/7557f000-d4de-4d20-a057-4865d6667265/knowledge-human-review-package.md")

with open(json_path) as f:
    docs = json.load(f)

lines = []
lines.append("# Shanaya App — Curated Knowledge Human Review Package & Governance Dossier\n")
lines.append("> [!IMPORTANT]")
lines.append("> **Governance Action:** All 37 documents listed below have been withdrawn (`status = \"depublished\"`) in the local product database (`shanaya_local_product`).")
lines.append("> Although authored by the internal editorial team, prior automated scripts incorrectly stamped approval signatures without human verification.")
lines.append("> In accordance with Priority 1 governance policies, these documents will remain excluded from user-facing retrieval until the human owner completes review and approves publication.\n")

lines.append("## Executive Summary\n")
lines.append(f"- **Total Documents:** {len(docs)}")
lines.append("- **Underlying Data Integrity:** 100% preserved (37 documents, 37 revisions, 37 chunks, 37 1024d embeddings)")
lines.append("- **Current Database Retrieval View:** `knowledge_published_chunks` = 0 rows (Safe)")
lines.append("- **Local Product Configuration:** `SHANAYA_KNOWLEDGE_RAG_ENABLED=false`")
lines.append("- **Activation Tool:** `scripts/owner_activate_knowledge.py --confirm-owner-signoff`\n")

lines.append("## Complete Document Inventory\n")
lines.append("| # | External Key | Title | Category | Lang | Words | SHA-256 (first 10) | Status |")
lines.append("|---|---|---|---|---|---|---|---|")

for idx, d in enumerate(docs, 1):
    safe_title = d["title"].replace("|", "/")
    lines.append(f"| {idx} | `{d['external_key']}` | {safe_title} | `{d['category']}` | `{d['language']}` | {d['word_count']} | `{d['content_sha256'][:10]}...` | {d['current_status']} |")

lines.append("\n---\n")
lines.append("## Detailed Review Dossier by Category\n")

categories = {}
for d in docs:
    cat = d["category"]
    categories.setdefault(cat, []).append(d)

for cat, cat_docs in categories.items():
    lines.append(f"### Category: `{cat}` ({len(cat_docs)} Documents)\n")
    for d in cat_docs:
        lines.append(f"#### `{d['external_key']}`: {d['title']}\n")
        lines.append(f"- **Document ID:** `{d['document_id']}`")
        lines.append(f"- **Language:** `{d['language']}` | **Content Type:** `{d['content_type']}`")
        lines.append(f"- **Source:** {d['source_title']} ({d['source_license']})")
        lines.append(f"- **Word Count:** {d['word_count']} words ({d['char_length']} characters)")
        lines.append(f"- **SHA-256 Checksum:** `{d['content_sha256']}`")
        lines.append(f"- **Chunk ID:** `{d['chunk_id']}` (1024d embedding indexed: {d['has_1024d_embedding']})")
        lines.append("\n**Full Curated Text:**\n")
        lines.append("```text")
        lines.append(d["full_content"])
        lines.append("```\n")

lines.append("\n---\n")
lines.append("## Owner Sign-off & Safe Activation Protocol\n")
lines.append("To inspect and activate these documents for user-facing retrieval, the owner can execute:\n")
lines.append("```bash")
lines.append("# 1. Preview current database records (dry run)")
lines.append("python scripts/owner_activate_knowledge.py --dry-run\n")
lines.append("# 2. Execute formal human owner sign-off and publication")
lines.append('python scripts/owner_activate_knowledge.py --confirm-owner-signoff --reviewer-name "Niraj Solanki (Owner)"')
lines.append("```\n")

with open(md_path, "w") as f:
    f.write("\n".join(lines))

print(f"Wrote {len(docs)} documents to {md_path}")
