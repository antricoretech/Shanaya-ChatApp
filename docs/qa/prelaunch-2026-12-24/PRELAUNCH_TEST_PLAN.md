# Pre-Launch Acceptance Test Plan (2026-12-24)

## Scope & Environment

- **Repository:** `antricoretech/Shanaya-ChatApp`
- **Branch / Commit:** `feature/shanaya-v2` @ `64229cab88474b0cc3a6384231af758a9aae23af` (`62` uncommitted working-tree paths preserved)
- **Local Frontend:** `http://127.0.0.1:3010` (Next.js `15.5.29`, Node `v24.17.0`)
- **Local Backend:** `http://127.0.0.1:8010` (FastAPI, Python `3.12.16`, Alembic `0039_monetization_control_center (head)`)
- **Isolated Integration Stack:** `shanaya-qa-prelaunch` Docker Compose (PostgreSQL 17 + pgvector, Redis 8, Mailpit)
- **Production Smoke Target (Read-Only):** `https://shanaya.quietchat.in`

## Covered Test Areas

1. **TEST 01:** Production Build & Server Health
2. **TEST 02:** Registration, Email OTP & Login
3. **TEST 03:** Real Shanaya Conversations (3 live LLM journeys, 30 turns)
4. **TEST 04:** Credits, Access & Launch Offer
5. **TEST 05:** Mobile User Experience (320px–1366px)
6. **TEST 06:** Admin Panel & Security
7. **TEST 07:** Chat Memory & AI Inspector
8. **TEST 08:** Discover, Moments & Media
9. **TEST 09:** Promotional OfferWall & Popup Management
10. **TEST 10:** Backup, Privacy & Production Smoke
