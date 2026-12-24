# Shanaya Web App — Authentication, Email Verification & Admin Management System

## 1. Architecture Overview
Self-managed authentication, 6-digit email OTP verification, transactional SMTP email delivery, and admin management integrated natively into the Shanaya Next.js + FastAPI + PostgreSQL + Redis + Alembic stack.

### Core Modules
- **Backend Configuration & Runtime Settings**: `apps/api/src/shanaya_api/core/settings.py`, `apps/api/src/shanaya_api/runtime_settings.py`, `.env.example`
- **Database Schema & Migration**: `apps/api/src/shanaya_api/db/models.py`, `apps/api/migrations/versions/0032_auth_otp_email_system.py`
- **OTP Security Service**: `apps/api/src/shanaya_api/auth/otp.py`
- **Centralized SMTP & Email Delivery Service**: `apps/api/src/shanaya_api/email/service.py`, `apps/api/src/shanaya_api/email/templates.py`, `apps/api/src/shanaya_api/auth/email.py`, `apps/api/src/shanaya_api/workers.py`
- **Consumer Auth & Account Endpoints**: `apps/api/src/shanaya_api/api/v1/auth.py`, `apps/api/src/shanaya_api/api/v1/accounts.py`, `apps/api/src/shanaya_api/auth/sessions.py`, `apps/api/src/shanaya_api/schemas/accounts.py`
- **Admin Backend Endpoints**: `apps/api/src/shanaya_api/api/v1/admin/auth_email.py`, `apps/api/src/shanaya_api/api/v1/admin/users.py`, `apps/api/src/shanaya_api/api/v1/admin/__init__.py`
- **Frontend Consumer UI**: `app/components/account/OtpInput.tsx`, `app/components/account/AuthForm.tsx`, `app/components/account/AccountProfile.tsx`
- **Frontend Admin UI**: `app/admin/layout.tsx`, `app/admin/authentication/page.tsx`, `app/admin/email/page.tsx`, `app/admin/users/page.tsx`

## 2. Database Schema & Backward Compatibility (`0032_auth_otp_email_system`)
- **`users`**: Preserves all existing active users (including pre-existing unverified users via updated `ck_verified_credentials`). Adds `last_login_at`, `last_login_ip_hash`, `last_failed_login_at`, `password_changed_at`, `suspended_at`, `suspended_reason`, `registration_completed_at`, `registration_benefits_granted`.
- **`sessions`**: Adds `user_agent`, `ip_hash`, `remember_me`.
- **`email_outbox`**: Nullable `user_id`, `delivery_log_id`, `email_type`, `dedupe_key`.
- **`pending_registrations`**: Stores unverified registration submissions prior to OTP completion (zero pre-verification wallet credits or entitlements).
- **`otp_challenges`**: Purpose-isolated, session-bound HMAC-SHA256 OTP challenges (`register_verify`, `existing_verify`, `password_reset`, `email_change`) with attempt count, resend count, delivery status, and atomic consumption timestamps.
- **`password_reset_authorizations`**: Single-use, short-lived reset authorization tokens issued after password-reset OTP verification.
- **`email_delivery_logs`**: Full transactional email tracking (`queued`, `accepted`, `failed`, `expired`, `rate_limited`, `provider_message_id`, `failure_category`, `retry_count`).
- **`email_templates` & `email_template_versions`**: Editable, HTML-sanitized templates with placeholder validation and version history.

## 3. Security Controls
- **6-digit OTP**: Generated via `secrets.randbelow(1_000_000)`, hashed with server-keyed HMAC-SHA256 (`purpose:email:code`), compared via `hmac.compare_digest`.
- **Single-Use & Atomic**: `UPDATE otp_challenges ... WHERE consumed_at IS NULL AND revoked_at IS NULL AND expires_at > now RETURNING id`.
- **Rate Limits & Abuse Controls**: 5-minute OTP validity, 60-second resend cooldown, max 5 attempts per OTP, max 5 OTP requests/hour/email, prior OTP invalidated on resend, generic password-reset responses to prevent email enumeration, failed login throttling (`login_max_failures`), and no plaintext OTP/password/token logging.
- **SMTP Security**: Enforces `ssl.create_default_context()` certificate verification; supports implicit SSL (port 465 for `quietchat.in`), STARTTLS, and local Mailpit (`127.0.0.1:12050`) without disabling TLS checks in production.

## 4. Production Deployment Checklist
1. Ensure `.env` on production contains:
   - `SMTP_HOST=quietchat.in`
   - `SMTP_PORT=465`
   - `SMTP_ENCRYPTION=ssl`
   - `SMTP_USERNAME=shanaya@quietchat.in`
   - `SMTP_PASSWORD=<mailbox-secret>`
   - `SMTP_SENDER=shanaya@quietchat.in`
   - `SMTP_FROM_NAME=Shanaya`
2. Run `alembic upgrade head` in `apps/api`.
3. Rebuild Next.js (`npm run build`) and restart `shanaya`, `shanaya-api`, and `shanaya-worker` in PM2.
4. Open `/admin/email` -> `SMTP & Diagnostics` and run **Test Connection & TLS**, **Test Authentication**, and **Send Test** from the production host.
