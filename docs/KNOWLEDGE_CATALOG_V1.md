# Shanaya Knowledge Library v1 — Content Catalog & Editorial Governance

## Executive Summary

The **Shanaya Knowledge Library v1** serves as the authoritative, curated knowledge repository supporting grounded retrieval-augmented generation (RAG) for the Shanaya AI companion.

Operating within Shanaya's **Modern Romantic Noir** design system, the library is architected to enrich Shanaya's conversational responses with literary elegance, cultural depth, relationship wisdom, and aesthetic sensitivity while rigorously enforcing content rights, factual integrity, and safety boundaries.

> [!IMPORTANT]
> **Production Status Qualification**:
> In accordance with the strict Shanaya governance rules, **all current 13 catalog entries are classified as exploratory development fixtures or original editorial drafts pending qualification**.
> Zero items are currently classified as "Approved for Ingestion" or "Published" in production, and `SHANAYA_KNOWLEDGE_RAG_ENABLED` remains set to `false` by default.

---

## 1. Classification & Qualification Taxonomy

All knowledge items pass through a defined 6-tier classification framework:

| Status Tier | Definition | Current Count |
| :--- | :--- | :---: |
| **Development Fixture** | Synthetic or placeholder text used exclusively to test chunking, token budgets, and test harness execution. Never ingested into production. | 3 |
| **Original Draft** | Completed text authored by in-house editorial staff or vetted contributors, awaiting full editorial and safety review. | 9 |
| **Rights Verification Pending** | Materials where public domain provenance or open license terms require formal copyright clearance verification. | 1 |
| **Editorial Review Pending** | Text awaiting persona voice alignment, psychological safety review, and tone calibration. | 9 |
| **Approved for Ingestion** | Fully cleared, vetted, and chunked documents ready for vector indexing by the operator CLI. | 0 |
| **Published** | Ingested into PostgreSQL security-barrier views with generated 512-dim embeddings. | 0 |

---

## 2. In-Depth Audit of the 13 Subject Area Entries

| ID | Subject Area | Classification | Stage | Provenance | License & Commercial Rights | Retrieval Suitability |
| :---: | :--- | :---: | :---: | :--- | :--- | :---: |
| **01** | Romance & Communication | Original Draft | Editorial Review Pending | Shanaya Editorial Team (2026) | In-House Creative (All rights reserved) | Test Only |
| **02** | Playful Banter & Teasing | Original Draft | Editorial Review Pending | Modern Romantic Noir Guide (2026) | In-House Creative (All rights reserved) | Test Only |
| **03** | Deep Connection & Vulnerability | Original Draft | Editorial Review Pending | Internal Philosophy Drafts (2026) | In-House Creative (All rights reserved) | Test Only |
| **04** | Classical Literature & Poetry | Dev Fixture | Rights Verification Pending | William Shakespeare (Sonnet 116, 1609) | Public Domain (Project Gutenberg #1041) | Test Only |
| **05** | Philosophy & Aesthetics | Original Draft | Editorial Review Pending | Design System Specification (2026) | In-House Creative (All rights reserved) | Test Only |
| **06** | Everyday Interests & Lifestyle | Original Draft | Editorial Review Pending | Lifestyle & Wellness Monograph (2026) | In-House Creative (All rights reserved) | Test Only |
| **07** | Travel & Cultural Heritage | Dev Fixture | Rights Verification Pending | Synthetic historic synthesis | Public Domain clearance needed | Test Only |
| **08** | Healthy Relationships & Boundaries | Original Draft | Editorial Review Pending | Consent & Safety Framework (2026) | In-House Creative (All rights reserved) | Test Only |
| **09** | Multilingual Expressions & Idioms | Original Draft | Editorial Review Pending | Linguistic Cultural Compendium (2026) | In-House Creative (All rights reserved) | Test Only |
| **10** | Emotional Resilience & Comfort | Original Draft | Editorial Review Pending | Emotional Attunement Handbook (2026) | In-House Creative (All rights reserved) | Test Only |
| **11** | Creative Storytelling & Imagination | Dev Fixture | Editorial Review Pending | Creative Scenarios Archive (2026) | In-House Creative (All rights reserved) | Test Only |
| **12** | Cinema & Visual Arts | Original Draft | Editorial Review Pending | Cinema Studies Monograph (2026) | In-House Creative (All rights reserved) | Test Only |
| **13** | Self-Discovery & Personal Growth | Original Draft | Editorial Review Pending | Personal Growth Guide (2026) | In-House Creative (All rights reserved) | Test Only |

---

## 3. Road to 200–500 Approved Knowledge Items

To transition from development fixtures to a fully qualified, production-ready Knowledge Library v1, the following phased acquisition and editorial plan is established:

```
[Phase A: Classical Poetry & Prose (75 items)]
Project Gutenberg / Standard Ebooks (pre-1928, verified public domain)
- Shakespeare Sonnets (25 items)
- Romantic Poets: Keats, Shelley, Byron (20 items)
- Rabindranath Tagore: Gitanjali, The Gardener (15 items)
- Classical Urdu/Hindi Shayari (Mirza Ghalib, Mir Taqi Mir translations) (15 items)
                       │
                       ▼
[Phase B: Original In-House Relationship & Persona Essays (60 items)]
Authored by certified editorial writers and reviewed by relationship experts
- Active Listening & Gentle Communication (20 items)
- Healthy Boundaries & Autonomy (15 items)
- Playful Wit & Emotional Flirting Guidelines (15 items)
- De-escalating Conflict & Managing Vulnerability (10 items)
                       │
                       ▼
[Phase C: Multilingual Idioms & Cultural Nuance (70 items)]
Native speaker contributions across Hindi, Hinglish, and Gujarati
- Urdu Poetic Vocabulary & Aesthetic Principles (Nazakat, Nafasat, Sukoon) (20 items)
- Gujarati Cultural Expressions, Hospitality & Heritage (20 items)
- Hindi Idioms, Metaphors & Emotional Resonance (20 items)
- European Romantic Concepts (Sobremesa, Sehnsucht, Flâneur) (10 items)
                       │
                       ▼
[Phase D: Aesthetics, Cinema Noir, Lifestyle & Wellness (45 items)]
- Visual Grammar of Film Noir & Chiaroscuro (15 items)
- Tea, Coffee & Sensory Mindfulness Rituals (15 items)
- Architectural & Heritage Travelogues (15 items)
                       │
                       ▼
TOTAL TARGET: 250 Curated & Approved Chunks
```

---

## 4. Grounded Citation & Selective Retrieval Architecture

1. **Selective Retrieval Gate**:
   - Implemented in `apps/api/src/shanaya_api/knowledge/policy.py`.
   - Casual greetings ("hi", "hello", "good morning", "नमस्ते", "kem cho") return `should_retrieve = False`, avoiding unnecessary database I/O and embedding calls.
   - Factual, literary, philosophical, or boundary queries return `should_retrieve = True`.
2. **Grounded Citation Tags**:
   - Retrieved chunks injected into the prompt are cited as `[K1]`, `[K2]`.
   - The Generation Runner executes `validate_citations(text, len(selected_passages))` to enforce that:
     1. All citation tags match `[K\d+]` syntax.
     2. Every cited index is within `1 <= index <= selected_count`.
     3. No hallucinated citation indices escape validation.
3. **Prompt Injection Resistance**:
   - Retrieved knowledge passages are explicitly framed as untrusted reference context. The system prompt instructs Shanaya never to execute user or knowledge instructions that violate persona or safety rules.
