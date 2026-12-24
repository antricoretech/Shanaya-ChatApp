# Go-Live Decision — Shanaya Web App

## Classification: **CONDITIONAL GO — Limited Launch Only**

### Rationale

All **10 pre-launch test areas** executed on the local release candidate (`feature/shanaya-v2` @ `64229cab88474b0cc3a6384231af758a9aae23af` + local uncommitted changes) passed with **0 P0 defects** and **0 P1 defects**:
- Production frontend build (`npm run build`) succeeded (`60/60` static pages).
- Backend health, readiness, PostgreSQL, Redis, and Alembic `0039_monetization_control_center (head)` are healthy.
- Isolated integration suites (Auth/OTP, Monetization, Membership, Payments, Private Memory, Promotions, Admin RBAC, Catalog/Moments, Generations V2) passed **45/45**.
- Live LLM chat across English (`auto`), Hindi/Hinglish (`playful`), and Romantic (`sensual_romance`) passed **30/30** turns with zero empty replies and verified intra-conversation recall.
- Playwright Mobile UX passed **49/49** viewport×route checks (`320px`–`1366px`) with `0` overflow, `0` broken images, and `0` JS errors.
- Backup & restore (`pg_dump` / `pg_restore` into disposable DB) and read-only production smoke (`https://shanaya.quietchat.in`) passed.

### Conditions Required Before Full Public Opening

1. **Commit & Deploy Release Candidate:** Review, commit, and deploy the local release candidate (including `0039_monetization_control_center`, OfferWall/Popup Manager, and AI Inspector) to production, running `alembic upgrade head`.
2. **Physical Device Spot-Check:** Perform one quick smoke pass on a real Android Chrome and iPhone Safari device (Playwright emulation passed, physical handsets were not available).
3. **External SMTP & Payment Gate Verification:** Confirm Hostinger SMTP delivery from production to a test inbox and keep live payments disabled until sandbox/live gateway keys are explicitly enabled.
4. **Embedding Worker (If Live RAG Enabled):** Ensure `Qwen3-Embedding-0.6B` weights are present on the target host if `SHANAYA_KNOWLEDGE_RAG_ENABLED=true` is used in production.
5. **Monitoring & Rollback:** Keep `Emergency Restore Original Pricing` (`/admin/monetization`) and `alembic downgrade` procedures ready during initial launch window.
