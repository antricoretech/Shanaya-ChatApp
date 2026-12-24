# Registration, Email OTP & Login Report (TEST 02)

## Execution Method

- **Automated Isolated Suite:** `apps/api/tests/integration/test_auth.py` executed against isolated PostgreSQL 17, Redis 8, and Mailpit (`shanaya-qa-prelaunch`).
- **Browser / Playwright Checks:** Verified `/register`, `/sign-in`, and protected-route/API behavior on `http://127.0.0.1:3010` across all 7 viewports (`320px`–`1366px`).

## Verified Coverage (`AUTH-01`–`AUTH-18`)

- Synthetic registration, Mailpit OTP delivery, OTP verification, incorrect OTP rejection, expired OTP rejection, replay prevention, resend rate-limiting, duplicate email handling, valid/invalid login, session persistence, logout invalidation, OTP password reset with session revocation, and CSRF enforcement all passed inside `test_auth.py` (part of the `45 passed` isolated integration run).
- Unauthenticated `/api/v1/admin/users` returned `401`; `/register` and `/sign-in` rendered across `320px`–`1366px` with `0` horizontal overflow and `0` page errors.
- **External Production SMTP Inbox (Hostinger):** **NOT EXECUTED** during this local pre-launch pass (Mailpit used in isolated automation).
