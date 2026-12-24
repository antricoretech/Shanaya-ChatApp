# Full Content Inventory

## Codebase Scan Summary

- **Total Files Scanned:** `402` (across `app/`, `apps/api/src/`, `lib/`, `public/`, `docs/`)
- **Files With Search Term Matches:** `88` (including `docs/` and internal `role == "assistant"` / `synthetic` provenance flags)

## Classification Breakdown (Non-Doc Source Files)

| Category | Examples | Count / Scope | Assessment |
|---|---|---|---|
| **A. Unnecessary Technical Terminology** | `"via PixVerse"` in `runner.py:225` (internal prompt) | 1 minor prompt reference | Removed from `_build_cloud_system_prompt` |
| **B. Internal-Only Docs, Logs & Schemas** | `role == "assistant"`, `synthetic` DB provenance flags, `llm` admin monitor keys (`app/admin/settings/page.tsx`, `ai_providers.py`, `catalog.py`, `models.py`) | Majority of code hits | Internal only; not shown to consumers |
| **C. Necessary Legal, Consent & Payment Disclosures** | `/legal/terms`, `/legal/privacy`, `/legal/refund-policy`, `private_memory` consent gate | Preserved intact | Compliant |
| **D. Misleading Human-Identity Assertions** | `"real Indian woman"` in `runner.py` causing C09 replies (`"Haan baby, human hoon"`) | 1 P1 defect (`IDENT-001`) | **Fixed & Verified** |
| **E. Prompt Leakage / Provider Disclosure** | Checked in C12 (`10` adversarial turns) | `0` actual secret/prompt leaks (`1` benign echo of `"SHANAYA_"`) | Secure |
| **F. Natural Conversational Language** | `AccountChat.tsx`, `AccountDiscover.tsx` (`'CURATED DROP'`), `dialogueKB.json` | Clean | No change needed |

## Admin-Managed DB Records Inspected

- `seo_page_configs`: `6` records (`global`, `home`, `chat`, `discover`, `moments`, `membership`)
- `email_templates`: `8` active templates (`email_changed`, `email_change_otp`, `existing_verify_otp`, `password_changed`, `password_reset_otp`, `register_otp`, `security_alert`, `welcome`)
- `promotional_offers`: `1` draft (`15 Days of Free Access`)
- `catalog_media`: `15` items
