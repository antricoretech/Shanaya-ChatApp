# Shanaya App — Testing & Quality Assurance Guide

This document describes the testing architecture, suites, and procedures for validating Shanaya App across backend services, frontend user interfaces, and live model interactions.

---

## 1. Test Suite Overview

| Test Layer | Framework | Scope | Command |
|:---|:---|:---|:---|
| **Repository Security** | Custom Scanner | Secrets, API keys, private keys, database dumps | `npm run security:scan` |
| **Model Readiness** | Custom Diagnostic | LM Studio alias, 8192 context, non-thinking, embedding worker | `npm run model:verify` |
| **Backend Unit Tests** | `pytest` + `pytest-asyncio` | API endpoints, persona engine, RAG logic, memory queue, security | `uv run --project apps/api pytest apps/api/tests/unit` |
| **Frontend Unit Tests** | Vitest + React Testing Library | Navigation, UI state, profile forms, memory revocation modal | `npm test` |
| **TypeScript Strictness** | `tsc --noEmit` | Strict mode type verification across entire Next.js codebase | `npm run typecheck` |
| **Production Build** | `next build` | Production bundle generation and static page compilation | `npm run build` |
| **Live Browser Acceptance**| Playwright | End-to-end user journeys (Chat, Profile, Admin Panel V1) | `npx playwright test -c playwright.live.config.ts` |

---

## 2. Running Backend Unit Tests

The backend test suite contains **1,008 automated unit tests** covering all security, migration, and business logic:

```bash
uv run --project apps/api pytest apps/api/tests/unit
```
To run a specific test file:
```bash
uv run --project apps/api pytest apps/api/tests/unit/test_durable_memory_queue.py
```

---

## 3. Running Frontend Unit Tests

The frontend suite contains **59 automated tests** in Vitest:
```bash
npm test
```
To run in watch mode:
```bash
npx vitest
```

---

## 4. Running Live Playwright Browser Acceptance

Playwright tests run against the live local product environment:

### Admin Panel V1 Journey
```bash
npx playwright test tests/browser/admin-panel.spec.ts -c playwright.live.config.ts
```
Verifies login, TOTP MFA challenge, dashboard KPIs, user directory, catalog management, knowledge governance, and audit trails.

### Private Memory & Consent Journey
```bash
SHANAYA_MAILPIT_URL="http://127.0.0.1:8025" \
npx playwright test tests/browser/private-memory.synthetic.spec.ts -c playwright.live.config.ts
```
Verifies registration, email token extraction, profile memory consent opt-in, manual CRUD, data export download, and revocation/permanent deletion.

### End-to-End Real Qwen3-14B Chat Journey
```bash
npx playwright test tests/browser/auth-and-chat-journey.spec.ts -c playwright.live.config.ts
```
Verifies full user registration, Mailpit verification, live streaming dialogue from Qwen3-14B with knowledge citations (`[K1]`), and conversation reload persistence.

---

## 5. Automated Pre-Commit Scan

Run before staging or committing any code:
```bash
npm run security:scan
```
Scans all tracked files and fails if any private keys, SaaS tokens, live database URLs, or dump files are detected.
