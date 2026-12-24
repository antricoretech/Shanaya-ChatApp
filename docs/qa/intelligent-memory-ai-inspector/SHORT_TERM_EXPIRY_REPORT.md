# Short-Term Event Memory & Expiry Report (Post-Remediation)

## 1. Remediation (`BUG-001` Fixed)
- **Root Cause:** `_extract_short_term_events` in `apps/api/src/shanaya_api/private_memory/automatic.py` required `{2,30}?` characters before the event noun, rejecting direct nouns (`"Tomorrow I have an interview."`, `"Kal mera exam hai."`, `"Aaj meri meeting hai."`).
- **Fix Applied:**
  - Allowed `{0,3}?` optional modifier words before event nouns across English, Hindi, Hinglish, and Gujarati (`aavtikale`, `aaje`, `aavta aathvadiye`, `aa weekend`).
  - Added explicit calendar date parsing (`_extract_explicit_event_date`, e.g. `28 December`, `December 28`, `YYYY-MM-DD`), weekday rescheduling (`postponed to Monday` -> updates canonical `"Upcoming: Interview"`), and cancellation (`expires_at = now - 1s`).
  - Filtered completed past events (`"Yesterday I attended an event."`), inline reported/quoted speech (`She said "Tomorrow I have an interview"`), hypotheticals (`What if...`, `Imagine that...`), and rumor/unsupported claims (`Rumor has it...`).

## 2. Verification Results (`test_part4_short_term_event_scenarios_and_expiry_boundaries`)
- **Active Event Scenarios (10/10 extracted):** `Tomorrow I have an interview.`, `Kal mera exam hai.`, `Aaj meri meeting hai.`, `This weekend I am travelling.`, `Next week I have a presentation.`, `My interview was postponed to Monday.`, `My birthday is next month.`, `My appointment is on 28 December.`, `Aavtikale maro interview chhe.`, `Aaje mari meeting chhe.`
- **Rejected Negative Scenarios (5/5 rejected):** Past event, hypotheticals (`What if...`, `Imagine that...`), inline quotation (`She said "..."`), and rumor claim.
- **Timezone & Boundary Check:** Verified timezone-aware IST (`+05:30`) `event_at` preservation and `-1s` / `+1s` boundary around `expires_at`.
