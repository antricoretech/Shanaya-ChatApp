# Legal and Disclosure Review

## Audited Surfaces

1. **Legal Pages (`/legal`, `/legal/terms`, `/legal/privacy`, `/legal/refund-policy`):**
   - Verified `200 OK` on production (`https://shanaya.quietchat.in`) and clean rendering on `/legal/terms` locally (`desktop` & `mobile`, `0` overflow, `0` JS errors).
2. **Private Memory Consent Gate (`/v1/private-memory/status`, `/v1/private-memory/consent`):**
   - Verified consent gating (`403` before opt-in, explicit `policy_version` opt-in required).
3. **Automated Companion Disclosure:**
   - `shanaya.v1.8-all-modes.json` (`"fictional_ai_companion"`) and `_build_cloud_system_prompt` (updated in `runner.py`) now both enforce truthful disclosure when users directly ask about Shanaya's AI nature, without injecting robotic disclaimers into ordinary chat.
