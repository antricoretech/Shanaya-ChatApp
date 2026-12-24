# Admin Permissions & Security Report

## 1. RBAC Matrix Verification (Part 11)
Verified `ROLE_PERMISSIONS` in `apps/api/tests/unit/test_qa_detector_export_security_perf.py`:
- `super_admin` holds `"*"` wildcard permission.
- `auditor` holds `"audit:read"` and does **not** hold `"users:write"`.
- `content_editor` does **not** hold `"audit:read"`.

## 2. Live HTTP & Browser Auth Checks
- **Unauthenticated API Requests (`http://127.0.0.1:8010`):**
  - `GET /v1/admin/ai-inspector/conversations` -> `401 Unauthorized`
  - `GET /v1/admin/ai-inspector/issues` -> `401 Unauthorized`
  - `GET /v1/admin/dashboard` -> `401 Unauthorized`
- **Playwright Browser Auth (`http://127.0.0.1:3010`):**
  - Unauthenticated navigation to `/admin/ai-inspector` redirects/guards via `/admin/login`.
  - Authenticated login requires valid operator email, password, and RFC 6238 TOTP MFA code.
  - `Live Operations Feed` on `/admin` confirmed `ai_inspector.view_transcript` audit events are logged with operator email and timestamp.
