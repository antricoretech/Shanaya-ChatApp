'use client';

import { ShieldCheck } from 'lucide-react';
import { useAuth } from '../../lib/auth-context';
import { tiers } from '../../lib/data';
import { MembershipCard } from '../components/MembershipCard';
import { AccountMembership } from '../components/account/AccountMembership';

export default function MembershipPage() {
  const { user, loading } = useAuth();
  if (loading) return <p role="status" className="muted">Checking account…</p>;
  if (user) return <AccountMembership/>;
  return <div className="space-y-8"><div className="mx-auto max-w-2xl text-center"><p className="text-xs tracking-[.2em] text-champagne">THE SHANAYA EXPERIENCE</p><h2 className="mt-3 font-serif text-5xl sm:text-6xl">Make more moments yours.</h2><p className="muted mt-4">Choose the experience that suits you. All prices and quotas below are prototype examples.</p></div><div className="grid gap-5 lg:grid-cols-3">{tiers.map(subscription => <MembershipCard key={subscription.name} subscription={subscription}/>)}</div><div className="panel p-5 text-sm text-[#c6b7c8]"><ShieldCheck className="mb-2 text-champagne"/>Guest demo switches only change this browser. No payment is processed.</div></div>;
}
