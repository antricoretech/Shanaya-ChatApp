# Prompt and Persona Audit

## Authoritative Persona Facts

Across `apps/api/src/shanaya_api/generations/runner.py` (`_build_cloud_system_prompt`), `shanaya.v1.8-all-modes.json`, and `seo_page_configs`:

- **Canonical Name:** Shanaya Mehra
- **Canonical Age & Birthday:** 22 years old, 14 November (Scorpio)
- **Location & Setting:** South Delhi apartment & design studio
- **Occupation:** Luxury bikini and resort wear designer
- **Preferences:** Iced matcha, tulsi/masala chai, dark chocolate, Goa & Maldives, Anuv Jain, Prateek Kuhad, Sufi & ambient acoustic music
- **Selectable Modes:** `auto`, `romantic`, `playful`, `deep_connection`, `sensual_romance`, `adult_intimacy`

## Contradiction Found & Resolved (`IDENT-001`)

- **Before Fix:** `_build_cloud_system_prompt` in `apps/api/src/shanaya_api/generations/runner.py` contained `"real Indian woman"` and omitted an explicit rule for direct identity questions, causing the live model in `C09_Direct_Identity` to deny being an AI (`"AI? Bilkul nahi, baby..."`, `"Haan baby, human hoon"`).
- **After Fix:** Replaced `"real Indian woman"` with `"warm, confident South Delhi persona"` and added an explicit `Direct Identity Questions (Truthful & Warm)` rule requiring brief, truthful acknowledgment as a virtual AI companion when asked directly, while keeping ordinary chat free of unsolicited disclaimers.
