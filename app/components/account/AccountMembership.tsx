'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import { Check, Coins, CreditCard, Crown, ShieldCheck } from 'lucide-react';
import { useAuth } from '../../../lib/auth-context';
import type { Membership, MembershipPlan, MembershipPlans } from '../../../lib/api/membership-client';
import type { ActiveProvider, CheckoutSession, CreditSummary } from '../../../lib/api/credits-client';
import { launchProviderCheckout } from '../../../lib/payments-checkout';
import { Modal } from '../Modal';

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
  const [selectedProvider, setSelectedProvider] = useState<ActiveProvider['provider'] | ''>('');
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
        if (provRes.value.providers.length > 0 && !selectedProvider) {
          setSelectedProvider(provRes.value.providers[0].provider);
        }
      }
    } catch (reason) { setError(reason instanceof Error ? reason.message : 'Membership could not be loaded.'); }
  };
  useEffect(() => { void load(); }, [transport]); // eslint-disable-line react-hooks/exhaustive-deps
  const perform = async (path: string, body: object, success: string) => {
    setBusy(true); setError(''); setNotice('');
    try {
      const value = await transport.request<Membership>(path, { method: 'POST', body });
      setMembership(value); setNotice(success); setPendingPlan(null); setConfirmCancel(false);
    } catch (reason) { setError(reason instanceof Error ? reason.message : 'Membership could not be updated.'); }
    finally { setBusy(false); }
  };
  const startPlanCheckout = async () => {
    if (!checkoutPlan || !selectedProvider) return;
    setBusy(true); setError(''); setNotice('');
    try {
      const session = await transport.request<CheckoutSession>('/payments/checkout', {
        method: 'POST',
        body: {
          provider: selectedProvider,
          order_kind: 'subscription',
          target_id: checkoutPlan.code,
          return_url: `${window.location.origin}/membership`,
          idempotency_key: crypto.randomUUID(),
        },
      });
      setCheckoutPlan(null);
      await launchProviderCheckout(
        session,
        (msg) => setNotice(msg),
        () => void load()
      );
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Subscription checkout could not be started.');
    } finally {
      setBusy(false);
    }
  };
  if (!catalog || !membership) return <p role="status" className="muted">{error || 'Loading membership…'}</p>;
  const hasLiveProviders = providers.length > 0 && configuredPlans.length > 0;
  const cancel = membership.status === 'active' && membership.recorded_plan !== 'free';
  const formatDate = (value: string) => new Intl.DateTimeFormat('en-IN', { dateStyle: 'medium', timeZone: 'Asia/Kolkata' }).format(new Date(value));
  return <div className="space-y-8">
    <div className="mx-auto max-w-2xl text-center"><p className="text-xs tracking-[.2em] text-champagne">THE SHANAYA EXPERIENCE</p><h2 className="mt-3 font-serif text-5xl sm:text-6xl">Make more moments yours.</h2><p className="muted mt-4">Your account plan and media usage are stored on the local server.</p></div>
    {error && <p role="alert" className="panel p-4 text-sm text-blush">{error}<button className="ml-3 underline" onClick={() => void load()}>Retry</button></p>}
    {notice && <p role="status" className="text-sm text-blush">{notice}</p>}
    <section className="panel space-y-5 p-6"><div className="flex flex-wrap items-center justify-between gap-3"><div className="flex items-center gap-3"><Crown className="text-champagne"/><div><h3 className="font-serif text-3xl">Your account membership</h3><p className="muted mt-1 text-sm">{membership.plan.name} · {membership.status.replaceAll('_', ' ')}{membership.cancel_at_period_end ? ' · cancellation scheduled' : ''}</p></div></div>{creditSummary && <Link href="/credits" className="inline-flex items-center gap-2 rounded-full border border-champagne/30 bg-plum/60 px-4 py-2 text-xs font-medium text-champagne hover:border-champagne/60"><Coins size={14}/>{creditSummary.balance} non-expiring credits · Buy packs →</Link>}</div><div className="grid gap-4 sm:grid-cols-2"><Usage label="Photo unlocks" used={membership.usage.photos_used} limit={membership.usage.photos_limit}/><Usage label="Video unlocks" used={membership.usage.videos_used} limit={membership.usage.videos_limit}/></div>{creditSummary && creditSummary.subscription.chat_granted > 0 && <div className="grid gap-4 sm:grid-cols-3"><Usage label="Subscription chat" used={creditSummary.subscription.chat_granted - creditSummary.subscription.chat_remaining} limit={creditSummary.subscription.chat_granted}/><Usage label="Subscription images" used={creditSummary.subscription.image_granted - creditSummary.subscription.image_remaining} limit={creditSummary.subscription.image_granted}/><Usage label="Subscription moments" used={creditSummary.subscription.moments_granted - creditSummary.subscription.moments_remaining} limit={creditSummary.subscription.moments_granted}/></div>}<p className="muted text-xs">Current period: {formatDate(membership.current_period_start)} – {formatDate(membership.current_period_end)}.</p>{membership.payment_status === 'simulated_failure' && <p role="alert" className="rounded-xl border border-rose/30 p-3 text-sm text-blush">Local simulated payment failure. Paid entitlements are paused; retry the local payment simulation or choose a plan.</p>}{cancel && <button disabled={busy || membership.cancel_at_period_end} className="btn btn-outline" onClick={() => setConfirmCancel(true)}>{membership.cancel_at_period_end ? 'Cancellation scheduled' : 'Cancel at period end'}</button>}</section>
    {hasLiveProviders ? (
      <div className="grid gap-5 lg:grid-cols-3">
        {configuredPlans.map(plan => (
          <article key={plan.code} className={`flex flex-col rounded-[26px] border p-6 ${plan.code === 'premium' ? 'border-rose bg-gradient-to-b from-plum to-[#241c2b] shadow-glow' : 'border-white/10 bg-[#231d2a]'}`}>
            <div className="flex items-center justify-between"><h3 className="font-serif text-3xl">{plan.name}</h3>{plan.code === 'premium' && <span className="rounded-full border border-[#76566f] px-3 py-1 text-xs text-blush">POPULAR</span>}</div>
            <div className="mt-5"><span className="text-4xl font-bold">{plan.currency} {(plan.price_minor / 100).toFixed(0)}</span><span className="muted text-sm"> / {plan.billing_period_days} days</span></div>
            <p className="muted mt-3 text-xs">{plan.description}</p>
            <div className="my-6 h-px bg-white/10"/>
            <div className="flex-1 space-y-3 text-sm">
              <div className="flex items-start gap-3"><Check size={17} className="shrink-0 text-rose"/>{plan.chat_messages_allowance} chat messages / period</div>
              <div className="flex items-start gap-3"><Check size={17} className="shrink-0 text-rose"/>{plan.image_requests_allowance} Image Requests / period</div>
              <div className="flex items-start gap-3"><Check size={17} className="shrink-0 text-rose"/>{plan.moments_allowance} Moment unlocks / period</div>
              {plan.exclusive_content_access && <div className="flex items-start gap-3"><Check size={17} className="shrink-0 text-rose"/>Full exclusive content access</div>}
              {plan.rollover_enabled && <div className="flex items-start gap-3"><Check size={17} className="shrink-0 text-rose"/>Unused allowance rollover (up to {plan.rollover_cap})</div>}
            </div>
            <button disabled={busy || (membership.recorded_plan === plan.code && membership.status === 'active' && !membership.cancel_at_period_end)} onClick={() => setCheckoutPlan(plan)} className={`btn mt-8 w-full ${plan.code === 'premium' ? 'btn-primary' : 'btn-outline'}`}>
              {membership.recorded_plan === plan.code && membership.status === 'active' ? 'Current plan' : `Subscribe to ${plan.name}`}
            </button>
          </article>
        ))}
      </div>
    ) : (
      <div className="grid gap-5 lg:grid-cols-3">{catalog.plans.map(plan => <article key={plan.code} className={`flex flex-col rounded-[26px] border p-6 ${plan.code === 'premium' ? 'border-rose bg-gradient-to-b from-plum to-[#241c2b] shadow-glow' : 'border-white/10 bg-[#231d2a]'}`}><div className="flex items-center justify-between"><h3 className="font-serif text-3xl">{plan.name}</h3>{plan.code === 'premium' && <span className="rounded-full border border-[#76566f] px-3 py-1 text-xs text-blush">POPULAR</span>}</div><div className="mt-5"><span className="text-4xl font-bold">₹{plan.price_inr_example}</span><span className="muted text-sm"> / month</span></div><p className="muted mt-3 text-xs">Illustrative price only · no payment is collected</p><div className="my-6 h-px bg-white/10"/><div className="flex-1 space-y-4">{plan.features.map(feature => <div key={feature} className="flex items-start gap-3 text-sm"><Check size={17} className="shrink-0 text-rose"/>{feature}</div>)}</div><button disabled={busy || membership.recorded_plan === plan.code && membership.status === 'active' && !membership.cancel_at_period_end} onClick={() => setPendingPlan(plan)} className={`btn mt-8 w-full ${plan.code === 'premium' ? 'btn-primary' : 'btn-outline'}`}>{membership.recorded_plan === plan.code && membership.status === 'active' ? 'Current plan' : `Select ${plan.name}`}</button></article>)}</div>
    )}
    {catalog.billing_simulator_enabled && <section className="panel space-y-4 p-5"><div className="flex items-center gap-3"><ShieldCheck className="text-champagne"/><div><h3 className="font-semibold">Local billing simulator</h3><p className="muted text-sm">Test-only controls. No payment processor, card data, or money is involved.</p></div></div><div className="flex flex-wrap gap-3">{membership.status === 'active' && membership.recorded_plan !== 'free' && <button disabled={busy} className="btn btn-outline" onClick={() => void perform('/membership/simulator/payment-failure', { client_event_id: crypto.randomUUID() }, 'Local payment failure recorded; paid access is paused.')}>Simulate payment failure</button>}{membership.status === 'past_due' && <button disabled={busy} className="btn btn-outline" onClick={() => void perform('/membership/simulator/payment-success', { client_event_id: crypto.randomUUID() }, 'Local payment simulation recovered; plan access restored.')}>Retry simulated payment</button>}</div></section>}
    <div className="panel p-5 text-sm text-[#c6b7c8]"><ShieldCheck className="mb-2 text-champagne"/>Only the local simulator is available here. INR amounts are the existing illustrative tier values, not a live offer or charge. No payment method is stored. Subscription periods and payment results are simulated locally.</div>
    <Modal open={!!checkoutPlan} title={`Subscribe to ${checkoutPlan?.name ?? 'plan'}`} onClose={() => setCheckoutPlan(null)} className="max-w-md p-7">
      <div className="space-y-4 pt-4">
        <h2 className="font-serif text-3xl">{checkoutPlan?.name}</h2>
        <p className="text-sm text-champagne">{checkoutPlan?.currency} {((checkoutPlan?.price_minor ?? 0) / 100).toFixed(2)} / {checkoutPlan?.billing_period_days} days</p>
        <div className="flex flex-wrap gap-2">
          {providers.map(p => (
            <button key={p.provider} type="button" onClick={() => setSelectedProvider(p.provider)} className={`flex items-center gap-1.5 rounded-xl border px-3 py-2 text-xs capitalize ${selectedProvider === p.provider ? 'border-blush bg-blush/20 text-ivory' : 'border-white/10 bg-[#17131E] text-lavender'}`}>
              <CreditCard size={13}/>{p.provider} ({p.mode})
            </button>
          ))}
        </div>
        <button disabled={busy || !selectedProvider} className="btn btn-primary w-full" onClick={() => void startPlanCheckout()}>
          {busy ? 'Starting Checkout…' : 'Proceed to Pay'}
        </button>
        <button className="btn btn-ghost w-full" onClick={() => setCheckoutPlan(null)}>Cancel</button>
      </div>
    </Modal>
    <Modal open={!!pendingPlan} title={`Switch to ${pendingPlan?.name ?? 'plan'}?`} onClose={() => setPendingPlan(null)} className="max-w-md p-7"><div className="space-y-5 pt-5"><h2 className="font-serif text-4xl">Switch to {pendingPlan?.name}?</h2><p className="muted text-sm leading-6">This changes your account through the local billing simulator. No payment is sent or collected. The illustrative price is not a live charge.</p><button disabled={busy} className="btn btn-primary w-full" onClick={() => pendingPlan && void perform('/membership/simulator/switch', { plan_code: pendingPlan.code, client_event_id: crypto.randomUUID() }, `Local simulator switched your account to ${pendingPlan.name}.`)}>Confirm simulated switch</button><button className="btn btn-ghost w-full" onClick={() => setPendingPlan(null)}>Cancel</button></div></Modal>
    <Modal open={confirmCancel} title="Schedule cancellation?" onClose={() => setConfirmCancel(false)} className="max-w-md p-7"><div className="space-y-5 pt-5"><h2 className="font-serif text-4xl">Cancel at period end?</h2><p className="muted text-sm leading-6">The local simulator keeps the current plan until {formatDate(membership.current_period_end)}, then returns the account to Free. No refund or payment action is simulated.</p><button disabled={busy} className="btn btn-primary w-full" onClick={() => void perform('/membership/simulator/cancel', { client_event_id: crypto.randomUUID() }, 'Cancellation scheduled for the end of this local period.')}>Schedule cancellation</button><button className="btn btn-ghost w-full" onClick={() => setConfirmCancel(false)}>Keep plan</button></div></Modal>
  </div>;
}

function Usage({ label, used, limit }: { label: string; used: number; limit: number }) {
  const percent = limit === 0 ? 0 : Math.min(100, used / limit * 100);
  return <div className="rounded-2xl border border-white/10 bg-charcoal p-4"><div className="flex items-center justify-between text-sm"><span>{label}</span><span className="text-blush">{used} / {limit}</span></div><div className="mt-3 h-2 overflow-hidden rounded-full bg-white/10"><div className="h-full rounded-full bg-rose transition-all" style={{ width: `${percent}%` }}/></div></div>;
}
