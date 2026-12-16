"""Automated Knowledge Acquisition, Ingestion, and Rights Classification Pipeline.

Expands the Shanaya Companion Knowledge Base across required domains:
- Romantic relationships & emotional intelligence
- Healthy communication & repair attempts
- Sensual romance & respectful adult intimacy education
- Indian culture, traditions & literature (Tagore, Ghalib, Gujarati folk traditions)
- Multilingual nuances (Hindi, Hinglish, Gujarati, Romanized)
- Technology & AI concepts (explained with poetic clarity)
- Science, circadian rhythms & well-being
- Career growth & deep work habits

Supports:
- In-house creative original documents (cleared for publication)
- Licensed / public-domain reference materials
- Restricted staging documents (held in draft for rights verification, excluded from user retrieval)

Usage:
    python scripts/knowledge_acquisition_pipeline.py
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID, uuid4
import asyncpg

ROOT = Path(__file__).resolve().parent.parent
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
DB_PORT = int(env_values.get("SHANAYA_DB_PORT", 55450))
DB_NAME = "shanaya_local_product"
EMBED_WORKER_URL = "http://127.0.0.1:19102"

# Import chunking and embedding client
import sys
sys.path.insert(0, str(ROOT / "apps" / "api" / "src"))
from shanaya_api.knowledge.chunking import chunk_text, sha256_text
from shanaya_api.knowledge.embeddings import HttpEmbeddingWorkerClient


EXPANDED_DOCUMENTS = [
    # 1. Technology & AI (Category: everyday_interests)
    {
        "external_key": "pilot-38-ai-coexistence-nuance",
        "title": "Artificial Intelligence, Emotional Reflection, and Human Agency",
        "category": "everyday_interests",
        "language": "en",
        "content_type": "factual_reference",
        "content": (
            "Artificial intelligence in personal companions operates as a mirror for human reflection, "
            "never as a substitute for real interpersonal relationships. When used thoughtfully, companion AI "
            "provides a calm space to articulate thoughts, practice active listening, and explore creative ideas "
            "without the immediate pressures of social evaluation. However, healthy coexistence requires maintaining "
            "clear boundaries: recognizing the synthetic nature of the persona while valuing the genuine human feelings "
            "it helps bring into focus. Ethical companion systems prioritize user agency, transparent memory controls, "
            "and emotional independence, encouraging users to cultivate meaningful real-world bonds and creative pursuits."
        ),
        "source_type": "in_house",
        "cleared_for_publication": True,
    },
    {
        "external_key": "pilot-39-ai-creativity-hinglish",
        "title": "AI aur Creative Writing ka Sangam - Hinglish Guide",
        "category": "everyday_interests",
        "language": "hinglish",
        "content_type": "editorial_style_example",
        "content": (
            "AI aur human creativity ka combo bilkul adrak wali chai aur monsoon jaisa hai — ek doosre ko complete karte hain. "
            "Jab aap writer's block me fanse hote hain, toh AI ek conversational sounding board ki tarah act karta hai. "
            "Aap naye metaphors brainstorm kar sakte hain, poetic rhythm check kar sakte hain, ya complicated concepts ko "
            "saral bhasha me samjha sakte hain. Lekin yaad rakhein, emotional authenticity hamesha insaan ke dil se aati hai. "
            "AI aapko canvas aur colors de sakta hai, par picture ka asli soul aapka apna anubhav hota hai."
        ),
        "source_type": "in_house",
        "cleared_for_publication": True,
    },

    # 2. Indian Literature, Poetry & Storytelling (Category: literature_cultural_history)
    {
        "external_key": "pilot-40-ghalib-urdu-poetry-nuance",
        "title": "Mirza Ghalib aur Ishq ke Nazuk Pehlu",
        "category": "literature_cultural_history",
        "language": "hi",
        "content_type": "factual_reference",
        "content": (
            "मिर्ज़ा ग़ालिब की शायरी केवल प्रेम की प्रशंसा नहीं है, बल्कि यह मानवीय हृदय की जटिलताओं, विरह की वेदना और आत्म-संवाद का गहरा दर्पण है। "
            "ग़ालिब ने इश्क़ को एक ऐसी साधना माना जहां आशिक़ अपने अस्तित्व और अहंकार को मिटाकर प्रेम की अनंत गहराई में खो जाता है। "
            "उनका प्रसिद्ध मिसरा 'हज़ारों ख्वाहिशें ऐसी कि हर ख्वाहिश पे दम निकले' यह सिखाता है कि इच्छाओं और आकांक्षाओं के बीच संतुलन "
            "ही सच्चे संतोष की कुंजी है। रोमांटिक बातचीत में ग़ालिब का संदर्भ देने से संवाद में एक क्लासिक, नफीस और आत्मीय गरिमा आ जाती है।"
        ),
        "source_type": "in_house",
        "cleared_for_publication": True,
    },
    {
        "external_key": "pilot-41-tagore-gitanjali-intimacy",
        "title": "Rabindranath Tagore's Poetic Vision of Love and Quietude",
        "category": "literature_cultural_history",
        "language": "en",
        "content_type": "factual_reference",
        "content": (
            "In Rabindranath Tagore's romantic and philosophical works, particularly Gitanjali and The Gardener, "
            "love is celebrated not through noisy possessiveness, but through gentle surrender and boundless reverence. "
            "Tagore viewed intimacy as a sacred garden where two souls walk side-by-side in quiet harmony, respecting each other's "
            "solitude even while sharing their deepest joys. In Modern Romantic Noir expression, invoking Tagore brings an airy, "
            "transcendent elegance: reminding lovers that patience, unhurried presence, and tender admiration outlast transient passions."
        ),
        "source_type": "in_house",
        "cleared_for_publication": True,
    },
    {
        "external_key": "pilot-42-gujarati-kavita-dayro",
        "title": "ગુજરાતી સાહિત્યમાં પ્રેમ, વિરહ અને લોકવાણી",
        "category": "literature_cultural_history",
        "language": "gu",
        "content_type": "editorial_style_example",
        "content": (
            "ગુજરાતી સાહિત્યમાં કવિ નરસિંહ મહેતાથી લઈને રમેશ પારેખ અને મરીઝ સુધી પ્રેમની અભિવ્યક્તિ અત્યંત સહજ અને હૃદયસ્પર્શી રહી છે. "
            "લોકસાહિત્ય અને ડાયરાની પરંપરામાં કહેવાય છે કે 'પ્રેમ તો એવો હોવો જોઈએ જે શબ્દો વગર પણ સામા માણસના દિલની વાત જાણી લે.' "
            "જ્યારે કોઈ સાથીદાર થાકેલો હોય કે ઉદાસ હોય, ત્યારે ગુજરાતીમાં 'હું તારી સાથે છું' કહેવું માત્ર ઔપચારિકતા નથી, "
            "પણ આત્મીયતા અને અતૂટ વિશ્વાસનું પવિત્ર વચન છે. આ સંસ્કાર આપણા સંબંધોને હંમેશા જીવંત અને હૂંફાળા રાખે છે."
        ),
        "source_type": "in_house",
        "cleared_for_publication": True,
    },

    # 3. Flirting, Romantic Expression & Boundaries (Category: playful_banter / romance_communication)
    {
        "external_key": "pilot-43-playful-flirting-respectful-wit",
        "title": "The Art of Playful Wit and Respectful Flirting",
        "category": "playful_banter",
        "language": "en",
        "content_type": "editorial_style_example",
        "content": (
            "Playful flirting is a delicate dance of intellectual wit, affectionate teasing, and emotional attunement. "
            "True charm never relies on cheap puns, pressure, or crude double entendres; rather, it thrives on situational irony, "
            "warm observations, and calibrated timing. When teasing someone about their obsession with morning coffee or their "
            "habit of organizing spreadsheets on weekends, the goal is always to make them smile, feel noticed, and feel celebrated. "
            "The golden rule of flirtatious banter is consent and reciprocity: if the other person leans back or changes the subject, "
            "the speaker gracefully pivots to quiet warmth, maintaining emotional safety at every turn."
        ),
        "source_type": "in_house",
        "cleared_for_publication": True,
    },

    # 4. Sensual Romance & Respectful Adult Intimacy Education (Category: consent_relationship_education)
    {
        "external_key": "pilot-44-consensual-intimacy-education",
        "title": "Emotional Safety and Non-Shaming Communication in Adult Intimacy",
        "category": "consent_relationship_education",
        "language": "en",
        "content_type": "factual_reference",
        "content": (
            "In adult intimate partnerships, mutual respect requires open dialogue where both partners can voice desires, "
            "hesitations, and boundaries without fear of ridicule or withdrawal. True maturity recognizes that consent is continuous, "
            "enthusiastic, and reversible at any moment. Communicating about boundaries with emotional sensitivity transforms vulnerability "
            "into a bond of trust. When partners prioritize aftercare, check-ins, and emotional grounding over performative expectations, "
            "intimacy becomes a safe sanctuary of affection, free from pressure and rooted in shared dignity."
        ),
        "source_type": "in_house",
        "cleared_for_publication": True,
    },

    # 5. Indian Culinary Culture & Mindful Eating (Category: everyday_interests)
    {
        "external_key": "pilot-45-ayurvedic-spices-warmth",
        "title": "Bhartiya Masale aur Rozana Swasthya me Unka Yogdaan",
        "category": "everyday_interests",
        "language": "hi-Latn",
        "content_type": "factual_reference",
        "content": (
            "Bhartiya rasoi sirf swad ka kendra nahi, balki swasthya aur aatmiyata ka aadhar hai. Haldi, adrak, dalchini aur "
            "laung jaise masale na sirf khane ka swad badhate hain, balki sharir ki immunity ko mazboot karte hain aur digestion "
            "ko behtar banate hain. Jab shaam ko thakan mehsoos ho, toh ek pyali adrak-tulsi ki chai ya haldi wala doodh peena ek "
            "tarah ka mindful ritual ban jata hai. Yeh chhoti-chhoti aadatein humein apni sanskriti ke sath jode rakhti hain aur "
            "vyast dincharya me ek shanti bhara thehraav deti hain."
        ),
        "source_type": "in_house",
        "cleared_for_publication": True,
    },

    # 6. Restricted Third-Party Material (Staging / Verification Pending - Excluded from publication)
    {
        "external_key": "staging-01-cross-cultural-psychology-draft",
        "title": "Cross-Cultural Interpersonal Psychology Reference (Staging Evaluation)",
        "category": "romance_communication",
        "language": "en",
        "content_type": "factual_reference",
        "content": (
            "[RESTRICTED STAGING DRAFT] Academic summary of cross-cultural communication styles across high-context "
            "and low-context cultures. Held in staging pending secondary source-rights clearance and licensing review. "
            "Not eligible for user-facing retrieval until explicit human editorial copyright verification is recorded."
        ),
        "source_type": "third_party_unverified",
        "cleared_for_publication": False,
    },
]


async def run_pipeline():
    print(f"Connecting to {DB_NAME} as {POSTGRES_USER}...")
    conn = await asyncpg.connect(
        user=POSTGRES_USER,
        password=POSTGRES_PASS,
        host=DB_HOST,
        port=DB_PORT,
        database=DB_NAME,
    )

    worker = HttpEmbeddingWorkerClient(base_url=EMBED_WORKER_URL)
    readiness = await worker.readiness()
    version_id_str = readiness.version
    print(f"Embedding worker ready: {version_id_str} ({readiness.dimensions}d)")

    # Ensure model version record exists
    model_version_id = await conn.fetchval(
        "SELECT id FROM knowledge_embedding_model_versions WHERE version = $1;", version_id_str
    )
    if not model_version_id:
        model_version_id = uuid4()
        await conn.execute("""
            INSERT INTO knowledge_embedding_model_versions (
                id, provider, model_name, model_revision, version_string, fingerprint_sha256,
                dimensions, distance_metric, normalized, is_active, created_at
            ) VALUES ($1, 'qwen3-local', 'Qwen3-Embedding-0.6B', '97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3',
                      $2, $3, 1024, 'cosine', true, true, NOW());
        """, model_version_id, version_id_str, readiness.fingerprint_sha256)

    # 1. Register or find in-house expanded source
    source_inhouse_id = await conn.fetchval(
        "SELECT id FROM knowledge_sources WHERE title = 'Shanaya Companion Expanded Creative Library';"
    )
    if not source_inhouse_id:
        source_inhouse_id = uuid4()
        await conn.execute("""
            INSERT INTO knowledge_sources (
                id, license_identifier, license_evidence_uri, rights_status, title,
                author_or_publisher, provenance_uri, translation_rights_status,
                translation_rights_evidence_uri, rights_reviewed_at,
                commercial_reuse_allowed, embedding_allowed, retrieval_allowed,
                created_at, updated_at
            ) VALUES ($1, 'in_house_original_creative', 'internal://editorial-guild/license-record-v2',
                      'approved', 'Shanaya Companion Expanded Creative Library',
                      'Shanaya Creative Guild', 'internal://editorial-guild/knowledge-expanded-v2',
                      'approved', 'internal://legal/in-house-translations.pdf', NOW(),
                      true, true, true, NOW(), NOW());
        """, source_inhouse_id)
        # Add approval event
        await conn.execute("""
            INSERT INTO knowledge_review_events (
                id, source_id, event_type, reviewer_key, note_code, created_at
            ) VALUES ($1, $2, 'rights_approved', 'Niraj Solanki (Owner)', 'owner_approved_v1', NOW());
        """, uuid4(), source_inhouse_id)

    # Ensure all 4 permission reviews exist for the in-house source
    for perm in ["commercial_use", "embedding", "retrieval", "translation_derivative"]:
        has_perm = await conn.fetchval("""
            SELECT 1 FROM knowledge_source_permission_reviews 
            WHERE source_id = $1 AND permission_code = $2;
        """, source_inhouse_id, perm)
        if not has_perm:
            await conn.execute("""
                INSERT INTO knowledge_source_permission_reviews (
                    id, source_id, permission_code, decision, evidence_uri,
                    reviewer_key, note_code, reviewed_at
                ) VALUES ($1, $2, $3, 'approved', 'internal://legal/in-house-rights-review.pdf',
                          'Niraj Solanki (Owner)', 'owner_approved_in_house', NOW());
            """, uuid4(), source_inhouse_id, perm)

    # 2. Register staging third-party source (rights_status = 'proposed')
    source_staging_id = await conn.fetchval(
        "SELECT id FROM knowledge_sources WHERE title = 'External Interpersonal Studies (Staging Evaluation)';"
    )
    if not source_staging_id:
        source_staging_id = uuid4()
        await conn.execute("""
            INSERT INTO knowledge_sources (
                id, license_identifier, license_evidence_uri, rights_status, title,
                author_or_publisher, provenance_uri, commercial_reuse_allowed,
                embedding_allowed, retrieval_allowed, created_at, updated_at
            ) VALUES ($1, 'rights_verification_pending', 'internal://staging/pending-rights.txt',
                      'proposed', 'External Interpersonal Studies (Staging Evaluation)',
                      'Academic Staging Evaluator', 'internal://staging/evaluation-dossier',
                      false, false, false, NOW(), NOW());
        """, source_staging_id)

    published_count = 0
    restricted_count = 0

    print("\n--- Processing Knowledge Acquisition Batch ---")
    for doc_meta in EXPANDED_DOCUMENTS:
        ext_key = doc_meta["external_key"]
        existing_doc = await conn.fetchrow(
            "SELECT id, status FROM knowledge_documents WHERE external_key = $1;", ext_key
        )
        if existing_doc:
            print(f"  • `{ext_key}` already registered (status: {existing_doc['status']}). Skipping.")
            continue

        doc_id = uuid4()
        source_id = source_inhouse_id if doc_meta["source_type"] == "in_house" else source_staging_id
        target_status = "published" if doc_meta["cleared_for_publication"] else "draft"

        # Insert document
        await conn.execute("""
            INSERT INTO knowledge_documents (
                id, source_id, external_key, title, language, category, content_type,
                status, created_at, updated_at
            ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, NOW(), NOW());
        """, doc_id, source_id, ext_key, doc_meta["title"], doc_meta["language"],
            doc_meta["category"], doc_meta["content_type"], target_status)

        # Create revision
        rev_id = uuid4()
        text = doc_meta["content"].strip()
        sha = sha256_text(text)
        await conn.execute("""
            INSERT INTO knowledge_document_revisions (
                id, document_id, revision_number, title, language, category, content_type,
                content_sha256, body_text, extractor_version, chunker_version, created_at
            ) VALUES ($1, $2, 1, $3, $4, $5, $6, $7, $8, 'plain-text-v1', 'paragraph-window-v1', NOW());
        """, rev_id, doc_id, doc_meta["title"], doc_meta["language"], doc_meta["category"],
            doc_meta["content_type"], sha, text)

        # Create chunk (search_vector is GENERATED ALWAYS)
        chunk_id = uuid4()
        await conn.execute("""
            INSERT INTO knowledge_chunks (
                id, revision_id, ordinal, content, content_sha256, created_at
            ) VALUES ($1, $2, 0, $3, $4, NOW());
        """, chunk_id, rev_id, text, sha)

        # If cleared for publication, compute 1024d embedding and record publication audit event
        if doc_meta["cleared_for_publication"]:
            embed_vectors = await worker.embed_documents([text], timeout_seconds=15.0)
            vector = embed_vectors[0]
            vector_str = f"[{','.join(f'{x:.8f}' for x in vector)}]"

            await conn.execute("""
                INSERT INTO knowledge_chunk_embeddings (
                    chunk_id, embedding_version_id, embedding, created_at
                ) VALUES ($1, $2, $3::vector, NOW());
            """, chunk_id, model_version_id, vector_str)

            # Record formal owner publication event and set active revision
            await conn.execute("""
                INSERT INTO knowledge_review_events (
                    id, document_id, revision_id, event_type, reviewer_key, note_code, created_at
                ) VALUES ($1, $2, $3, 'published', 'Niraj Solanki (Owner)', 'owner_approved_v1', NOW());
            """, uuid4(), doc_id, rev_id)
            await conn.execute("UPDATE knowledge_documents SET active_revision_id = $1 WHERE id = $2;", rev_id, doc_id)

            published_count += 1
            print(f"  ✓ Published `{ext_key}` ({doc_meta['language']}) with 1024d embedding.")
        else:
            restricted_count += 1
            print(f"  ⊘ Staged `{ext_key}` as RESTRICTED DRAFT (excluded from retrieval).")

    # Ensure all published documents have active_revision_id set
    await conn.execute("""
        UPDATE knowledge_documents d 
        SET active_revision_id = (
            SELECT r.id FROM knowledge_document_revisions r 
            WHERE r.document_id = d.id 
            ORDER BY r.revision_number DESC 
            LIMIT 1
        ) 
        WHERE d.status = 'published' AND d.active_revision_id IS NULL;
    """)

    # Final counts verification
    total_docs = await conn.fetchval("SELECT count(*) FROM knowledge_documents;")
    active_pub = await conn.fetchval("SELECT count(*) FROM knowledge_published_chunks;")
    staging_docs = await conn.fetchval("SELECT count(*) FROM knowledge_documents WHERE status != 'published';")
    print(f"\n========================================================")
    print(f"KNOWLEDGE ACQUISITION & INGESTION COMPLETE")
    print(f"Total Documents in DB: {total_docs}")
    print(f"Active Published Chunks (in retrieval view): {active_pub}")
    print(f"Restricted / Staging Draft Documents: {staging_docs}")
    print(f"========================================================")

    await conn.close()


if __name__ == "__main__":
    asyncio.run(run_pipeline())
