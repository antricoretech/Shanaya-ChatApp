'use client';

import { useState } from 'react';
import Link from 'next/link';
import { ArrowRight, Crown, ShieldCheck } from 'lucide-react';
import { useAuth } from '../../lib/auth-context';
import { tiers } from '../../lib/data';
import { MembershipCard } from '../components/MembershipCard';
import { AccountMembership } from '../components/account/AccountMembership';

type GuestTab = 'plans' | 'benefits';

export default function MembershipPage() {
  const { user, loading } = useAuth();
  const [guestTab, setGuestTab] = useState<GuestTab>('plans');

  if (loading) {
    return (
      <div className="mx-auto max-w-5xl space-y-4" aria-busy="true" aria-label="Loading membership plans">
        <div className="min-h-[140px] animate-pulse rounded-[24px] border border-[var(--border)] bg-[var(--surface)] p-5 shadow-sm" />
        <div className="h-10 animate-pulse rounded-full bg-[var(--surface)]" />
        <div className="grid gap-4 lg:grid-cols-3">
          {[0, 1, 2].map((idx) => (
            <div key={idx} className="min-h-[240px] animate-pulse rounded-[22px] border border-[var(--border)] bg-[var(--surface)] p-5 shadow-sm" />
          ))}
        </div>
      </div>
    );
  }
  if (user) return <AccountMembership />;

  const faqJsonLd = {
    '@context': 'https://schema.org',
    '@type': 'FAQPage',
    mainEntity: [
      {
        '@type': 'Question',
        name: 'What is included in Shanaya Free vs. Premium?',
        acceptedAnswer: {
          '@type': 'Answer',
          text: 'Free includes daily conversations and sample Moments. Premium and Premium Plus unlock higher monthly photo and video quotas, scheduled releases, and priority replies.',
        },
      },
      {
        '@type': 'Question',
        name: 'Are my conversations and saved memories private?',
        acceptedAnswer: {
          '@type': 'Answer',
          text: 'Yes. Every user account has isolated conversations and encrypted private memories that you can review or delete at any time in Profile.',
        },
      },
    ],
  };

  return (
    <div className="mx-auto w-full max-w-5xl space-y-4 pb-6">
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{ __html: JSON.stringify(faqJsonLd).replace(/</g, '\\u003c') }}
      />

      {/* Compact Hero Card */}
      <section className="rounded-[24px] border border-[var(--border)] bg-gradient-to-br from-[var(--raised)] to-[var(--surface)] p-5 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="space-y-1">
            <p className="inline-flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-[0.2em] text-[var(--accent)]">
              <Crown size={12} /> Shanaya Membership
            </p>
            <h1 className="font-serif text-2xl font-semibold text-[var(--text)] sm:text-4xl">
              Make more moments yours.
            </h1>
            <p className="text-xs text-[var(--muted)] sm:text-sm">
              Choose the plan that fits your experience with Shanaya.
            </p>
          </div>
          <Link
            href="/sign-in?next=/membership"
            className="inline-flex min-h-[38px] items-center gap-2 rounded-full bg-[var(--accent)] px-4 py-2 text-xs font-semibold text-[var(--accent-ink)]"
          >
            <span>Sign in to subscribe</span>
            <ArrowRight size={14} />
          </Link>
        </div>
      </section>

      {/* Segmented Switcher */}
      <div
        role="tablist"
        aria-label="Membership overview"
        className="grid grid-cols-2 gap-1 rounded-full border border-[var(--border)] bg-[var(--surface)] p-1 shadow-sm"
      >
        {([
          ['plans', 'Plans & Compare'],
          ['benefits', 'Privacy & FAQ'],
        ] as const).map(([key, label]) => (
          <button
            key={key}
            type="button"
            role="tab"
            aria-selected={guestTab === key}
            onClick={() => setGuestTab(key)}
            className={`min-h-[38px] rounded-full px-3 py-1.5 text-xs font-semibold transition ${
              guestTab === key
                ? 'bg-[var(--accent)] text-[var(--accent-ink)] shadow-sm'
                : 'text-[var(--muted)] hover:text-[var(--text)]'
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {guestTab === 'plans' ? (
        <div className="space-y-4">
          <div className="grid gap-4 lg:grid-cols-3">
            {tiers.map((subscription) => (
              <MembershipCard key={subscription.name} subscription={subscription} />
            ))}
          </div>

          <section className="overflow-hidden rounded-[22px] border border-[var(--border)] bg-[var(--surface)] p-4 shadow-sm sm:p-5">
            <h3 className="font-serif text-xl text-[var(--text)]">Compare plans at a glance</h3>
            <div className="mt-3 overflow-x-auto">
              <table className="w-full text-left text-xs sm:text-sm">
                <thead className="border-b border-[var(--border)] text-[var(--muted)]">
                  <tr>
                    <th className="py-2.5 pr-4">Feature</th>
                    <th className="px-4 py-2.5">Free</th>
                    <th className="px-4 py-2.5 text-[var(--accent)]">Premium</th>
                    <th className="pl-4 py-2.5 text-[var(--text)]">Premium Plus</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--border)] text-[var(--text)]">
                  <tr><td className="py-2.5 pr-4">Private Chat</td><td className="px-4 py-2.5">Included</td><td className="px-4 py-2.5">Included</td><td className="pl-4 py-2.5">Priority</td></tr>
                  <tr><td className="py-2.5 pr-4">Monthly Photo Unlocks</td><td className="px-4 py-2.5">Limited</td><td className="px-4 py-2.5">Expanded</td><td className="pl-4 py-2.5">Highest</td></tr>
                  <tr><td className="py-2.5 pr-4">Monthly Video Unlocks</td><td className="px-4 py-2.5">—</td><td className="px-4 py-2.5">Included</td><td className="pl-4 py-2.5">Expanded</td></tr>
                  <tr><td className="py-2.5 pr-4">Personalized Memory</td><td className="px-4 py-2.5">Basic</td><td className="px-4 py-2.5">Full</td><td className="pl-4 py-2.5">Full + Priority</td></tr>
                </tbody>
              </table>
            </div>
          </section>
        </div>
      ) : (
        <div className="space-y-3">
          <div className="rounded-[22px] border border-[var(--border)] bg-[var(--surface)] p-5 text-xs leading-relaxed text-[var(--muted)] shadow-sm">
            <ShieldCheck className="mb-2 text-[var(--accent)]" />
            Sign in to subscribe and unlock full monthly photo and video access across all your devices.
          </div>
          <div className="rounded-[22px] border border-[var(--border)] bg-[var(--surface)] p-5 text-xs leading-relaxed text-[var(--muted)] shadow-sm space-y-2">
            <p className="font-semibold text-[var(--text)]">Are my conversations and saved memories private?</p>
            <p>Yes. Every user account has isolated conversations and encrypted private memories that you can review or delete at any time in Profile.</p>
          </div>
        </div>
      )}
    </div>
  );
}
