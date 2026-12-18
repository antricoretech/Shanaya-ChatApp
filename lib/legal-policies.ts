export interface LegalPolicySection {
  heading: string;
  paragraphs: string[];
}

export interface LegalPolicyDoc {
  slug: string;
  title: string;
  subtitle: string;
  effectiveDate: string;
  version: string;
  operator: string;
  ownerApprovalNotice?: string;
  sections: LegalPolicySection[];
}

export const POLICY_OPERATOR = 'Antricore (Shanaya App Operator — Pending Final Legal Entity & Address Sign-Off)';
export const POLICY_EFFECTIVE_DATE = '2026-12-18 (Draft for Owner Approval)';
export const POLICY_VERSION = 'v1.0-draft';

export const LEGAL_POLICIES: LegalPolicyDoc[] = [
  {
    slug: 'terms',
    title: 'Terms and Conditions',
    subtitle: 'Governing access to Shanaya App, digital credits, memberships, and interactive content.',
    effectiveDate: POLICY_EFFECTIVE_DATE,
    version: POLICY_VERSION,
    operator: POLICY_OPERATOR,
    ownerApprovalNotice: 'Pending final registered legal entity name, jurisdiction, and grievance contact details from owner before live launch.',
    sections: [
      {
        heading: '1. Nature of the Service',
        paragraphs: [
          'Shanaya is a private digital entertainment and companion platform. Conversations, replies, moods, and visual Moments are interactive digital experiences provided within the platform rather than personal real-world services.',
          'You must be at least 18 years old to register or use age-gated features on Shanaya App.',
        ],
      },
      {
        heading: '2. Accounts and Acceptable Use',
        paragraphs: [
          'Your conversations, saved Moments, and private memories are isolated to your authenticated account. You are responsible for maintaining the confidentiality of your credentials.',
          'You agree not to attempt unauthorized access, bypass entitlement checks, or misuse platform generation and messaging features.',
        ],
      },
      {
        heading: '3. Credits, Memberships & Modifications',
        paragraphs: [
          'Purchased credits do not expire and remain attached to your account. Subscription allowances and access follow the active plan terms configured at purchase.',
          'Updated terms apply prospectively and never retroactively mark existing users as having accepted revised versions.',
        ],
      },
    ],
  },
  {
    slug: 'privacy',
    title: 'Privacy Policy',
    subtitle: 'How Shanaya App handles account identity, private conversations, and optional memory.',
    effectiveDate: POLICY_EFFECTIVE_DATE,
    version: POLICY_VERSION,
    operator: POLICY_OPERATOR,
    ownerApprovalNotice: 'Pending final Data Protection / Grievance Officer contact email and retention schedule sign-off.',
    sections: [
      {
        heading: '1. Account & Conversation Isolation',
        paragraphs: [
          'We store your account email, display name, hashed password, preferences, and conversation history in isolated per-user records.',
          'Private conversations and user-generated chat photos are never shared with other users or published to public Discover or Moments collections.',
        ],
      },
      {
        heading: '2. Optional Private Memory',
        paragraphs: [
          'Personalized memory features require your explicit consent. You can inspect, disable, or delete saved memories at any time from your Profile settings.',
        ],
      },
      {
        heading: '3. Payment Information',
        paragraphs: [
          'Card, UPI, or wallet credentials are processed directly by authorized third-party payment providers (such as Razorpay, Cashfree, or PayPal when enabled). Shanaya App does not store raw card numbers or provider secrets in client browsers.',
        ],
      },
    ],
  },
  {
    slug: 'refund-policy',
    title: 'Refund and Cancellation Policy',
    subtitle: 'Rules for digital credit packs, content unlocks, membership cancellations, and failed payments.',
    effectiveDate: POLICY_EFFECTIVE_DATE,
    version: POLICY_VERSION,
    operator: POLICY_OPERATOR,
    ownerApprovalNotice: 'Pending owner-approved statutory refund window and payment-provider settlement SLA before enabling live payments.',
    sections: [
      {
        heading: '1. Digital Credits & Content Unlocks',
        paragraphs: [
          'Purchased credit packs and permanently unlocked Moments are digital goods delivered immediately upon verified payment or credit debit and are generally non-refundable once delivered, except where required by applicable law.',
          'Reopening an already-unlocked Moment never incurs a duplicate credit charge.',
        ],
      },
      {
        heading: '2. Membership Cancellations',
        paragraphs: [
          'You may schedule cancellation of an active membership before the end of your current billing period. Your existing period benefits remain active until the period end date.',
        ],
      },
      {
        heading: '3. Failed, Duplicate, or Disputed Transactions',
        paragraphs: [
          'If a payment fails or is cancelled before provider confirmation, no credits are granted. Duplicate or erroneous charges are investigated and reconciled through auditable ledger adjustments.',
        ],
      },
    ],
  },
  {
    slug: 'digital-delivery',
    title: 'Digital Delivery Policy',
    subtitle: 'How digital credits, memberships, and media unlocks are fulfilled.',
    effectiveDate: POLICY_EFFECTIVE_DATE,
    version: POLICY_VERSION,
    operator: POLICY_OPERATOR,
    sections: [
      {
        heading: '1. Instant Server-Verified Fulfillment',
        paragraphs: [
          'All products on Shanaya App are 100% digital. No physical goods are shipped.',
          'Credits and membership entitlements are credited to your account only after server-side verification of a confirmed payment provider webhook or order settlement.',
        ],
      },
      {
        heading: '2. Delayed Confirmations',
        paragraphs: [
          'If a payment provider confirmation is delayed, your order remains in pending state until verified. Once confirmed, credits or membership benefits appear automatically in your Wallet and Membership pages.',
        ],
      },
    ],
  },
  {
    slug: 'billing-policy',
    title: 'Billing and Subscription Policy',
    subtitle: 'Transparent pricing, allowances, free message limits, and billing cycle rules.',
    effectiveDate: POLICY_EFFECTIVE_DATE,
    version: POLICY_VERSION,
    operator: POLICY_OPERATOR,
    sections: [
      {
        heading: '1. Free Allowance & Credit Rates',
        paragraphs: [
          'New accounts receive 15 free completed chat messages once per account. Subsequent messages, Image Requests, and paid Moments use active subscription allowances or purchased credits at the rates displayed before submission.',
          'Failed turns that do not produce a completed reply do not consume your free allowance or credits.',
        ],
      },
      {
        heading: '2. Subscription Periods',
        paragraphs: [
          'Configured subscription plans specify their price, currency, billing period, and included allowances on the Purchase Review screen prior to checkout.',
        ],
      },
    ],
  },
  {
    slug: 'community-guidelines',
    title: 'Community and Safety Guidelines',
    subtitle: 'Respectful use, 18+ consent boundaries, and content safety standards.',
    effectiveDate: POLICY_EFFECTIVE_DATE,
    version: POLICY_VERSION,
    operator: POLICY_OPERATOR,
    sections: [
      {
        heading: '1. Age & Consent Requirements',
        paragraphs: [
          'Shanaya App is intended strictly for adults (18+). Optional Adult Intimacy mode requires explicit opt-in consent and can be withdrawn at any time in Profile.',
        ],
      },
      {
        heading: '2. Safety Boundaries',
        paragraphs: [
          'We enforce content safety boundaries across conversations and media. Attempts to generate illegal, non-consensual, or abusive content are blocked.',
        ],
      },
    ],
  },
  {
    slug: 'cookie-policy',
    title: 'Cookie Policy',
    subtitle: 'Essential session, security, and preference cookies used by Shanaya App.',
    effectiveDate: POLICY_EFFECTIVE_DATE,
    version: POLICY_VERSION,
    operator: POLICY_OPERATOR,
    sections: [
      {
        heading: '1. Essential Session & Security Cookies',
        paragraphs: [
          'Shanaya App uses HTTP-only session cookies and CSRF tokens strictly to authenticate your account and protect state-changing actions.',
        ],
      },
      {
        heading: '2. Appearance & Functional Storage',
        paragraphs: [
          'Theme preference (Atelier or Rose Midnight) and UI scroll position may be stored locally in your browser and synced to your account when signed in.',
        ],
      },
    ],
  },
  {
    slug: 'support',
    title: 'Contact and Grievance Support',
    subtitle: 'How to reach the Shanaya App team for account, billing, or safety assistance.',
    effectiveDate: POLICY_EFFECTIVE_DATE,
    version: POLICY_VERSION,
    operator: POLICY_OPERATOR,
    ownerApprovalNotice: 'Official support email, registered business address, and Grievance Officer contact details must be finalized by the owner before production launch.',
    sections: [
      {
        heading: '1. Account & Billing Assistance',
        paragraphs: [
          'If you experience a pending payment, missing credit grant, or unexpected charge, please keep your Order ID from Wallet -> Payments ready when contacting support.',
        ],
      },
      {
        heading: '2. Grievance Redressal',
        paragraphs: [
          'Grievance Officer contact channel and response SLA are pending final owner configuration prior to live payment activation.',
        ],
      },
    ],
  },
  {
    slug: 'about',
    title: 'About Shanaya',
    subtitle: 'The Modern Romantic Noir private companion experience.',
    effectiveDate: POLICY_EFFECTIVE_DATE,
    version: POLICY_VERSION,
    operator: POLICY_OPERATOR,
    sections: [
      {
        heading: '1. Meet Shanaya Mehra',
        paragraphs: [
          'Shanaya Mehra is the central character of Shanaya’s private digital world — a South Delhi swimwear and resort-wear creative with a modern romantic noir aesthetic.',
          'All conversations, stories, and visual Moments are interactive digital entertainment experiences curated for your private space.',
        ],
      },
    ],
  },
];

export const LEGAL_POLICY_MAP = Object.fromEntries(LEGAL_POLICIES.map((p) => [p.slug, p]));
