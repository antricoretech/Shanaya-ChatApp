# Task 006 — Source Governance and Licensing Register

## Rules

Web accessibility is not permission. Before acquisition, an operator records
the exact source, author or publisher, edition, URL/internal provenance,
license and evidence, and a separate evidence-backed decision for commercial
use, embedding, retrieval, and translation/derivative use. Each decision has
its own reviewer, timestamp, and note. If any required right is missing,
unclear, or denied, the source remains unusable. User conversations,
copyrighted books without explicit permission, and unrestricted crawling are
prohibited.

Rights approval and editorial publication are separate decisions. Consent,
healthy relationship, medical, and mental-health education requires a current,
qualified source and reviewer; historical literature is not authority for
modern advice. Human review must include the languages/cultural contexts the
material claims to represent.

## Register

The initial register intentionally contains no approved sources and no ingested
content. Proposed records can be registered without text. Approval requires
four separate reviews: `commercial_use`, `embedding`, `retrieval`, and
`translation_derivative` (`approved` with evidence or an explicit
`not_applicable` decision for translation/derivative rights). A later rejection
revokes eligibility immediately. Legacy aggregate approvals do not
automatically become these decisions. Potential source classes below
are discovery placeholders;
they are not permissions, endorsements, or sourced text.

| Proposed source class | Category | Language | Rights/provenance state | Ingestion state |
| --- | --- | --- | --- | --- |
| Shanaya-authored communication and conversation guidance | Romance/communication; playful banter; deep connection | To be authored/reviewed | Ownership and editorial sign-off required | Not ingested |
| Individual public-domain poetry/literary editions | Literature/cultural history | Edition-specific | Public-domain status and translation rights unverified | Not selected |
| Licensed relationship/consent education material | Consent/relationship education | Source-specific | Commercial and embedding terms unverified | Not selected |
| Licensed everyday-interest references | Everyday interests | Source-specific | Commercial and embedding terms unverified | Not selected |
| Human-authored multilingual/cultural references | Multilingual/cultural references | en/hi/hinglish/gu | Contributor rights and native review required | Not selected |
| Original fictional scenario examples | Creative fiction | To be authored/reviewed | Shanaya ownership and editorial sign-off required | Not ingested |

Registration placeholders must not contain copied external text. A future
approved source record must include the exact title, author, URL or internal
provenance, edition and translator, license identifier and evidence URI,
separate permission decisions and evidence, language, category, content type,
review status, version/checksum, effective date, reviewer, and next review
date. Missing evidence means `proposed`, never `approved`. The local operator
uses `review-source-right` once per right; registration manifests cannot grant
permissions.

## Embedding model license gate

The pinned Qwen3-Embedding-0.6B revision was downloaded to a local model cache
for owner-authorized internal technical evaluation, and its local artifact
hashes were verified against the pinned manifest. The model remains an
evaluation-only dependency. Current upstream evidence is recorded in
[embedding configuration](KNOWLEDGE_EMBEDDINGS.md) and
[Task 006.2 evidence](TASK_006_2_EVIDENCE.md). The model-page metadata says
Apache-2.0 and Qwen's official embedding announcement describes the released
series as Apache-2.0, while the model card calls the series “proprietary” and
the inspected model repository root did not list a `LICENSE` file. This mismatch
is unresolved; local acquisition and checksum verification are not legal
clearance. Commercial deployment, redistribution, external corpus ingestion,
and ordinary-user RAG remain unauthorized.

### Task 006.1 pinned provenance record

| Field | Recorded evidence |
| --- | --- |
| Repository | `Qwen/Qwen3-Embedding-0.6B` |
| Revision | `97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3` |
| Upstream model-card label | Hub metadata says `apache-2.0` at the pinned README |
| Publisher statement | Qwen's official announcement says the series was released under Apache 2.0 |
| Conflicting wording | The same model card describes the series as a “proprietary model of the Qwen family” |
| Pinned repo root | No standalone `LICENSE` entry in the pinned file list |
| Weight artifact | `model.safetensors`, upstream reported size about 1.19 GB |
| Published SHA-256 | `0437e45c94563b09e13cb7a64478fc406947a93cb34a7e05870fc8dcd48e23fd` |
| Local acquisition | Owner-authorized internal evaluation cache; pinned manifest and local hashes recorded in Task 006.2 evidence |
| Rights decision | Commercial/redistribution scope unresolved; internal evaluation does not resolve or extend rights |

Evidence links: [pinned model card](https://huggingface.co/Qwen/Qwen3-Embedding-0.6B/blob/97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3/README.md),
[pinned repository file tree](https://huggingface.co/Qwen/Qwen3-Embedding-0.6B/tree/97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3),
[pinned weight metadata](https://huggingface.co/Qwen/Qwen3-Embedding-0.6B/blob/97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3/model.safetensors),
and the [Qwen publisher announcement](https://qwenlm.github.io/blog/qwen3-embedding/).

The external rights decision remains a separate gate. Do not expand model use,
redistribute weights, publish external corpus content, or treat metadata and
publisher statements as legal certification.
