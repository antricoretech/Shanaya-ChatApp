'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import { ChevronRight, Coins, Crown, ShieldCheck } from 'lucide-react';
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

interface PaymentOrderItem {
  id: string;
  provider: string;
  order_kind: string;
  target_id: string;
  amount_minor: number;
  currency: string;
  status: string;
  created_at: string;
}

type MembershipTab = 'plans' | 'compare' | 'billing';

export function AccountMembership() {
  const { transport } = useAuth();
  const [catalog, setCatalog] = useState<MembershipPlans | null>(null);
  const [membership, setMembership] = useState<Membership | null>(null);
  const [configuredPlans, setConfiguredPlans] = useState<ConfiguredSubPlan[]>([]);
  const [creditSummary, setCreditSummary] = useState<CreditSummary | null>(null);
  const [providers, setProviders] = useState<ActiveProvider[]>([]);
  const [orders, setOrders] = useState<PaymentOrderItem[]>([]);
  const [activeTab, setActiveTab] = useState<MembershipTab>('plans');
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
      setCatalog(plans);
      setMembership(current);
      const [subPlansRes, creditRes, provRes, ordersRes] = await Promise.allSettled([
        transport.request<{ items: ConfiguredSubPlan[] }>('/credits/subscription-plans'),
        transport.request<CreditSummary>('/credits/summary'),
        transport.request<{ providers: ActiveProvider[] }>('/payments/providers'),
        transport.request<{ items: PaymentOrderItem[] }>('/payments/orders'),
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
      if (ordersRes.status === 'fulfilled' && Array.isArray(ordersRes.value?.items)) {
        setOrders(ordersRes.value.items);
      }
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Membership could not be loaded.');
    }
  };

  useEffect(() => {
    void load();
    reconcileReturnedOrderFromUrl(
      (msg) => setNotice(msg),
      () => { void load(); }
    );
  }, [transport]); // eslint-disable-line react-hooks/exhaustive-deps

  const perform = async (path: string, body: object, success: string) => {
    setBusy(true);
    setError('');
    setNotice('');
    try {
      const value = await transport.request<Membership>(path, { method: 'POST', body });
      setMembership(value);
      setNotice(success);
      setPendingPlan(null);
      setConfirmCancel(false);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Membership could not be updated.');
    } finally {
      setBusy(false);
    }
  };

  if (!catalog || !membership) {
    if (error) return <p role="alert" className="muted">{error}</p>;
    return (
      <div className="mx-auto max-w-5xl space-y-3.5" aria-busy="true" aria-label="Loading membership">
        <div className="min-h-[148px] animate-pulse rounded-[22px] border border-[var(--border)] bg-[var(--surface)] p-4 shadow-sm" />
        <div className="h-9 animate-pulse rounded-full bg-[var(--surface)]" />
        <div className="space-y-3 lg:grid lg:grid-cols-3 lg:gap-4 lg:space-y-0">
          {[0, 1, 2].map((idx) => (
            <div key={idx} className="min-h-[130px] animate-pulse rounded-[20px] border border-[var(--border)] bg-[var(--surface)] p-4 shadow-sm" />
          ))}
        </div>
      </div>
    );
  }

  const hasLiveProviders = providers.length > 0 && configuredPlans.length > 0;
  const cancel = membership.status === 'active' && membership.recorded_plan !== 'free';
  const formatDate = (value: string) =>
    new Intl.DateTimeFormat('en-IN', { dateStyle: 'medium', timeZone: 'Asia/Kolkata' }).format(new Date(value));
  const photosLeft = Math.max(0, membership.usage.photos_limit - membership.usage.photos_used);
  const videosLeft = Math.max(0, membership.usage.videos_limit - membership.usage.videos_used);

  return (
    <div className="mx-auto w-full max-w-5xl space-y-3.5 pb-6">
      {/* Desktop-only Header (mobile uses the native top bar) */}
      <div className="hidden flex-wrap items-center justify-between gap-2.5 sm:flex">
        <div className="min-w-0">
          <p className="text-[10px] font-semibold uppercase tracking-[0.2em] text-[var(--accent)]">
            The Shanaya Experience
          </p>
          <h1 className="font-serif text-2xl font-semibold text-[var(--text)] sm:text-3xl">
            Membership
          </h1>
        </div>
        {creditSummary && (
          <Link
            href="/credits"
            className="inline-flex min-h-[34px] items-center gap-1.5 rounded-full border border-[var(--border)] bg-[var(--surface)] px-3.5 py-1.5 text-xs font-medium text-[var(--text)] transition hover:border-[var(--accent)]"
          >
            <Coins size={13} className="text-[var(--accent)]" />
            <span>{creditSummary.balance} cr · Wallet →</span>
          </Link>
        )}
      </div>

      {error && (
        <p role="alert" className="rounded-2xl border border-rose-500/30 bg-rose-500/10 p-3.5 text-xs text-rose-500 dark:text-rose-200">
          {error}
          <button className="ml-3 underline" onClick={() => void load()}>Retry</button>
        </p>
      )}
      {notice && (
        <p role="status" className="rounded-2xl border border-emerald-500/30 bg-emerald-500/10 p-3.5 text-xs text-emerald-400">
          {notice}
        </p>
      )}

      {/* Option 1 Compact Membership Hero Card */}
      <section className="rounded-[22px] border border-[var(--border)] bg-gradient-to-br from-[var(--raised)] to-[var(--surface)] p-4 shadow-sm">
        <div className="flex items-start justify-between gap-2">
          <div>
            <p className="text-[10px] font-semibold uppercase tracking-[0.16em] text-[var(--muted)]">
              Current Membership
            </p>
            <h2 className="mt-0.5 font-serif text-2xl font-bold leading-tight text-[var(--text)] sm:text-3xl">
              {membership.plan.name}
            </h2>
            <p className="sr-only">
              {membership.plan.name} · {membership.status.replaceAll('_', ' ')}
              {membership.cancel_at_period_end ? ' · cancellation scheduled' : ''}
            </p>
          </div>

          <span className="inline-flex shrink-0 items-center gap-1.5 rounded-full border border-emerald-500/35 bg-emerald-500/10 px-2.5 py-1 text-[11px] font-medium text-emerald-400 capitalize">
            <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
            {membership.status.replaceAll('_', ' ')}
          </span>
        </div>

        {/* Single-row compact allowance pills */}
        <div className="mt-2.5 flex flex-wrap gap-1.5">
          <span className="rounded-full border border-[var(--border)] bg-[var(--surface)]/75 px-2.5 py-0.5 text-[11px] text-[var(--text)]">
            {photosLeft} Photos Left
          </span>
          <span className="rounded-full border border-[var(--border)] bg-[var(--surface)]/75 px-2.5 py-0.5 text-[11px] text-[var(--text)]">
            {videosLeft} Videos Left
          </span>
          {creditSummary && creditSummary.subscription.chat_granted > 0 && (
            <span className="rounded-full border border-[var(--border)] bg-[var(--surface)]/75 px-2.5 py-0.5 text-[11px] text-[var(--text)]">
              {creditSummary.subscription.chat_remaining} Chat Left
            </span>
          )}
          <span className="rounded-full border border-[var(--border)] bg-[var(--surface)]/75 px-2.5 py-0.5 text-[11px] text-[var(--muted)]">
            Renews {formatDate(membership.current_period_end)}
          </span>
        </div>

        {membership.payment_status === 'simulated_failure' && (
          <p role="alert" className="mt-2.5 rounded-xl border border-rose-500/30 p-2 text-xs text-[var(--accent)]">
            Local simulated payment failure. Paid entitlements are paused; retry the local payment simulation or choose a plan.
          </p>
        )}

        {/* 2 Equal Side-by-Side Action Buttons */}
        <div className="mt-3 grid grid-cols-2 gap-2">
          <button
            type="button"
            onClick={() => setActiveTab('plans')}
            className="inline-flex min-h-[36px] items-center justify-center gap-1.5 rounded-full bg-[var(--accent)] px-3 py-1.5 text-xs font-semibold text-[var(--accent-ink)] transition hover:brightness-110"
          >
            <Crown size={12} />
            <span>Explore Plans</span>
          </button>
          <button
            type="button"
            onClick={() => setActiveTab('billing')}
            className="inline-flex min-h-[36px] items-center justify-center rounded-full border border-[var(--border)] bg-[var(--surface)] px-3 py-1.5 text-xs font-medium text-[var(--text)] transition hover:border-[var(--accent)]"
          >
            Manage Billing
          </button>
        </div>
      </section>

      {/* Option 1 Segmented Tab Switcher */}
      <div
        role="tablist"
        aria-label="Membership sections"
        className="grid grid-cols-3 gap-1 rounded-full border border-[var(--border)] bg-[var(--surface)] p-1 shadow-sm"
      >
        {([
          ['plans', 'Plans'],
          ['compare', 'Compare'],
          ['billing', 'Billing'],
        ] as const).map(([key, label]) => (
          <button
            key={key}
            type="button"
            role="tab"
            aria-selected={activeTab === key}
            onClick={() => setActiveTab(key)}
            className={`min-h-[34px] rounded-full px-2 py-1 text-xs font-semibold transition ${
              activeTab === key
                ? 'bg-[var(--accent)] text-[var(--accent-ink)] shadow-sm'
                : 'text-[var(--muted)] hover:text-[var(--text)]'
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {/* TAB 1: PLANS (Compact Option 1 Cards) */}
      {activeTab === 'plans' && (
        <div className="space-y-3">
          <div className="space-y-2.5 lg:grid lg:grid-cols-3 lg:gap-3.5 lg:space-y-0">
            {hasLiveProviders
              ? configuredPlans.map((plan) => {
                  const isCurrent =
                    membership.recorded_plan === plan.code &&
                    membership.status === 'active' &&
                    !membership.cancel_at_period_end;
                  const isPopular = plan.code === 'premium';
                  return (
                    <article
                      key={plan.code}
                      className={`flex flex-col justify-between gap-2.5 rounded-[20px] border p-4 shadow-sm ${
                        isPopular
                          ? 'border-[#D5AE78]/65 bg-[var(--raised)]'
                          : 'border-[var(--border)] bg-[var(--surface)]'
                      }`}
                    >
                      <div>
                        <div className="flex items-center justify-between gap-2">
                          <h3 className="font-serif text-lg font-semibold text-[var(--text)]">{plan.name}</h3>
                          {isCurrent ? (
                            <span className="rounded-full border border-[var(--border)] bg-[var(--raised)] px-2.5 py-0.5 text-[10px] font-medium text-[var(--muted)]">
                              Current
                            </span>
                          ) : isPopular ? (
                            <span className="rounded-full bg-[#D5AE78] px-2.5 py-0.5 text-[10px] font-bold text-[#17131E]">
                              Popular
                            </span>
                          ) : null}
                        </div>

                        <div className="mt-1 flex items-baseline gap-1 text-[var(--text)]">
                          <span className="text-xl font-bold">
                            {plan.currency === 'INR' ? '₹' : `${plan.currency} `}
                            {(plan.price_minor / 100).toFixed(0)}
                          </span>
                          <span className="text-xs text-[var(--muted)]">/ {plan.billing_period_days}d</span>
                        </div>

                        <p className="mt-1.5 text-xs text-[var(--muted)]">
                          {plan.chat_messages_allowance} chat · {plan.image_requests_allowance} images · {plan.moments_allowance} moments
                          {plan.exclusive_content_access ? ' · Priority' : ''}
                        </p>
                      </div>

                      <button
                        disabled={busy || isCurrent}
                        onClick={() => setCheckoutPlan(plan)}
                        className={`min-h-[36px] w-full rounded-full px-4 py-1.5 text-xs font-semibold transition ${
                          isCurrent
                            ? 'border border-[var(--border)] bg-[var(--raised)] text-[var(--muted)] opacity-70'
                            : 'bg-[var(--accent)] text-[var(--accent-ink)] hover:brightness-110'
                        }`}
                      >
                        {isCurrent ? 'Current plan' : 'Upgrade Now'}
                      </button>
                    </article>
                  );
                })
              : catalog.plans.map((plan) => {
                  const isCurrent =
                    membership.recorded_plan === plan.code &&
                    membership.status === 'active' &&
                    !membership.cancel_at_period_end;
                  const isPopular = plan.code === 'premium';
                  return (
                    <article
                      key={plan.code}
                      className={`flex flex-col justify-between gap-2.5 rounded-[20px] border p-4 shadow-sm ${
                        isPopular
                          ? 'border-[#D5AE78]/65 bg-[var(--raised)]'
                          : 'border-[var(--border)] bg-[var(--surface)]'
                      }`}
                    >
                      <div>
                        <div className="flex items-center justify-between gap-2">
                          <h3 className="font-serif text-lg font-semibold text-[var(--text)]">{plan.name}</h3>
                          {isCurrent ? (
                            <span className="rounded-full border border-[var(--border)] bg-[var(--raised)] px-2.5 py-0.5 text-[10px] font-medium text-[var(--muted)]">
                              Current
                            </span>
                          ) : isPopular ? (
                            <span className="rounded-full bg-[#D5AE78] px-2.5 py-0.5 text-[10px] font-bold text-[#17131E]">
                              Popular
                            </span>
                          ) : null}
                        </div>

                        <div className="mt-1 flex items-baseline gap-1 text-[var(--text)]">
                          <span className="text-xl font-bold">₹{plan.price_inr_example}</span>
                          <span className="text-xs text-[var(--muted)]">/ mo</span>
                        </div>

                        <p className="mt-1.5 text-xs text-[var(--muted)]">
                          {plan.photo_unlocks_per_period} photos · {plan.video_unlocks_per_period} videos ·{' '}
                          {plan.features.slice(0, 2).join(' · ')}
                        </p>
                      </div>

                      <button
                        disabled={busy || isCurrent}
                        onClick={() => setPendingPlan(plan)}
                        className={`min-h-[36px] w-full rounded-full px-4 py-1.5 text-xs font-semibold transition ${
                          isCurrent
                            ? 'border border-[var(--border)] bg-[var(--raised)] text-[var(--muted)] opacity-70'
                            : 'bg-[var(--accent)] text-[var(--accent-ink)] hover:brightness-110'
                        }`}
                      >
                        {isCurrent ? 'Current plan' : `Select ${plan.name}`}
                      </button>
                    </article>
                  );
                })}
          </div>

          <button
            type="button"
            onClick={() => setActiveTab('billing')}
            className="flex w-full items-center justify-center gap-1 py-1 text-xs text-[var(--muted)] transition hover:text-[var(--text)]"
          >
            <span>Billing &amp; Cancellation Policy</span>
            <ChevronRight size={13} />
          </button>
        </div>
      )}

      {/* TAB 2: COMPARE (Zero-overflow stacked feature cards) */}
      {activeTab === 'compare' && (
        <section className="space-y-3 rounded-[20px] border border-[var(--border)] bg-[var(--surface)] p-4 shadow-sm sm:p-5">
          <div className="flex items-center justify-between gap-2">
            <h3 className="font-serif text-lg font-semibold text-[var(--text)]">Compare plans at a glance</h3>
            <button
              type="button"
              onClick={() => setActiveTab('plans')}
              className="text-xs font-medium text-[var(--accent)] hover:underline"
            >
              View Plans ›
            </button>
          </div>

          {hasLiveProviders ? (
            <div className="space-y-2.5">
              {[
                {
                  label: 'Price',
                  values: configuredPlans.map((p) => ({
                    code: p.code,
                    name: p.name,
                    val: `${p.currency === 'INR' ? '₹' : `${p.currency} `}${(p.price_minor / 100).toFixed(0)}`,
                  })),
                },
                {
                  label: 'Chat Messages / period',
                  values: configuredPlans.map((p) => ({
                    code: p.code,
                    name: p.name,
                    val: String(p.chat_messages_allowance),
                  })),
                },
                {
                  label: 'Image Requests / period',
                  values: configuredPlans.map((p) => ({
                    code: p.code,
                    name: p.name,
                    val: String(p.image_requests_allowance),
                  })),
                },
                {
                  label: 'Moment Unlocks / period',
                  values: configuredPlans.map((p) => ({
                    code: p.code,
                    name: p.name,
                    val: String(p.moments_allowance),
                  })),
                },
                {
                  label: 'Exclusive Content Access',
                  values: configuredPlans.map((p) => ({
                    code: p.code,
                    name: p.name,
                    val: p.exclusive_content_access ? 'Included' : '—',
                  })),
                },
              ].map((row) => (
                <div
                  key={row.label}
                  className="rounded-2xl border border-[var(--border)] bg-[var(--raised)]/60 p-3 space-y-2"
                >
                  <p className="text-xs font-medium text-[var(--muted)]">{row.label}</p>
                  <div
                    className="grid gap-2"
                    style={{ gridTemplateColumns: `repeat(${Math.max(1, row.values.length)}, minmax(0, 1fr))` }}
                  >
                    {row.values.map((item) => {
                      const isPopular = item.code === 'premium';
                      return (
                        <div
                          key={item.code}
                          className={`rounded-xl border px-2 py-2 text-center ${
                            isPopular
                              ? 'border-[#D5AE78]/50 bg-[#D5AE78]/10'
                              : 'border-[var(--border)] bg-[var(--surface)]'
                          }`}
                        >
                          <p className={`truncate text-[10px] font-medium ${isPopular ? 'text-[#D5AE78]' : 'text-[var(--muted)]'}`}>
                            {item.name}
                          </p>
                          <p className="mt-0.5 text-xs font-semibold text-[var(--text)]">{item.val}</p>
                        </div>
                      );
                    })}
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <div className="space-y-2.5">
              {[
                {
                  label: 'Monthly Price',
                  values: catalog.plans.map((p) => ({
                    code: p.code,
                    name: p.name,
                    val: `₹${p.price_inr_example}`,
                  })),
                },
                {
                  label: 'Photo Unlocks / period',
                  values: catalog.plans.map((p) => ({
                    code: p.code,
                    name: p.name,
                    val: String(p.photo_unlocks_per_period),
                  })),
                },
                {
                  label: 'Video Unlocks / period',
                  values: catalog.plans.map((p) => ({
                    code: p.code,
                    name: p.name,
                    val: String(p.video_unlocks_per_period),
                  })),
                },
              ].map((row) => (
                <div
                  key={row.label}
                  className="rounded-2xl border border-[var(--border)] bg-[var(--raised)]/60 p-3 space-y-2"
                >
                  <p className="text-xs font-medium text-[var(--muted)]">{row.label}</p>
                  <div
                    className="grid gap-2"
                    style={{ gridTemplateColumns: `repeat(${Math.max(1, row.values.length)}, minmax(0, 1fr))` }}
                  >
                    {row.values.map((item) => {
                      const isPopular = item.code === 'premium';
                      return (
                        <div
                          key={item.code}
                          className={`rounded-xl border px-2 py-2 text-center ${
                            isPopular
                              ? 'border-[#D5AE78]/50 bg-[#D5AE78]/10'
                              : 'border-[var(--border)] bg-[var(--surface)]'
                          }`}
                        >
                          <p className={`truncate text-[10px] font-medium ${isPopular ? 'text-[#D5AE78]' : 'text-[var(--muted)]'}`}>
                            {item.name}
                          </p>
                          <p className="mt-0.5 text-xs font-semibold text-[var(--text)]">{item.val}</p>
                        </div>
                      );
                    })}
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>
      )}

      {/* TAB 3: BILLING (Production-ready for live users) */}
      {activeTab === 'billing' && (
        <div className="space-y-3">
          <section className="space-y-3 rounded-[20px] border border-[var(--border)] bg-[var(--surface)] p-4 shadow-sm">
            <div className="flex items-center justify-between gap-2">
              <h3 className="font-serif text-base font-semibold text-[var(--text)]">Subscription &amp; Renewal</h3>
              <span className="rounded-full border border-[var(--border)] bg-[var(--raised)] px-2.5 py-0.5 text-[11px] font-medium capitalize text-[var(--text)]">
                {membership.plan.name} · {membership.status.replaceAll('_', ' ')}
              </span>
            </div>

            <dl className="grid grid-cols-1 gap-2 rounded-xl border border-[var(--border)] bg-[var(--raised)]/60 p-3 text-xs sm:grid-cols-2">
              <div>
                <dt className="text-[var(--muted)]">Billing Period</dt>
                <dd className="mt-0.5 font-medium text-[var(--text)]">
                  {formatDate(membership.current_period_start)} – {formatDate(membership.current_period_end)}
                </dd>
              </div>
              <div>
                <dt className="text-[var(--muted)]">Renewal Status</dt>
                <dd className="mt-0.5 font-medium text-[var(--text)]">
                  {membership.recorded_plan === 'free'
                    ? 'Free tier · No recurring charge'
                    : membership.cancel_at_period_end
                      ? `Ends on ${formatDate(membership.current_period_end)}`
                      : `Active through ${formatDate(membership.current_period_end)}`}
                </dd>
              </div>
            </dl>

            <div className="flex flex-wrap gap-2">
              {cancel ? (
                <button
                  disabled={busy || membership.cancel_at_period_end}
                  className="rounded-full border border-[var(--border)] bg-[var(--raised)] px-4 py-2 text-xs font-medium text-[var(--text)] hover:border-[var(--accent)] disabled:opacity-50"
                  onClick={() => setConfirmCancel(true)}
                >
                  {membership.cancel_at_period_end ? 'Cancellation scheduled' : 'Cancel at period end'}
                </button>
              ) : (
                <button
                  type="button"
                  onClick={() => setActiveTab('plans')}
                  className="rounded-full bg-[var(--accent)] px-4 py-2 text-xs font-semibold text-[var(--accent-ink)] transition hover:brightness-110"
                >
                  Upgrade Plan
                </button>
              )}
              <Link
                href="/credits?tab=activity&history=payments"
                className="inline-flex items-center gap-1 rounded-full border border-[var(--border)] bg-[var(--raised)] px-4 py-2 text-xs font-medium text-[var(--text)] hover:border-[var(--accent)]"
              >
                <span>Payment Receipts</span>
                <ChevronRight size={13} />
              </Link>
            </div>
          </section>

          <section className="space-y-2.5 rounded-[20px] border border-[var(--border)] bg-[var(--surface)] p-4 shadow-sm">
            <div className="flex items-center justify-between gap-2">
              <h3 className="font-serif text-base font-semibold text-[var(--text)]">Recent Payment Receipts</h3>
              <Link href="/credits?tab=activity&history=payments" className="text-xs font-medium text-[var(--accent)] hover:underline">
                View all ›
              </Link>
            </div>
            {orders.length === 0 ? (
              <p className="py-2 text-xs text-[var(--muted)]">
                No payment receipts yet. Receipts appear here automatically after any plan or credit purchase.
              </p>
            ) : (
              <div className="divide-y divide-[var(--border)]">
                {orders.slice(0, 4).map((ord) => (
                  <Link
                    key={ord.id}
                    href="/credits?tab=activity&history=payments"
                    className="flex items-center justify-between gap-3 py-2.5 text-xs transition hover:opacity-85"
                  >
                    <div className="min-w-0">
                      <p className="truncate font-medium capitalize text-[var(--text)]">
                        {ord.order_kind.replace(/_/g, ' ')}
                      </p>
                      <p className="text-[11px] capitalize text-[var(--muted)]">
                        {formatDate(ord.created_at)} · {ord.provider}
                      </p>
                    </div>
                    <div className="shrink-0 text-right">
                      <p className="font-mono font-semibold text-[var(--text)]">
                        {ord.currency === 'INR' ? '₹' : `${ord.currency} `}
                        {(ord.amount_minor / 100).toFixed(0)}
                      </p>
                      <p className="text-[11px] capitalize text-[var(--accent)]">{ord.status}</p>
                    </div>
                  </Link>
                ))}
              </div>
            )}
          </section>

          <section className="space-y-2.5 rounded-[20px] border border-[var(--border)] bg-[var(--surface)] p-4 text-xs leading-relaxed text-[var(--muted)] shadow-sm">
            <div className="flex items-center gap-2 text-[var(--text)]">
              <ShieldCheck className="text-[var(--accent)]" size={16} />
              <h3 className="font-serif text-sm font-semibold">Policies &amp; Support</h3>
            </div>
            <p>
              Payments are processed securely with instant digital activation upon confirmation. Cancellations and renewals follow our{' '}
              <Link href="/legal/billing-policy" className="text-[var(--accent)] underline">
                Billing &amp; Subscription Policy
              </Link>
              ,{' '}
              <Link href="/legal/refund-policy" className="text-[var(--accent)] underline">
                Refund &amp; Cancellation Policy
              </Link>
              , and{' '}
              <Link href="/legal/support" className="text-[var(--accent)] underline">
                Billing Support
              </Link>
              .
            </p>
          </section>
        </div>
      )}

      {/* Local Billing Simulator (dev/test only — never shown when live payment providers are active) */}
      {!hasLiveProviders && catalog.billing_simulator_enabled && (
        <section className="space-y-2.5 rounded-[20px] border border-[var(--border)] bg-[var(--surface)] p-4">
          <div className="flex items-center gap-2.5">
            <ShieldCheck className="text-[var(--accent)]" size={16} />
            <div>
              <h3 className="text-xs font-semibold text-[var(--text)]">Local billing simulator</h3>
              <p className="text-xs text-[var(--muted)]">
                Test-only controls. No payment processor, card data, or money is involved.
              </p>
            </div>
          </div>
          <div className="flex flex-wrap gap-2">
            {membership.status === 'active' && membership.recorded_plan !== 'free' && (
              <button
                disabled={busy}
                className="rounded-full border border-[var(--border)] bg-[var(--raised)] px-3.5 py-1.5 text-xs text-[var(--text)]"
                onClick={() =>
                  void perform(
                    '/membership/simulator/payment-failure',
                    { client_event_id: crypto.randomUUID() },
                    'Local payment failure recorded; paid access is paused.'
                  )
                }
              >
                Simulate payment failure
              </button>
            )}
            {membership.status === 'past_due' && (
              <button
                disabled={busy}
                className="rounded-full border border-[var(--border)] bg-[var(--raised)] px-3.5 py-1.5 text-xs text-[var(--text)]"
                onClick={() =>
                  void perform(
                    '/membership/simulator/payment-success',
                    { client_event_id: crypto.randomUUID() },
                    'Local payment simulation recovered; plan access restored.'
                  )
                }
              >
                Retry simulated payment
              </button>
            )}
          </div>
        </section>
      )}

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

      <Modal
        open={!!pendingPlan}
        title={`Switch to ${pendingPlan?.name ?? 'plan'}?`}
        onClose={() => setPendingPlan(null)}
        className="max-w-md p-7"
      >
        <div className="space-y-5 pt-5">
          <h2 className="font-serif text-4xl">Switch to {pendingPlan?.name}?</h2>
          <p className="muted text-sm leading-6">
            This changes your account through the local billing simulator. No payment is sent or collected. The illustrative price is not a live charge.
          </p>
          <button
            disabled={busy}
            className="btn btn-primary w-full"
            onClick={() =>
              pendingPlan &&
              void perform(
                '/membership/simulator/switch',
                { plan_code: pendingPlan.code, client_event_id: crypto.randomUUID() },
                `Local simulator switched your account to ${pendingPlan.name}.`
              )
            }
          >
            Confirm simulated switch
          </button>
          <button className="btn btn-ghost w-full" onClick={() => setPendingPlan(null)}>
            Cancel
          </button>
        </div>
      </Modal>

      <Modal
        open={confirmCancel}
        title="Schedule cancellation?"
        onClose={() => setConfirmCancel(false)}
        className="max-w-md p-7"
      >
        <div className="space-y-5 pt-5">
          <h2 className="font-serif text-4xl">Cancel at period end?</h2>
          <p className="muted text-sm leading-6">
            The local simulator keeps the current plan until {formatDate(membership.current_period_end)}, then returns the account to Free. No refund or payment action is simulated.
          </p>
          <button
            disabled={busy}
            className="btn btn-primary w-full"
            onClick={() =>
              void perform(
                '/membership/simulator/cancel',
                { client_event_id: crypto.randomUUID() },
                'Cancellation scheduled for the end of this local period.'
              )
            }
          >
            Schedule cancellation
          </button>
          <button className="btn btn-ghost w-full" onClick={() => setConfirmCancel(false)}>
            Keep plan
          </button>
        </div>
      </Modal>
    </div>
  );
}
