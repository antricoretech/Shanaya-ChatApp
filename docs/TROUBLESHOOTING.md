# Shanaya App — Troubleshooting & Diagnostics

This guide covers common setup issues, diagnostic checks, and recovery procedures for local developers.

---

## 1. Quick Health Check

Always run the built-in diagnostic tool first:
```bash
npm run local:doctor
```
This checks:
- Local state directory permissions (`0700`)
- Environment configuration file permissions (`0600`)
- Docker container availability (PostgreSQL, Redis, Mailpit)
- Port availability (`5432`, `6379`, `1025`, `8025`, `8000`, `3000`)
- Database connectivity and current migration revision
- Model readiness in LM Studio

---

## 2. Common Issues & Solutions

### A. AI Inference Errors (`503 Service Unavailable / llm_unavailable`)
- **Symptom:** Chat replies fail with error code `llm_unavailable`.
- **Cause 1:** LM Studio server is not running on port 1234.
  - *Fix:* Run `lms server start --bind 127.0.0.1 --port 1234`
- **Cause 2:** Wrong model or identifier loaded.
  - *Fix:* Ensure the loaded identifier is `shanaya-qwen3-14b`. Load it using:
    ```bash
    lms load qwen3-14b --context-length 8192 --parallel 1 --gpu max --identifier shanaya-qwen3-14b --yes
    ```
- **Diagnostic:** Run `npm run model:verify` to run an automated synthetic generation test.

### B. Database Migration Errors (`relation does not exist` or `permission denied`)
- **Symptom:** Migration fails with permission error on `public` schema.
- **Cause:** PostgreSQL 15+ restricts default public schema permissions for newly created roles.
- **Fix:** Connect as superuser (`postgres`) and grant schema permissions:
  ```bash
  docker compose exec postgres psql -U postgres -d shanaya -c "GRANT ALL ON SCHEMA public TO shanaya;"
  ```
- Then re-run: `cd apps/api && uv run alembic upgrade head`

### C. Email Verification Link Not Received
- **Symptom:** Registration succeeds in the browser, but you need the verification link.
- **Solution:** Mailpit captures all local emails. Open your browser at `http://127.0.0.1:8025` to view the captured emails and click the single-use verification token.

### D. Redis Queue Connection Refused
- **Symptom:** Background automatic memory worker logs `ConnectionRefusedError: [Errno 61] Connect call failed`.
- **Cause:** Redis container is stopped or port `6379` is blocked.
- **Fix:** Run `docker compose restart redis` and verify with `docker compose ps`.

### E. Private Memory Decryption Error (`InvalidToken`)
- **Symptom:** `InvalidToken` raised when querying or retrieving memories.
- **Cause:** `SHANAYA_MEMORY_ENCRYPTION_KEY` changed after memories were encrypted.
- **Fix:** The Fernet encryption key must remain stable across restarts. Never change this key unless performing an authorized data wipe.

---

## 3. Pre-Commit Security Failure
- **Symptom:** `npm run security:scan` reports security violations.
- **Cause:** A tracked file contains a private key, unmasked database password, or prohibited dump (`.sql`, `.dump`, `.key`).
- **Fix:** Remove the secret or exclude the file in `.gitignore`. Safe templates should be named with `.example` extension.
