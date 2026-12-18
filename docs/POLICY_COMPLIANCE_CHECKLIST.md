# Shanaya V2.0 — Owner Policy & Compliance Decision Checklist

**Status:** **Awaiting Owner Sign-Off** (Required before enabling live payments or declaring production readiness)  
**Scope:** Covers `/legal/*`, `/register`, `/credits`, `/membership`, checkout review, and payment-provider onboarding.

---

## 1. Business Entity & Tax Decisions (Owner Input Required)

| Item | Current State in App | Owner Decision / Input Needed | Status |
| --- | --- | --- | --- |
| **Registered Legal Entity Name** | Placeholder / unconfirmed | Provide exact legal entity name (e.g., Private Limited / LLP / Sole Proprietorship) to appear in Terms, Privacy Policy, Refund Policy, and Checkout invoices. | Pending |
| **Registered Business Address** | Placeholder / unconfirmed | Provide official registered street address and jurisdiction. | Pending |
| **GST / Tax Configuration** | No tax rate hardcoded | Confirm whether GST applies, GSTIN (if registered), SAC/HSN code, and whether listed pack/plan prices are tax-inclusive or tax-exclusive. | Pending |
| **Official Customer Support Email & Hours** | Placeholder / unconfirmed | Provide official support email address, response SLA, and support hours. | Pending |
| **Grievance Officer Details (India IT Rules)** | Placeholder / unconfirmed | Provide Grievance Officer name, designation, email, and postal address for `/legal/support`. | Pending |

---

## 2. Commercial, Refund & Subscription Rules

| Item | Current Implementation | Owner Confirmation Needed | Status |
| --- | --- | --- | --- |
| **Refund & Cancellation Rules** | Digital credit packs and unlocked Moments are digital entertainment goods; server-side refund/dispute states (`refunded`, `flagged_review`) are supported. | Approve exact refund eligibility window, non-refundable conditions after credit consumption, and cancellation timelines. | Pending |
| **Subscription Renewal Conditions** | Period-based plans tracked server-side with `active`, `cancelled`, and `expired` states; purchased credits never expire. | Confirm whether staging/live launch uses manual renewal or auto-recurring mandates (Razorpay/Cashfree/PayPal e-mandate approval). | Pending |
| **Policy Effective Dates & Versions** | Consent version tracking (`terms_version`, `privacy_version`, `ai_disclosure_version`) is enforced at registration and preserved per account without retroactive mutation. | Approve initial v2.0 effective date and version strings before publishing to staging/production. | Pending |
| **Fictional AI Companion Disclosure** | Visible in `/legal/about`, `/legal/terms`, `/register`, `/credits` Service Disclosure, and shell footer (`Shanaya · Fictional AI Digital Companion`). | Confirm final wording meets Indian & international consumer-protection and platform guidelines. | Pending |

---

## 3. Payment-Provider & Merchant Approvals

| Provider | Integration State | Sandbox Verified | Live Merchant Approval | Release Blocker |
| --- | --- | --- | --- | --- |
| **Razorpay** | Order creation, server-side quote verification, HMAC webhook signature check, idempotent ledger grant | Yes (local/isolated DB & HMAC tests) | **Pending KYC & AI-companion category approval** | **Yes** |
| **Cashfree** | Order creation, server-side quote verification, webhook verification, idempotent ledger grant | Yes (local/isolated DB tests) | **Pending KYC & merchant approval** | **Yes** |
| **PayPal** | Order creation, webhook reconciliation, idempotent ledger grant | Yes (local/isolated DB tests) | **Pending merchant account approval** | **Yes** |

**Rule:** Live payment credentials must remain disabled in staging and must not be activated in production until all items in Sections 1, 2, and 3 are signed off by the owner and confirmed in writing by each payment provider.
