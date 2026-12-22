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

export const POLICY_OPERATOR = 'Antricore Tech Ventures';
export const POLICY_EFFECTIVE_DATE = '2026-12-22';
export const POLICY_VERSION = 'v2.0';

export const LEGAL_POLICIES: LegalPolicyDoc[] = [
  {
    slug: 'terms',
    title: 'Terms and Conditions',
    subtitle: 'Governing access to Shanaya, digital credits, memberships, and interactive digital experiences.',
    effectiveDate: POLICY_EFFECTIVE_DATE,
    version: POLICY_VERSION,
    operator: POLICY_OPERATOR,
    sections: [
      {
        heading: '1. Acceptance & Eligibility',
        paragraphs: [
          'By registering for or accessing Shanaya ("the Platform"), provided by Antricore Tech Ventures ("we", "us", or "Company"), you agree to be bound by these Terms and Conditions and all referenced policies.',
          'You must be at least 18 years of age (or the age of legal majority in your jurisdiction, if higher) to create an account or access age-gated features. By continuing, you represent and warrant that you meet this requirement.',
        ],
      },
      {
        heading: '2. Nature of the Service',
        paragraphs: [
          'Shanaya is a private digital entertainment and interactive lifestyle platform featuring curated Moments, stories, and one-on-one conversations with Shanaya Mehra.',
          'All experiences, replies, and media on the Platform are provided solely for private personal entertainment and carry no real-world advisory, medical, legal, or financial authority.',
        ],
      },
      {
        heading: '3. Accounts, Security & Acceptable Use',
        paragraphs: [
          'You are responsible for safeguarding your login credentials and all activity under your account. Your conversations, saved Moments, and private memories are strictly isolated to your authenticated account.',
          'You agree not to reverse-engineer, scrape, automate, bypass entitlement or rate-limit controls, share account access, or use the Platform for any unlawful, abusive, or non-consensual purpose.',
        ],
      },
      {
        heading: '4. Digital Credits, Memberships & Intellectual Property',
        paragraphs: [
          'Purchased credits are prepaid digital usage units with no cash or monetary value outside the Platform and never expire while your account remains active. Subscription allowances renew or expire in accordance with your selected billing cycle.',
          'All platform software, visual assets, editorial copy, and exclusive Moments remain the exclusive intellectual property of Antricore Tech Ventures and may not be redistributed, resold, or republished without prior written consent.',
        ],
      },
      {
        heading: '5. Limitation of Liability & Governing Law',
        paragraphs: [
          'To the maximum extent permitted by applicable law, Antricore Tech Ventures shall not be liable for indirect, incidental, or consequential damages arising from your use of the Platform. Our aggregate liability for any claim relating to a paid transaction shall not exceed the amount paid by you for that transaction.',
          'These Terms are governed by the laws of India, without regard to conflict-of-law principles. Updates apply prospectively upon publication.',
        ],
      },
    ],
  },
  {
    slug: 'privacy',
    title: 'Privacy Policy',
    subtitle: 'How Shanaya collects, isolates, protects, and lets you control your account data and private memories.',
    effectiveDate: POLICY_EFFECTIVE_DATE,
    version: POLICY_VERSION,
    operator: POLICY_OPERATOR,
    sections: [
      {
        heading: '1. Information We Collect',
        paragraphs: [
          'We collect account registration details (such as your email address, display name, and securely hashed password), session telemetry required for fraud prevention and security, and your in-app preferences.',
          'Conversations, Image Requests, and saved Moments are stored in strictly isolated per-user records and are never shared with other users or published to public feeds.',
        ],
      },
      {
        heading: '2. Optional Private Memory & Consent',
        paragraphs: [
          'Personalized memory features are optional and require your explicit consent. You may inspect, edit, disable, or permanently delete your saved memories at any time from your Profile settings.',
        ],
      },
      {
        heading: '3. Payment & Financial Privacy',
        paragraphs: [
          'Payments are processed exclusively by authorized third-party payment gateways (such as Cashfree, Razorpay, or PayPal when enabled). Shanaya does not collect, process, or store raw card numbers, UPI PINs, or banking credentials on its servers.',
          'We retain only non-sensitive transaction metadata (order reference, gateway transaction ID, amount, currency, and settlement status) for receipts, entitlement fulfillment, and audit compliance.',
        ],
      },
      {
        heading: '4. Data Retention, Security & Your Rights',
        paragraphs: [
          'We apply industry-standard encryption in transit (TLS), encrypted memory storage, HTTP-only session cookies, and CSRF protections. You may request account export, correction, or deletion by contacting our support team.',
        ],
      },
    ],
  },
  {
    slug: 'refund-policy',
    title: 'Refund and Cancellation Policy',
    subtitle: 'Clear rules for digital credit purchases, Moment unlocks, membership cancellations, and failed payments.',
    effectiveDate: POLICY_EFFECTIVE_DATE,
    version: POLICY_VERSION,
    operator: POLICY_OPERATOR,
    sections: [
      {
        heading: '1. Digital Credits & Content Unlocks',
        paragraphs: [
          'Purchased credit packs, content bundles, and unlocked Moments are 100% digital goods fulfilled immediately upon verified payment settlement or credit debit. Once delivered to your account, digital purchases are final and non-refundable except where required by applicable consumer law.',
          'Reopening any previously unlocked Moment or content bundle never incurs a duplicate credit deduction.',
        ],
      },
      {
        heading: '2. Membership Cancellations',
        paragraphs: [
          'You may cancel an active membership at any time from Membership → Billing before the end of your current billing period. Cancellation takes effect at the end of the current period, and your remaining plan benefits stay active until that date.',
        ],
      },
      {
        heading: '3. Failed, Duplicate, or Disputed Charges',
        paragraphs: [
          'If a payment is declined, cancelled, or fails prior to gateway settlement, no credits or plan changes are applied. In the rare event of a verified duplicate debit or unfulfilled settlement, please contact Billing Support with your Transaction ID for prompt reconciliation or gateway-level refund.',
        ],
      },
    ],
  },
  {
    slug: 'digital-delivery',
    title: 'Digital Delivery Policy',
    subtitle: 'How digital credits, membership entitlements, and media unlocks are fulfilled electronically.',
    effectiveDate: POLICY_EFFECTIVE_DATE,
    version: POLICY_VERSION,
    operator: POLICY_OPERATOR,
    sections: [
      {
        heading: '1. Electronic Fulfillment Only',
        paragraphs: [
          'All offerings on Shanaya are 100% digital. No physical merchandise is shipped, and no shipping charges apply.',
          'Credits, membership entitlements, and content unlocks are provisioned directly to your authenticated account immediately upon server-side verification of payment settlement.',
        ],
      },
      {
        heading: '2. Settlement Verification & Delays',
        paragraphs: [
          'If your bank or payment gateway takes additional time to confirm settlement, your order remains in a pending state until confirmation is received. Upon confirmation, entitlements appear automatically in your Credits & Wallet and Membership pages.',
        ],
      },
    ],
  },
  {
    slug: 'billing-policy',
    title: 'Billing and Subscription Policy',
    subtitle: 'Transparent pricing, free allowances, credit rates, and subscription billing cycles.',
    effectiveDate: POLICY_EFFECTIVE_DATE,
    version: POLICY_VERSION,
    operator: POLICY_OPERATOR,
    sections: [
      {
        heading: '1. Transparent Pricing & Allowances',
        paragraphs: [
          'All prices, currencies, applicable taxes, and included allowances are presented clearly on the Purchase Review screen prior to checkout.',
          'New accounts receive a complimentary starter message allowance once per account. Subsequent interactions, Image Requests, and paid Moments use active membership allowances or your non-expiring credit balance.',
        ],
      },
      {
        heading: '2. Non-Completion Protection & Receipts',
        paragraphs: [
          'Failed turns that do not produce a completed response do not consume your free allowance or credits. Every settled transaction generates an auditable receipt with your gateway Transaction ID in Credits & Wallet → Activity → Payments.',
        ],
      },
    ],
  },
  {
    slug: 'community-guidelines',
    title: 'Community and Safety Guidelines',
    subtitle: 'Standards for respectful participation, 18+ eligibility, and platform safety.',
    effectiveDate: POLICY_EFFECTIVE_DATE,
    version: POLICY_VERSION,
    operator: POLICY_OPERATOR,
    sections: [
      {
        heading: '1. Adult Eligibility & Consent',
        paragraphs: [
          'Shanaya is strictly limited to adults aged 18 and older. Optional mature preferences require explicit user opt-in and can be modified or withdrawn at any time in Profile.',
        ],
      },
      {
        heading: '2. Prohibited Conduct',
        paragraphs: [
          'We enforce strict safety boundaries across all conversations and media. Any attempt to request illegal, non-consensual, abusive, harassing, or harmful content—or to abuse referral/promo systems—will result in immediate restriction or termination of access.',
        ],
      },
    ],
  },
  {
    slug: 'cookie-policy',
    title: 'Cookie Policy',
    subtitle: 'Essential authentication, security, and preference storage used by Shanaya.',
    effectiveDate: POLICY_EFFECTIVE_DATE,
    version: POLICY_VERSION,
    operator: POLICY_OPERATOR,
    sections: [
      {
        heading: '1. Essential Session & Security Cookies',
        paragraphs: [
          'Shanaya uses strictly necessary HTTP-only session cookies and anti-CSRF tokens to maintain your authenticated session and protect account actions.',
        ],
      },
      {
        heading: '2. Preference & Interface Storage',
        paragraphs: [
          'Display theme preferences (Noir or Ivory) and interface state may be stored locally in your browser and synchronized with your account preferences when signed in.',
        ],
      },
    ],
  },
  {
    slug: 'support',
    title: 'Contact and Grievance Support',
    subtitle: 'Official channels for billing inquiries, account assistance, and grievance redressal.',
    effectiveDate: POLICY_EFFECTIVE_DATE,
    version: POLICY_VERSION,
    operator: POLICY_OPERATOR,
    sections: [
      {
        heading: '1. Billing & Account Support',
        paragraphs: [
          'For assistance with pending orders, payment receipts, credit reconciliations, or account access, please keep your gateway Transaction ID (available in Credits & Wallet → Activity → Payments) ready and reach out via our official support portal at https://antricore.in.',
        ],
      },
      {
        heading: '2. Grievance Redressal',
        paragraphs: [
          'Formal privacy, content, or billing grievances are reviewed by Antricore Tech Ventures’ designated Grievance Officer in accordance with applicable Indian IT and consumer protection regulations, with initial acknowledgment provided promptly.',
        ],
      },
    ],
  },
  {
    slug: 'about',
    title: 'About Shanaya',
    subtitle: 'A private Modern Romantic Noir world of fashion, Moments, and personal conversations.',
    effectiveDate: POLICY_EFFECTIVE_DATE,
    version: POLICY_VERSION,
    operator: POLICY_OPERATOR,
    sections: [
      {
        heading: '1. The Experience',
        paragraphs: [
          'Shanaya is a private digital entertainment and lifestyle platform brought to you by Antricore Tech Ventures, built around Shanaya Mehra—a South Delhi resort-wear and fashion creative.',
          'Every Moment, Discover story, and conversation is designed for privacy, warmth, and an elevated mobile-first experience.',
        ],
      },
    ],
  },
];

export const LEGAL_POLICY_MAP = Object.fromEntries(LEGAL_POLICIES.map((p) => [p.slug, p]));
