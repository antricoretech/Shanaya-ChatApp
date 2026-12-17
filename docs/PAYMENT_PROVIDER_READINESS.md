# Shanaya App — Payment-Provider & Compliance Readiness Checklist

**Status:** Pre-Production / Sandbox Only (Live payments MUST NOT be enabled until every item below is signed off)  
**Branch:** `feature/shanaya-v2`  
**Last Updated:** 2026-12-18

---

## 1. Service Classification & Content Categories
- **Service Classification:** Digital entertainment — fictional AI companion persona (`Shanaya Mehra`), automated text conversations, AI Image Requests, and curated digital photo/video collections (`Moments`).
- **Content Categories:**
  - Standard romantic/lifestyle AI chat and editorial fashion/resort photography.
  - Optional 18+ Adult Intimacy conversation mode (requires explicit per-user opt-in consent, non-graphic safety boundaries).
- **Important Compliance Note:** Several Indian and international payment aggregators restrict or require explicit underwriting for AI companion and 18+ entertainment categories. **Technical integration with Razorpay, Cashfree, or PayPal is NOT evidence of merchant approval.**

## 2. Business & Merchant Identity (Pending Owner Input)
| Item | Status | Notes |
| --- | --- | --- |
| Registered Legal Entity Name | **Pending Owner Approval** | Must match bank account & merchant KYC. |
| Registered Business Address | **Pending Owner Approval** | Required for Terms, Invoices, and Grievance Officer disclosure. |
| GSTIN / Tax Registration (if applicable) | **Pending Owner Approval** | Needed before configuring `tax_amount_minor` in `/payments/quote`. |
| Official Support & Grievance Email | **Pending Owner Approval** | Required on `/legal/support`, `/legal/privacy`, and `/legal/refund-policy`. |
| Grievance Officer Name & SLA | **Pending Owner Approval** | Required under Indian IT Rules & payment aggregator guidelines. |

## 3. Applicable Public Policies (Implemented Drafts in `app/legal/`)
All 9 public responsive HTML routes are live in draft form (`v1.0-draft`, `2026-12-18`):
- `/legal/terms` — Terms and Conditions (includes fictional AI & 18+ disclosure)
- `/legal/privacy` — Privacy Policy
- `/legal/refund-policy` — Refund and Cancellation Policy
- `/legal/digital-delivery` — Digital Delivery Policy
- `/legal/billing-policy` — Billing and Subscription Policy
- `/legal/community-guidelines` — Community and Safety Guidelines
- `/legal/cookie-policy` — Cookie Policy
- `/legal/support` — Contact and Grievance Support
- `/legal/about` — About Shanaya

**Action Required:** Owner must review and approve legal entity, address, contact channels, and statutory refund timelines before changing version from `v1.0-draft` to `v1.0`.

## 4. Payment-Provider Eligibility & Technical Readiness
| Provider | Adapter & Webhook | Encryption & Secrets | Sandbox Verification | Merchant Underwriting |
| --- | --- | --- | --- | --- |
| **Razorpay** | Implemented (`payments/providers`) | Encrypted server-side; masked in Admin | Required before live toggle | **Pending Provider Approval** |
| **Cashfree** | Implemented (`payments/providers`) | Encrypted server-side; masked in Admin | Required before live toggle | **Pending Provider Approval** |
| **PayPal** | Implemented (`payments/providers`) | Encrypted server-side; masked in Admin | Required before live toggle | **Pending Provider Approval** |

## 5. Live Activation Gate (Mandatory Before Enabling `mode="live"`)
1. Confirm official merchant agreement & category approval in writing from each target payment provider.
2. Finalize and publish owner-approved legal entity, physical address, grievance officer, and refund SLA in `lib/legal-policies.ts`.
3. Configure encrypted live merchant keys and webhook signing secrets in server environment / Admin Payments (never committed to Git).
4. Complete end-to-end sandbox verification for checkout, signed webhook delivery, idempotent retries, refund/dispute handling, and out-of-order webhooks.
5. Obtain explicit owner sign-off to switch each provider from `test` to `live`.
