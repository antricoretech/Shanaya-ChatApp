'use client';

import { useState } from 'react';
import { Check } from 'lucide-react';
import type { Subscription } from '../../lib/types';
import { useShanaya } from '../../lib/app-context';
import { Modal } from './Modal';

export function MembershipCard({ subscription }: { subscription: Subscription }) {
  const { state, switchPlan, showToast } = useShanaya();
  const [confirm, setConfirm] = useState(false);
  const current = state.plan === subscription.name;
  return <><div className={`flex flex-col rounded-[26px] border p-6 shadow-sm ${subscription.name === 'Premium' ? 'border-[var(--accent)] bg-gradient-to-b from-[var(--accent-soft)] via-[var(--surface)] to-[var(--raised)] shadow-glow' : 'border-[var(--border)] bg-[var(--surface)]'}`}>
    <div className="flex items-center justify-between"><h3 className="font-serif text-3xl text-[var(--text)]">{subscription.name}</h3>{subscription.name === 'Premium' && <span className="rounded-full border border-[var(--accent)]/40 bg-[var(--accent)]/10 px-3 py-1 text-xs font-semibold text-[var(--accent)]">POPULAR</span>}</div><div className="mt-5 text-[var(--text)]"><span className="text-4xl font-bold">₹{subscription.price}</span><span className="muted text-sm"> / month</span></div><p className="muted mt-3 text-xs">Illustrative pricing · taxes and billing not active</p><div className="my-6 h-px bg-[var(--border)]"/><div className="flex-1 space-y-4 text-[var(--text)]">{subscription.features.map(feature => <div key={feature} className="flex items-start gap-3 text-sm"><Check size={17} className="mt-0.5 shrink-0 text-[var(--accent)]"/>{feature}</div>)}</div><button disabled={current} onClick={() => setConfirm(true)} className={`btn mt-8 w-full ${subscription.name === 'Premium' ? 'btn-primary' : 'btn-outline'}`}>{current ? 'Current plan' : `Select ${subscription.name}`}</button>
  </div><Modal open={confirm} title={`Switch to ${subscription.name}?`} onClose={() => setConfirm(false)} className="max-w-md p-7"><div className="space-y-5 pt-5"><h2 className="font-serif text-4xl">Switch to {subscription.name}?</h2><p className="muted text-sm leading-6">This changes your plan in local demo state only. No payment is collected. Existing unlocks remain visible and this prototype does not simulate monthly resets.</p><button className="btn btn-primary w-full" onClick={() => { switchPlan(subscription.name); setConfirm(false); showToast(`Demo membership changed to ${subscription.name}.`); }}>Confirm demo switch</button><button className="btn btn-ghost w-full" onClick={() => setConfirm(false)}>Cancel</button></div></Modal></>;
}
