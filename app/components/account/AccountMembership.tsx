'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import { Check, Coins, CreditCard, Crown, ShieldCheck } from 'lucide-react';
import { useAuth } from '../../../lib/auth-context';
import type { Membership, MembershipPlan, MembershipPlans } from '../../../lib/api/membership-client';
import type { ActiveProvider, CreditSummary } from '../../../lib/api/credits-client';
import { PurchaseReviewModal } from '../PurchaseReviewModal';
import { Modal } from '../Modal';
import { reconcileReturnedOrderFromUrl } from '../../../lib/payments-checkout';

interface ConfiguredSubPlan {
  code: string;
  name: string;
  description: string;
  price_minor: number;
  currency: string;
  billing_period_days: number;
  chat_messages_allowance: number;
  image_requests_allowance: number;
  moments_allowance: number;
  exclusive_content_access: boolean;
  included_collections: string[];
  rollover_enabled: boolean;
  rollover_cap: number;
}

export function AccountMembership() {
  const { transport } = useAuth();
  const [catalog, setCatalog] = useState<MembershipPlans | null>(null);
  const [membership, setMembership] = useState<Membership | null>(null);
  const [configuredPlans, setConfiguredPlans] = useState<ConfiguredSubPlan[]>([]);
  const [creditSummary, setCreditSummary] = useState<CreditSummary | null>(null);
  const [providers, setProviders] = useState<ActiveProvider[]>([]);
  const [checkoutPlan, setCheckoutPlan] = useState<ConfiguredSubPlan | null>(null);
  const [pendingPlan, setPendingPlan] = useState<MembershipPlan | null>(null);
  const [confirmCancel, setConfirmCancel] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const load = async () => {
    setError('');
    try {
      const [plans, current] = await Promise.all([
        transport.request<MembershipPlans>('/membership/plans'),
        transport.request<Membership>('/membership/me'),
      ]);
      setCatalog(plans); setMembership(current);
      const [subPlansRes, creditRes, provRes] = await Promise.allSettled([
        transport.request<{ items: ConfiguredSubPlan[] }>('/credits/subscription-plans'),
        transport.request<CreditSummary>('/credits/summary'),
        transport.request<{ providers: ActiveProvider[] }>('/payments/providers'),
      ]);
      if (subPlansRes.status === 'fulfilled' && Array.isArray(subPlansRes.value?.items)) {
        setConfiguredPlans(subPlansRes.value.items);
      }
      if (creditRes.status === 'fulfilled' && creditRes.value) {
        setCreditSummary(creditRes.value);
      }
      if (provRes.status === 'fulfilled' && Array.isArray(provRes.value?.providers)) {
        setProviders(provRes.value.providers);
      }
    } catch (reason) { setError(reason instanceof Error ? reason.message : 'Membership could not be loaded.'); }
  };
  useEffect(() => {
    void load();
    reconcileReturnedOrderFromUrl(
      (msg) => setNotice(msg),
      () => { void load(); }
    );
  }, [transport]); // eslint-disable-line react-hooks/exhaustive-deps
  const perform = async (path: string, body: object, success: string) => {
    setBusy(true); setError(''); setNotice('');
    try {
      const value = await transport.request<Membership>(path, { method: 'POST', body });
      setMembership(value); setNotice(success); setPendingPlan(null); setConfirmCancel(false);
    } catch (reason) { setError(reason instanceof Error ? reason.message : 'Membership could not be updated.'); }
    finally { setBusy(false); }
  };
  if (!catalog || !membership) {
    if (error) return <p role="alert" className="muted">{error}</p>;
    return (
      <div className="space-y-8" aria-busy="true" aria-label="Loading membership">
        <div className="min-h-[160px] animate-pulse rounded-[24px] border border-[var(--border)] bg-[var(--surface)] p-6 shadow-sm" />
        <div className="grid gap-5 lg:grid-cols-3">
          {[0, 1, 2].map((idx) => (
            <div key={idx} className="min-h-[260px] animate-pulse rounded-[24px] border border-[var(--border)] bg-[var(--surface)] p-6 shadow-sm" />
          ))}
        </div>
      </div>
    );
  }
  const hasLiveProviders = providers.length > 0 && configuredPlans.length > 0;
  const cancel = membership.status === 'active' && membership.recorded_plan !== 'free';
  const formatDate = (value: string) => new Intl.DateTimeFormat('en-IN', { dateStyle: 'medium', timeZone: 'Asia/Kolkata' }).format(new Date(value));
  return <div className="mx-auto max-w-6xl space-y-8 pb-8">
    <div className="mx-auto max-w-2xl text-center">
      <p className="text-[11px] font-medium uppercase tracking-[0.2em] text-[var(--accent)]">The Shanaya Experience</p>
      <h1 className="mt-2 font-serif text-4xl font-semibold text-[var(--text)] sm:text-5xl">Make more moments yours.</h1>
      <p className="mt-3 text-xs text-[var(--muted)] sm:text-sm">Your account plan, period validity, and remaining allowances are tracked securely on the server.</p>
    </div>
    {error && <p role="alert" className="rounded-2xl border border-rose-500/30 bg-rose-500/10 p-4 text-sm text-rose-500 dark:text-rose-200">{error}<button className="ml-3 underline" onClick={() => void load()}>Retry</button></p>}
    {notice && <p role="status" className="rounded-2xl border border-emerald-500/30 bg-emerald-500/10 p-4 text-sm text-emerald-700 dark:text-emerald-200">{notice}</p>}
    <section className="rounded-[26px] border border-[var(--border)] bg-[var(--surface)] space-y-5 p-6 shadow-sm">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <Crown className="text-[var(--accent)]"/>
          <div>
            <h2 className="font-serif text-2xl font-semibold text-[var(--text)] sm:text-3xl">Your account membership</h2>
            <p className="mt-1 text-xs text-[var(--muted)] sm:text-sm">{membership.plan.name} · {membership.status.replaceAll('_', ' ')}{membership.cancel_at_period_end ? ' · cancellation scheduled' : ''}</p>
          </div>
        </div>
        {creditSummary && (
          <Link href="/credits" className="inline-flex items-center gap-2 rounded-full border border-[var(--border)] bg-[var(--raised)] px-4 py-2 text-xs font-medium text-[var(--text)] hover:border-[var(--accent)]">
            <Coins size={14} className="text-[var(--accent)]"/>
            <span>{creditSummary.balance} non-expiring credits · Wallet →</span>
          </Link>
        )}
      </div>
      <div className="grid gap-4 sm:grid-cols-2">
        <Usage label="Photo unlocks" used={membership.usage.photos_used} limit={membership.usage.photos_limit}/>
        <Usage label="Video unlocks" used={membership.usage.videos_used} limit={membership.usage.videos_limit}/>
      </div>
      {creditSummary && creditSummary.subscription.chat_granted > 0 && (
        <div className="grid gap-4 sm:grid-cols-3">
          <Usage label="Subscription chat" used={creditSummary.subscription.chat_granted - creditSummary.subscription.chat_remaining} limit={creditSummary.subscription.chat_granted}/>
          <Usage label="Subscription images" used={creditSummary.subscription.image_granted - creditSummary.subscription.image_remaining} limit={creditSummary.subscription.image_granted}/>
          <Usage label="Subscription moments" used={creditSummary.subscription.moments_granted - creditSummary.subscription.moments_remaining} limit={creditSummary.subscription.moments_granted}/>
        </div>
      )}
      <p className="text-xs text-[var(--muted)]">Current period: {formatDate(membership.current_period_start)} – {formatDate(membership.current_period_end)}.</p>
      {membership.payment_status === 'simulated_failure' && <p role="alert" className="rounded-xl border border-rose-500/30 p-3 text-sm text-[var(--accent)]">Local simulated payment failure. Paid entitlements are paused; retry the local payment simulation or choose a plan.</p>}
      {cancel && <button disabled={busy || membership.cancel_at_period_end} className="rounded-full border border-[var(--border)] bg-[var(--raised)] px-4 py-2 text-xs font-medium text-[var(--text)] hover:border-[var(--accent)] disabled:opacity-50" onClick={() => setConfirmCancel(true)}>{membership.cancel_at_period_end ? 'Cancellation scheduled' : 'Cancel at period end'}</button>}
    </section>
    {hasLiveProviders ? (
      <div className="grid gap-5 lg:grid-cols-3">
        {configuredPlans.map(plan => (
          <article key={plan.code} className={`flex flex-col rounded-[26px] border p-6 shadow-sm ${plan.code === 'premium' ? 'border-[var(--accent)] bg-[var(--raised)]' : 'border-[var(--border)] bg-[var(--surface)]'}`}>
            <div className="flex items-center justify-between">
              <h3 className="font-serif text-2xl font-semibold text-[var(--text)]">{plan.name}</h3>
              {plan.code === 'premium' && <span className="rounded-full border border-[var(--accent)]/40 bg-[var(--accent)]/10 px-3 py-1 text-[10px] font-semibold uppercase text-[var(--accent)]">Popular</span>}
            </div>
            <div className="mt-5 text-[var(--text)]">
              <span className="text-3xl font-bold">{plan.currency} {(plan.price_minor / 100).toFixed(0)}</span>
              <span className="text-xs text-[var(--muted)]"> / {plan.billing_period_days} days</span>
            </div>
            <p className="mt-3 text-xs text-[var(--muted)]">{plan.description}</p>
            <div className="my-5 h-px bg-[var(--border)]"/>
            <div className="flex-1 space-y-2.5 text-xs text-[var(--text)]">
              <div className="flex items-start gap-2.5"><Check size={15} className="shrink-0 text-[var(--accent)]"/>{plan.chat_messages_allowance} chat messages / period</div>
              <div className="flex items-start gap-2.5"><Check size={15} className="shrink-0 text-[var(--accent)]"/>{plan.image_requests_allowance} Image Requests / period</div>
              <div className="flex items-start gap-2.5"><Check size={15} className="shrink-0 text-[var(--accent)]"/>{plan.moments_allowance} Moment unlocks / period</div>
              {plan.exclusive_content_access && <div className="flex items-start gap-2.5"><Check size={15} className="shrink-0 text-[var(--accent)]"/>Full exclusive content access</div>}
              {plan.rollover_enabled && <div className="flex items-start gap-2.5"><Check size={15} className="shrink-0 text-[var(--accent)]"/>Unused allowance rollover (up to {plan.rollover_cap})</div>}
            </div>
            <button
              disabled={busy || (membership.recorded_plan === plan.code && membership.status === 'active' && !membership.cancel_at_period_end)}
              onClick={() => setCheckoutPlan(plan)}
              className="mt-7 w-full rounded-full bg-[var(--accent)] px-4 py-2.5 text-xs font-semibold text-[var(--accent-ink)] transition hover:brightness-110 disabled:opacity-45"
            >
              {membership.recorded_plan === plan.code && membership.status === 'active' ? 'Current plan' : `Review & Subscribe`}
            </button>
          </article>
        ))}
      </div>
    ) : (
      <div className="grid gap-5 lg:grid-cols-3">
        {catalog.plans.map(plan => (
          <article key={plan.code} className={`flex flex-col rounded-[26px] border p-6 shadow-sm ${plan.code === 'premium' ? 'border-[var(--accent)] bg-[var(--raised)]' : 'border-[var(--border)] bg-[var(--surface)]'}`}>
            <div className="flex items-center justify-between">
              <h3 className="font-serif text-2xl font-semibold text-[var(--text)]">{plan.name}</h3>
              {plan.code === 'premium' && <span className="rounded-full border border-[var(--accent)]/40 bg-[var(--accent)]/10 px-3 py-1 text-[10px] font-semibold uppercase text-[var(--accent)]">Popular</span>}
            </div>
            <div className="mt-5 text-[var(--text)]"><span className="text-3xl font-bold">₹{plan.price_inr_example}</span><span className="text-xs text-[var(--muted)]"> / month</span></div>
            <p className="mt-2 text-[11px] text-[var(--muted)]">Illustrative tier preview · no live payment collected</p>
            <div className="my-5 h-px bg-[var(--border)]"/>
            <div className="flex-1 space-y-2.5 text-xs text-[var(--text)]">
              {plan.features.map(feature => <div key={feature} className="flex items-start gap-2.5"><Check size={15} className="shrink-0 text-[var(--accent)]"/>{feature}</div>)}
            </div>
            <button
              disabled={busy || (membership.recorded_plan === plan.code && membership.status === 'active' && !membership.cancel_at_period_end)}
              onClick={() => setPendingPlan(plan)}
              className="mt-7 w-full rounded-full bg-[var(--accent)] px-4 py-2.5 text-xs font-semibold text-[var(--accent-ink)] transition hover:brightness-110 disabled:opacity-45"
            >
              {membership.recorded_plan === plan.code && membership.status === 'active' ? 'Current plan' : `Select ${plan.name}`}
            </button>
          </article>
        ))}
      </div>
    )}
    {catalog.billing_simulator_enabled && <section className="rounded-[24px] border border-[var(--border)] bg-[var(--surface)] space-y-4 p-5"><div className="flex items-center gap-3"><ShieldCheck className="text-[var(--accent)]"/><div><h3 className="font-semibold text-[var(--text)]">Local billing simulator</h3><p className="text-xs text-[var(--muted)]">Test-only controls. No payment processor, card data, or money is involved.</p></div></div><div className="flex flex-wrap gap-3">{membership.status === 'active' && membership.recorded_plan !== 'free' && <button disabled={busy} className="rounded-full border border-[var(--border)] bg-[var(--raised)] px-4 py-2 text-xs text-[var(--text)]" onClick={() => void perform('/membership/simulator/payment-failure', { client_event_id: crypto.randomUUID() }, 'Local payment failure recorded; paid access is paused.')}>Simulate payment failure</button>}{membership.status === 'past_due' && <button disabled={busy} className="rounded-full border border-[var(--border)] bg-[var(--raised)] px-4 py-2 text-xs text-[var(--text)]" onClick={() => void perform('/membership/simulator/payment-success', { client_event_id: crypto.randomUUID() }, 'Local payment simulation recovered; plan access restored.')}>Retry simulated payment</button>}</div></section>}
    <div className="rounded-[24px] border border-[var(--border)] bg-[var(--surface)] p-5 text-xs leading-relaxed text-[var(--muted)]">
      <ShieldCheck className="mb-2 text-[var(--accent)]"/>
      Shanaya is a private digital entertainment and companion experience. Billing cycles, cancellations, and renewals follow our{' '}
      <Link href="/legal/billing-policy" className="text-[var(--accent)] underline">Billing &amp; Subscription Policy</Link> and{' '}
      <Link href="/legal/refund-policy" className="text-[var(--accent)] underline">Refund &amp; Cancellation Policy</Link>.
    </div>
    <PurchaseReviewModal
      open={Boolean(checkoutPlan)}
      orderKind="subscription"
      targetId={checkoutPlan?.code ?? null}
      returnPath="/membership"
      onClose={() => setCheckoutPlan(null)}
      onCompleted={(msg) => {
        setNotice(msg);
        void load();
      }}
    />
    <Modal open={!!pendingPlan} title={`Switch to ${pendingPlan?.name ?? 'plan'}?`} onClose={() => setPendingPlan(null)} className="max-w-md p-7"><div className="space-y-5 pt-5"><h2 className="font-serif text-4xl">Switch to {pendingPlan?.name}?</h2><p className="muted text-sm leading-6">This changes your account through the local billing simulator. No payment is sent or collected. The illustrative price is not a live charge.</p><button disabled={busy} className="btn btn-primary w-full" onClick={() => pendingPlan && void perform('/membership/simulator/switch', { plan_code: pendingPlan.code, client_event_id: crypto.randomUUID() }, `Local simulator switched your account to ${pendingPlan.name}.`)}>Confirm simulated switch</button><button className="btn btn-ghost w-full" onClick={() => setPendingPlan(null)}>Cancel</button></div></Modal>
    <Modal open={confirmCancel} title="Schedule cancellation?" onClose={() => setConfirmCancel(false)} className="max-w-md p-7"><div className="space-y-5 pt-5"><h2 className="font-serif text-4xl">Cancel at period end?</h2><p className="muted text-sm leading-6">The local simulator keeps the current plan until {formatDate(membership.current_period_end)}, then returns the account to Free. No refund or payment action is simulated.</p><button disabled={busy} className="btn btn-primary w-full" onClick={() => void perform('/membership/simulator/cancel', { client_event_id: crypto.randomUUID() }, 'Cancellation scheduled for the end of this local period.')}>Schedule cancellation</button><button className="btn btn-ghost w-full" onClick={() => setConfirmCancel(false)}>Keep plan</button></div></Modal>
  </div>;
}

function Usage({ label, used, limit }: { label: string; used: number; limit: number }) {
  const percent = limit === 0 ? 0 : Math.min(100, used / limit * 100);
  return <div className="rounded-2xl border border-[var(--border)] bg-[var(--raised)] p-4"><div className="flex items-center justify-between text-xs"><span className="text-[var(--text)]">{label}</span><span className="font-medium text-[var(--accent)]">{used} / {limit}</span></div><div className="mt-2.5 h-2 overflow-hidden rounded-full bg-black/10 dark:bg-white/10"><div className="h-full rounded-full bg-[var(--accent)] transition-all" style={{ width: `${percent}%` }}/></div></div>;
}
