# Shanaya App — Security, Privacy & Compliance Policy

**Security Classification:** Confidential / Internal Team Access Only  
**Compliance Standard:** Zero-Knowledge Client Privacy & Principle of Least Privilege

---

## 1. Zero-Knowledge Client Privacy Architecture

Shanaya App is engineered so that consumer emotional privacy is mathematically protected:

1. **Client Encryption at Rest:**
   - User private memories (titles, notes, and vector representations) are encrypted with AES-128-CBC and HMAC-SHA256 (Fernet) prior to database insertion.
   - Plaintext memory content is never written to PostgreSQL tables or query logs.
2. **Absolute Admin Separation:**
   - The operator Admin API contains **zero** routes, views, or endpoints to read, query, search, or export consumer conversations or decrypted private memories.
   - Any operator attempt to probe conversation paths returns `404 Not Found`.
3. **Zero Plaintext in Background Queues:**
   - Extraction jobs enqueued into Redis list `shanaya:queue:automatic_memory` store encrypted payloads only. Plaintext dialog is never persisted in Redis.

---

## 2. Operator Access & Role-Based Access Control (RBAC)

The administrative layer enforces multi-layered boundaries:
- **Loopback Only:** All `/admin/*` routes strictly reject requests originating outside `127.0.0.1` and `::1`.
- **Mandatory RFC 6238 TOTP MFA:** Two-factor authentication is required for all administrative sessions.
- **Double-Submit CSRF Protection:** All mutative endpoints require matching cryptographic CSRF tokens.
- **Four Distinct Roles:**
  - `super_admin`: Full system control and telemetry.
  - `content_editor`: Reviews knowledge rights and manages catalog media.
  - `support_operator`: Manages consumer account lifecycles.
  - `auditor`: Read-only access to audit logs and health probes.

---

## 3. Secret Management & Repository Hygiene

- **Never Commit Secrets:** `.gitignore` strictly excludes `.env`, `*.key`, `*.sql`, `backup_*.sql`, and local credentials.
- **Automated Scanning:** Run `npm run security:scan` before staging or committing changes.
- **Independent Local Secrets:** Every team developer must generate unique passwords, encryption keys, and admin credentials. Do not share or reuse developer secrets.

---

## 4. Reporting Vulnerabilities

If you identify a security or privacy vulnerability, do not open a public issue. Report it directly to the repository owner or security lead.
