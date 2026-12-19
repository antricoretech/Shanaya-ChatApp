'use client';

import { ShieldCheck } from 'lucide-react';
import { useAuth } from '../../lib/auth-context';
import { tiers } from '../../lib/data';
import { MembershipCard } from '../components/MembershipCard';
import { AccountMembership } from '../components/account/AccountMembership';

export default function MembershipPage() {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="space-y-8" aria-busy="true" aria-label="Loading membership plans">
        <div className="mx-auto max-w-2xl space-y-3 text-center">
          <div className="mx-auto h-3 w-28 animate-pulse rounded bg-[var(--raised)]" />
          <div className="mx-auto h-10 w-64 animate-pulse rounded bg-[var(--raised)]" />
          <div className="mx-auto h-4 w-80 animate-pulse rounded bg-[var(--raised)]" />
        </div>
        <div className="grid gap-5 lg:grid-cols-3">
          {[0, 1, 2].map((idx) => (
            <div key={idx} className="min-h-[260px] animate-pulse rounded-[24px] border border-[var(--border)] bg-[var(--surface)] p-6 shadow-sm" />
          ))}
        </div>
      </div>
    );
  }
  if (user) return <AccountMembership/>;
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
    <div className="space-y-8">
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{ __html: JSON.stringify(faqJsonLd).replace(/</g, '\\u003c') }}
      />
      <div className="mx-auto max-w-2xl text-center">
        <p className="text-xs font-medium text-champagne">Shanaya Membership</p>
        <h2 className="mt-2 font-serif text-5xl sm:text-6xl">Make more moments yours.</h2>
        <p className="muted mt-4">Choose the experience that suits you. All prices and quotas below are prototype examples.</p>
      </div>
      <div className="grid gap-5 lg:grid-cols-3">
        {tiers.map(subscription => <MembershipCard key={subscription.name} subscription={subscription}/>)}
      </div>
      <section className="rounded-[24px] border border-[var(--border)] bg-[var(--surface)] overflow-hidden p-5 sm:p-6 shadow-sm">
        <h3 className="font-serif text-2xl text-[var(--text)]">Compare plans at a glance</h3>
        <div className="mt-4 overflow-x-auto">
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
      <div className="rounded-[24px] border border-[var(--border)] bg-[var(--surface)] p-5 text-xs text-[var(--muted)] shadow-sm">
        <ShieldCheck className="mb-2 text-[var(--accent)]"/>Guest demo switches only change this browser. No payment is processed.
      </div>
    </div>
  );
}
