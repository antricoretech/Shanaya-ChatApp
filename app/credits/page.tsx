'use client';

import { useCallback, useEffect, useState } from 'react';
import Link from 'next/link';
import {
  ArrowRight,
  Check,
  CheckCircle2,
  ChevronRight,
  Clock,
  Coins,
  Copy,
  CreditCard,
  Crown,
  HelpCircle,
  History,
  Package,
  Printer,
  Receipt,
  RefreshCw,
  ShieldAlert,
  Sparkles,
  X,
} from 'lucide-react';
import dynamic from 'next/dynamic';
import { useAuth } from '../../lib/auth-context';
import type { CreditPack, CreditSummary, CreditTransaction } from '../../lib/api/credits-client';
import { reconcileReturnedOrderFromUrl } from '../../lib/payments-checkout';
import { GrowthHub } from '../components/growth/GrowthHub';

const PurchaseReviewModal = dynamic(
  () => import('../components/PurchaseReviewModal').then((m) => m.PurchaseReviewModal),
  { ssr: false }
);

interface ContentPackItem {
  id: string;
  title: string;
  description: string;
  credit_price: number;
  media_count: number;
  is_unlocked: boolean;
}

interface PaymentOrderItem {
  id: string;
  provider: string;
  order_kind: string;
  target_id: string;
  amount_minor: number;
  currency: string;
  status: string;
  provider_order_id?: string | null;
  provider_payment_id?: string | null;
  created_at: string;
}

type WalletTab = 'topup' | 'earn' | 'activity';

function formatPrice(minor: number, currency: string) {
  const major = minor / 100;
  const isWhole = minor % 100 === 0;
  try {
    return new Intl.NumberFormat('en-IN', {
      style: 'currency',
      currency,
      minimumFractionDigits: isWhole ? 0 : 2,
      maximumFractionDigits: isWhole ? 0 : 2,
    }).format(major);
  } catch {
    return `${currency} ${isWhole ? major.toFixed(0) : major.toFixed(2)}`;
  }
}

export default function CreditsPage() {
  const { user, loading: authLoading, transport } = useAuth();
  const [summary, setSummary] = useState<CreditSummary | null>(null);
  const [packs, setPacks] = useState<CreditPack[]>([]);
  const [contentPacks, setContentPacks] = useState<ContentPackItem[]>([]);
  const [transactions, setTransactions] = useState<CreditTransaction[]>([]);
  const [orders, setOrders] = useState<PaymentOrderItem[]>([]);
  const [walletTab, setWalletTab] = useState<WalletTab>('topup');
  const [historyTab, setHistoryTab] = useState<'credits' | 'payments'>('credits');
  const [showContentPacks, setShowContentPacks] = useState(false);
  const [selectedTx, setSelectedTx] = useState<CreditTransaction | null>(null);
  const [selectedOrder, setSelectedOrder] = useState<PaymentOrderItem | null>(null);
  const [copiedReceiptId, setCopiedReceiptId] = useState(false);
  const [reviewPackId, setReviewPackId] = useState<string | null>(null);
  const [unlockingPackId, setUnlockingPackId] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [message, setMessage] = useState('');

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const packsPromise = transport.request<{ items: CreditPack[] }>('/credits/packs');
      if (user) {
        const [packsRes, sumRes, txRes, cpRes, ordRes] = await Promise.all([
          packsPromise,
          transport.request<CreditSummary>('/credits/summary'),
          transport.request<{ items: CreditTransaction[] }>('/credits/transactions'),
          transport.request<{ items: ContentPackItem[] }>('/credits/content-packs').catch(() => ({ items: [] })),
          transport.request<{ items: PaymentOrderItem[] }>('/payments/orders').catch(() => ({ items: [] })),
        ]);
        setPacks(packsRes.items || []);
        setSummary(sumRes);
        setTransactions(txRes.items || []);
        setContentPacks(cpRes.items || []);
        setOrders(ordRes.items || []);
      } else {
        const packsRes = await packsPromise;
        setPacks(packsRes.items || []);
      }
    } catch (e: any) {
      setError(e?.message || 'Could not load wallet and credit packages.');
    } finally {
      setLoading(false);
    }
  }, [transport, user]);

  useEffect(() => {
    if (typeof window === 'undefined') return;
    const params = new URLSearchParams(window.location.search);
    const tab = params.get('tab');
    const history = params.get('history');
    if (tab === 'topup' || tab === 'earn' || tab === 'activity') {
      setWalletTab(tab);
    }
    if (history === 'credits' || history === 'payments') {
      setHistoryTab(history);
    }
  }, []);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  useEffect(() => {
    if (!user) return;
    reconcileReturnedOrderFromUrl(
      (msg) => setMessage(msg),
      () => { void loadAll(); }
    );
  }, [user, loadAll]);

  const handleUnlockContentPack = async (packId: string) => {
    if (!user || unlockingPackId) return;
    setUnlockingPackId(packId);
    setError('');
    setMessage('');
    try {
      await transport.request(`/credits/content-packs/${packId}/unlock`, { method: 'POST' });
      setMessage('Content pack unlocked and added to your account.');
      await loadAll();
    } catch (e: any) {
      setError(e?.message || 'Unable to unlock content pack.');
    } finally {
      setUnlockingPackId(null);
    }
  };

  return (
    <div className="mx-auto w-full max-w-5xl space-y-3.5 pb-6">
      {/* Desktop-only page header (mobile uses the native top bar) */}
      <div className="hidden items-center justify-between gap-3 sm:flex">
        <div>
          <p className="text-[10px] font-semibold uppercase tracking-[0.2em] text-[var(--accent)]">
            Account &amp; Billing
          </p>
          <h1 className="font-serif text-2xl font-semibold text-[var(--text)] sm:text-3xl">
            Credits &amp; Wallet
          </h1>
        </div>
        <div className="flex items-center gap-2">
          <Link
            href="/membership"
            className="inline-flex min-h-[34px] items-center gap-1.5 rounded-full border border-[var(--border)] bg-[var(--surface)] px-3.5 py-1.5 text-xs font-medium text-[var(--text)] transition hover:border-[var(--accent)]"
          >
            <Crown size={13} className="text-[var(--accent)]" />
            <span>Membership</span>
          </Link>
          <button
            type="button"
            onClick={() => void loadAll()}
            aria-label="Refresh wallet"
            className="inline-flex min-h-[34px] items-center gap-1.5 rounded-full border border-[var(--border)] bg-[var(--surface)] px-3 py-1.5 text-xs font-medium text-[var(--text)] transition hover:border-[var(--accent)]"
          >
            <RefreshCw size={13} />
            <span>Refresh</span>
          </button>
        </div>
      </div>

      {error && (
        <div className="flex items-center gap-2.5 rounded-2xl border border-rose-500/30 bg-rose-500/10 px-4 py-2.5 text-xs text-rose-500 dark:text-rose-200">
          <ShieldAlert size={15} className="shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {message && (
        <div className="flex items-center gap-2.5 rounded-2xl border border-emerald-500/30 bg-emerald-500/10 px-4 py-2.5 text-xs text-emerald-700 dark:text-emerald-200">
          <CheckCircle2 size={15} className="shrink-0" />
          <span>{message}</span>
        </div>
      )}

      {/* Option 1 Compact Hero Wallet Card */}
      {user && summary ? (
        <section className="rounded-[22px] border border-[var(--border)] bg-gradient-to-br from-[var(--raised)] to-[var(--surface)] p-4 shadow-sm">
          <div className="flex items-start justify-between gap-2">
            <div>
              <p className="text-[10px] font-semibold uppercase tracking-[0.16em] text-[var(--muted)]">
                Available Balance
              </p>
              <div className="mt-0.5 flex items-baseline gap-1.5">
                <span className="font-serif text-3xl font-bold leading-none text-[var(--text)]">
                  {summary.balance}
                </span>
                <span className="text-xs text-[var(--muted)]">credits</span>
              </div>
            </div>

            <Link
              href="/membership"
              className="inline-flex shrink-0 items-center gap-1 rounded-full border border-[var(--border)] bg-[var(--surface)] px-2.5 py-1 text-[11px] font-medium text-[#D5AE78] transition hover:border-[var(--accent)]"
            >
              <Crown size={11} />
              <span>{summary.subscription.plan_name}</span>
            </Link>
          </div>

          {/* Single-row compact breakdown pills */}
          <div className="mt-2.5 flex flex-wrap gap-1.5">
            <span className="rounded-full border border-[var(--border)] bg-[var(--surface)]/70 px-2.5 py-0.5 text-[11px] text-[var(--text)]">
              Free msgs: {summary.free_messages_remaining}/{summary.free_messages_limit}
            </span>
            {summary.subscription.chat_granted > 0 && (
              <span className="rounded-full border border-[var(--border)] bg-[var(--surface)]/70 px-2.5 py-0.5 text-[11px] text-[var(--text)]">
                Chat: {summary.subscription.chat_remaining}
              </span>
            )}
            {summary.subscription.image_granted > 0 && (
              <span className="rounded-full border border-[var(--border)] bg-[var(--surface)]/70 px-2.5 py-0.5 text-[11px] text-[var(--text)]">
                Images: {summary.subscription.image_remaining}
              </span>
            )}
            {summary.subscription.moments_granted > 0 && (
              <span className="rounded-full border border-[var(--border)] bg-[var(--surface)]/70 px-2.5 py-0.5 text-[11px] text-[var(--text)]">
                Moments: {summary.subscription.moments_remaining}
              </span>
            )}
            <span className="rounded-full border border-[var(--border)] bg-[var(--surface)]/70 px-2.5 py-0.5 text-[11px] text-[var(--muted)]">
              {summary.chat_message_cost} cr/msg · Img {summary.image_request_cost} cr
            </span>
          </div>

          {/* 2 Equal Side-by-Side Buttons */}
          <div className="mt-3 grid grid-cols-2 gap-2">
            <button
              type="button"
              onClick={() => setWalletTab('topup')}
              className="inline-flex min-h-[36px] items-center justify-center rounded-full bg-[var(--accent)] px-3 py-1.5 text-xs font-semibold text-[var(--accent-ink)] transition hover:brightness-110"
            >
              + Buy Credits
            </button>
            <button
              type="button"
              onClick={() => setWalletTab('earn')}
              className="inline-flex min-h-[36px] items-center justify-center gap-1 rounded-full border border-[var(--border)] bg-[var(--surface)] px-3 py-1.5 text-xs font-medium text-[var(--text)] transition hover:border-[var(--accent)]"
            >
              <Sparkles size={12} className="text-[var(--accent)]" />
              <span>Earn &amp; Offers</span>
            </button>
          </div>
        </section>
      ) : authLoading || (user && !summary && !error) ? (
        <section
          aria-label="Loading wallet summary"
          className="min-h-[136px] animate-pulse rounded-[22px] border border-[var(--border)] bg-[var(--surface)] p-4 shadow-sm"
        >
          <div className="h-3 w-28 rounded bg-[var(--raised)]" />
          <div className="mt-2.5 h-8 w-24 rounded bg-[var(--raised)]" />
          <div className="mt-3 flex gap-2">
            <div className="h-8 flex-1 rounded-full bg-[var(--raised)]" />
            <div className="h-8 flex-1 rounded-full bg-[var(--raised)]" />
          </div>
        </section>
      ) : !authLoading && !user ? (
        <section className="flex flex-wrap items-center justify-between gap-3 rounded-[22px] border border-[var(--border)] bg-gradient-to-br from-[var(--raised)] to-[var(--surface)] px-4 py-3.5 shadow-sm">
          <div>
            <h2 className="font-serif text-lg font-semibold text-[var(--text)]">Sign in to view your wallet</h2>
            <p className="mt-0.5 text-xs text-[var(--muted)]">
              Track your credit balance, daily streaks, and purchase history across devices.
            </p>
          </div>
          <Link
            href="/sign-in?next=/credits"
            className="inline-flex items-center gap-2 rounded-full bg-[var(--accent)] px-4 py-2 text-xs font-semibold text-[var(--accent-ink)]"
          >
            <span>Sign in</span>
            <ArrowRight size={14} />
          </Link>
        </section>
      ) : null}

      {/* Option 1 Segmented Tab Switcher */}
      <div
        role="tablist"
        aria-label="Wallet sections"
        className="grid grid-cols-3 gap-1 rounded-full border border-[var(--border)] bg-[var(--surface)] p-1 shadow-sm"
      >
        {([
          ['topup', 'Top Up'],
          ['earn', 'Earn & Offers'],
          ['activity', 'Activity'],
        ] as const).map(([key, label]) => (
          <button
            key={key}
            type="button"
            role="tab"
            aria-selected={walletTab === key}
            onClick={() => setWalletTab(key)}
            className={`min-h-[34px] rounded-full px-2 py-1 text-xs font-semibold transition ${
              walletTab === key
                ? 'bg-[var(--accent)] text-[var(--accent-ink)] shadow-sm'
                : 'text-[var(--muted)] hover:text-[var(--text)]'
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {/* TAB 1: TOP UP (2-Column Compact Pack Grid + Content Packages Row) */}
      {walletTab === 'topup' && (
        <div className="space-y-3">
          {loading && packs.length === 0 ? (
            <div className="grid grid-cols-2 gap-2.5 lg:grid-cols-4" aria-label="Loading credit packages">
              {[0, 1, 2, 3].map((idx) => (
                <div
                  key={idx}
                  className="min-h-[130px] animate-pulse rounded-[18px] border border-[var(--border)] bg-[var(--surface)] p-3.5 shadow-sm"
                >
                  <div className="h-4 w-20 rounded bg-[var(--raised)]" />
                  <div className="mt-2 h-6 w-16 rounded bg-[var(--raised)]" />
                  <div className="mt-4 h-7 w-full rounded-full bg-[var(--raised)]" />
                </div>
              ))}
            </div>
          ) : packs.length === 0 ? (
            <div className="rounded-[18px] border border-[var(--border)] bg-[var(--surface)] p-5 text-center text-xs text-[var(--muted)]">
              No credit packs are currently active. Check back soon or explore Membership plans.
            </div>
          ) : (
            <div className="grid grid-cols-2 gap-2.5 lg:grid-cols-4">
              {packs.map((pack) => {
                const isHighlighted = pack.bonus_credits > 0;
                return (
                  <div
                    key={pack.id}
                    className={`flex flex-col justify-between gap-2.5 rounded-[18px] border bg-[var(--surface)] p-3.5 shadow-sm transition hover:border-[var(--accent)] ${
                      isHighlighted ? 'border-[#D5AE78]/65' : 'border-[var(--border)]'
                    }`}
                  >
                    <div>
                      <p className="font-serif text-sm font-semibold text-[var(--text)]">{pack.name}</p>
                      <p className="mt-0.5 text-lg font-bold leading-tight text-[var(--text)]">
                        {pack.total_credits} <span className="text-xs font-normal text-[var(--muted)]">cr</span>
                      </p>
                      <p className="mt-0.5 text-[11px] font-medium text-[#D5AE78]">
                        {pack.bonus_credits > 0 ? `+${pack.bonus_credits} bonus` : 'Instant credits'}
                      </p>
                    </div>

                    {user ? (
                      <button
                        type="button"
                        onClick={() => setReviewPackId(pack.id)}
                        className="w-full rounded-full bg-[var(--accent)] px-3 py-1.5 text-xs font-semibold text-[var(--accent-ink)] transition hover:brightness-110"
                      >
                        {formatPrice(pack.price_minor, pack.currency)}
                      </button>
                    ) : (
                      <Link
                        href="/sign-in?next=/credits"
                        className="block w-full rounded-full border border-[var(--border)] bg-[var(--raised)] px-3 py-1.5 text-center text-xs font-semibold text-[var(--text)]"
                      >
                        {formatPrice(pack.price_minor, pack.currency)}
                      </Link>
                    )}
                  </div>
                );
              })}
            </div>
          )}

          {/* Compact Content Packages Row (matches Option 1 mockup) */}
          {user && contentPacks.length > 0 && (
            <div className="space-y-2">
              <button
                type="button"
                onClick={() => setShowContentPacks((prev) => !prev)}
                className="flex w-full items-center justify-between gap-2 rounded-[16px] border border-[var(--border)] bg-[var(--surface)] px-4 py-3 text-left shadow-sm transition hover:border-[var(--accent)]"
              >
                <div className="min-w-0">
                  <p className="text-xs font-semibold text-[var(--text)]">
                    Content Packages ({contentPacks.length})
                  </p>
                  <p className="truncate text-[11px] text-[var(--muted)]">
                    Unlock curated Moment bundles
                  </p>
                </div>
                <span className="inline-flex shrink-0 items-center gap-0.5 rounded-full border border-[var(--border)] bg-[var(--raised)] px-2.5 py-1 text-[11px] font-semibold text-[#D5AE78]">
                  {showContentPacks ? 'Hide' : 'View'}
                  <ChevronRight size={12} className={`transition-transform ${showContentPacks ? 'rotate-90' : ''}`} />
                </span>
              </button>

              {showContentPacks && (
                <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
                  {contentPacks.map((cp) => (
                    <div
                      key={cp.id}
                      className="flex flex-col justify-between gap-2.5 rounded-[18px] border border-[var(--border)] bg-[var(--surface)] p-3.5 shadow-sm"
                    >
                      <div>
                        <div className="flex items-center justify-between gap-2">
                          <h3 className="flex items-center gap-1.5 font-serif text-sm font-semibold text-[var(--text)]">
                            <Package size={14} className="text-[var(--accent)]" />
                            <span>{cp.title}</span>
                          </h3>
                          <span className="text-[11px] text-[var(--muted)]">{cp.media_count} items</span>
                        </div>
                        <p className="mt-1 text-[11px] text-[var(--muted)]">{cp.description}</p>
                      </div>
                      <div className="flex items-center justify-between border-t border-[var(--border)] pt-2.5">
                        <span className="text-xs font-semibold text-[var(--text)]">{cp.credit_price} credits</span>
                        {cp.is_unlocked ? (
                          <span className="inline-flex items-center gap-1 text-xs font-medium text-emerald-600 dark:text-emerald-300">
                            <CheckCircle2 size={13} /> Unlocked
                          </span>
                        ) : (
                          <button
                            type="button"
                            disabled={unlockingPackId === cp.id}
                            onClick={() => void handleUnlockContentPack(cp.id)}
                            className="rounded-full bg-[var(--accent)] px-3.5 py-1 text-xs font-semibold text-[var(--accent-ink)] disabled:opacity-50"
                          >
                            {unlockingPackId === cp.id ? 'Unlocking…' : `Unlock · ${cp.credit_price} cr`}
                          </button>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
          {/* Compact Perks & Membership Prompt (fills bottom cleanly) */}
          <div className="rounded-[18px] border border-[var(--border)] bg-[var(--surface)] p-4 shadow-sm space-y-2.5">
            <div className="flex items-center justify-between gap-2">
              <p className="text-xs font-semibold text-[var(--text)]">Why top up credits?</p>
              <Link href="/membership" className="inline-flex items-center gap-1 text-xs font-medium text-[var(--accent)] hover:underline">
                <span>Membership Plans</span>
                <ChevronRight size={13} />
              </Link>
            </div>
            <div className="grid grid-cols-1 gap-1.5 text-xs text-[var(--muted)] sm:grid-cols-3">
              <div className="flex items-center gap-1.5">
                <CheckCircle2 size={13} className="shrink-0 text-[var(--accent)]" />
                <span>Credits never expire</span>
              </div>
              <div className="flex items-center gap-1.5">
                <CheckCircle2 size={13} className="shrink-0 text-[var(--accent)]" />
                <span>Chat, Images &amp; Moments</span>
              </div>
              <div className="flex items-center gap-1.5">
                <CheckCircle2 size={13} className="shrink-0 text-[var(--accent)]" />
                <span>Never charged twice</span>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* TAB 2: EARN & OFFERS */}
      {walletTab === 'earn' && (
        <GrowthHub isSignedIn={Boolean(user)} onBalanceUpdated={() => void loadAll()} />
      )}

      {/* TAB 3: ACTIVITY */}
      {walletTab === 'activity' && (
        <div className="space-y-3.5">
          {user ? (
            <section className="space-y-2.5 rounded-[18px] border border-[var(--border)] bg-[var(--surface)] p-4 shadow-sm">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="flex items-center gap-2 font-serif text-base font-semibold text-[var(--text)]">
                  <History size={15} className="text-[var(--accent)]" />
                  <span>History</span>
                </h2>
                <div className="inline-flex rounded-full border border-[var(--border)] bg-[var(--raised)] p-0.5">
                  {([
                    ['credits', `Ledger (${transactions.length})`],
                    ['payments', `Payments (${orders.length})`],
                  ] as const).map(([k, label]) => (
                    <button
                      key={k}
                      type="button"
                      onClick={() => setHistoryTab(k)}
                      className={`rounded-full px-3 py-1 text-[11px] font-medium transition ${
                        historyTab === k
                          ? 'bg-[var(--accent)] text-[var(--accent-ink)]'
                          : 'text-[var(--muted)]'
                      }`}
                    >
                      {label}
                    </button>
                  ))}
                </div>
              </div>

              {historyTab === 'credits' ? (
                transactions.length === 0 ? (
                  <p className="py-5 text-center text-xs text-[var(--muted)]">No credit transactions yet.</p>
                ) : (
                  <div className="max-h-[300px] divide-y divide-[var(--border)] overflow-y-auto">
                    {transactions.map((tx) => (
                      <button
                        key={tx.id}
                        type="button"
                        onClick={() => setSelectedTx(tx)}
                        className="flex w-full items-center justify-between gap-3 py-3 text-left transition hover:bg-[var(--raised)]/50 rounded-xl px-1.5"
                      >
                        <div className="min-w-0">
                          <p className="truncate text-[13px] font-medium capitalize text-[var(--text)]">
                            {tx.action_type.replace(/_/g, ' ')}
                          </p>
                          <p className="mt-0.5 text-xs capitalize text-[var(--muted)]">
                            {new Date(tx.created_at).toLocaleDateString()} · {tx.source.replace(/_/g, ' ')}
                          </p>
                        </div>
                        <div className="flex shrink-0 items-center gap-2 text-right">
                          <div>
                            <p
                              className={`font-mono text-[13px] font-semibold ${
                                tx.amount >= 0 ? 'text-emerald-400' : 'text-[var(--accent)]'
                              }`}
                            >
                              {tx.amount >= 0 ? `+${tx.amount}` : tx.amount}
                            </p>
                            <p className="font-mono text-[11px] text-[var(--muted)]">
                              Bal {tx.resulting_balance}
                            </p>
                          </div>
                          <ChevronRight size={14} className="text-[var(--muted)]" />
                        </div>
                      </button>
                    ))}
                  </div>
                )
              ) : orders.length === 0 ? (
                <p className="py-5 text-center text-xs text-[var(--muted)]">No payment orders recorded yet.</p>
              ) : (
                <div className="max-h-[280px] divide-y divide-[var(--border)] overflow-y-auto">
                  {orders.map((ord) => (
                    <button
                      key={ord.id}
                      type="button"
                      onClick={() => {
                        setCopiedReceiptId(false);
                        setSelectedOrder(ord);
                      }}
                      className="flex w-full items-center justify-between gap-3 rounded-xl px-1.5 py-3 text-left transition hover:bg-[var(--raised)]/50"
                    >
                      <div className="min-w-0">
                        <p className="truncate text-[13px] font-medium capitalize text-[var(--text)]">
                          {ord.order_kind.replace(/_/g, ' ')}
                        </p>
                        <p className="mt-0.5 text-xs capitalize text-[var(--muted)]">
                          {new Date(ord.created_at).toLocaleDateString()} · {ord.provider}
                        </p>
                      </div>
                      <div className="flex shrink-0 items-center gap-2 text-right">
                        <div>
                          <p className="font-mono text-[13px] font-semibold text-[var(--text)]">
                            {formatPrice(ord.amount_minor, ord.currency)}
                          </p>
                          <p className="mt-0.5 text-[11px] font-medium capitalize text-[var(--accent)]">
                            {ord.status}
                          </p>
                        </div>
                        <ChevronRight size={14} className="text-[var(--muted)]" />
                      </div>
                    </button>
                  ))}
                </div>
              )}
            </section>
          ) : (
            <div className="rounded-[18px] border border-[var(--border)] bg-[var(--surface)] p-5 text-center text-xs text-[var(--muted)]">
              Sign in to view your credit ledger and payment receipts.
            </div>
          )}

          {/* Billing & Legal Disclosures */}
          <section className="grid grid-cols-1 gap-3 md:grid-cols-2">
            <div className="flex flex-col justify-between gap-3 rounded-[18px] border border-[var(--border)] bg-[var(--surface)] p-4 shadow-sm">
              <div className="space-y-2">
                <h3 className="flex items-center gap-2 font-serif text-sm font-semibold text-[var(--text)]">
                  <HelpCircle size={14} className="text-[var(--accent)]" />
                  <span>Billing &amp; Delivery Assurance</span>
                </h3>
                <ul className="space-y-1.5 text-xs leading-relaxed text-[var(--muted)]">
                  <li>
                    <strong className="font-medium text-[var(--text)]">Instant Digital Fulfillment:</strong> Credits are added automatically upon verified payment gateway settlement.
                  </li>
                  <li>
                    <strong className="font-medium text-[var(--text)]">Non-Expiring Balance:</strong> Purchased credits do not expire and remain available regardless of membership tier.
                  </li>
                  <li>
                    <strong className="font-medium text-[var(--text)]">Duplicate-Charge Protection:</strong> Previously unlocked Moments remain accessible on your account without repeat charges.
                  </li>
                </ul>
              </div>
              <div className="flex flex-wrap gap-3 border-t border-[var(--border)] pt-2.5 text-xs">
                <Link href="/legal/refund-policy" className="text-[var(--accent)] underline">Refund &amp; Cancellation</Link>
                <Link href="/legal/billing-policy" className="text-[var(--accent)] underline">Billing Terms</Link>
                <Link href="/legal/support" className="text-[var(--accent)] underline">Billing Support</Link>
              </div>
            </div>

            <div className="flex flex-col justify-between gap-2 rounded-[18px] border border-[var(--border)] bg-[var(--surface)] p-4 shadow-sm">
              <div className="space-y-2">
                <h3 className="flex items-center gap-2 font-serif text-sm font-semibold text-[var(--text)]">
                  <CreditCard size={14} className="text-[var(--accent)]" />
                  <span>Legal &amp; Service Disclosure</span>
                </h3>
                <p className="text-xs leading-relaxed text-[var(--muted)]">
                  Shanaya is a private digital entertainment platform provided by{' '}
                  <strong className="font-medium text-[var(--text)]">Antricore Tech Ventures</strong>. Credits are prepaid, non-transferable digital usage units with no monetary or cash value outside the platform, redeemable solely for in-app interactions, Image Requests, and digital Moment unlocks. All purchases are final upon digital delivery except as required by applicable law and are governed by our{' '}
                  <Link href="/legal/terms" className="text-[var(--accent)] underline">Terms of Service</Link>,{' '}
                  <Link href="/legal/billing-policy" className="text-[var(--accent)] underline">Billing Policy</Link>,{' '}
                  <Link href="/legal/digital-delivery" className="text-[var(--accent)] underline">Digital Delivery Policy</Link>, and{' '}
                  <Link href="/legal/refund-policy" className="text-[var(--accent)] underline">Refund Policy</Link>.
                </p>
              </div>
            </div>
          </section>
        </div>
      )}

      {/* Transaction Detail Modal */}
      {selectedTx && (
        <div role="dialog" aria-modal="true" className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-sm">
          <div className="w-full max-w-md space-y-4 rounded-[26px] border border-[var(--border)] bg-[var(--surface)] p-6 text-[var(--text)] shadow-2xl">
            <div className="flex items-center justify-between border-b border-[var(--border)] pb-3">
              <h3 className="flex items-center gap-2 font-serif text-lg font-semibold">
                <Receipt size={16} className="text-[var(--accent)]" />
                <span>Transaction Details</span>
              </h3>
              <button type="button" onClick={() => setSelectedTx(null)} className="text-[var(--muted)] hover:text-[var(--text)]">
                <X size={18} />
              </button>
            </div>
            <dl className="space-y-2 text-xs">
              <div className="flex justify-between"><dt className="text-[var(--muted)]">ID</dt><dd className="font-mono">{selectedTx.id.slice(0, 12)}…</dd></div>
              <div className="flex justify-between"><dt className="text-[var(--muted)]">Action</dt><dd className="capitalize">{selectedTx.action_type.replace(/_/g, ' ')}</dd></div>
              <div className="flex justify-between"><dt className="text-[var(--muted)]">Source</dt><dd className="capitalize">{selectedTx.source.replace(/_/g, ' ')}</dd></div>
              <div className="flex justify-between"><dt className="text-[var(--muted)]">Amount</dt><dd className="font-mono font-semibold">{selectedTx.amount >= 0 ? `+${selectedTx.amount}` : selectedTx.amount}</dd></div>
              <div className="flex justify-between"><dt className="text-[var(--muted)]">Resulting Balance</dt><dd className="font-mono">{selectedTx.resulting_balance}</dd></div>
              <div className="flex justify-between"><dt className="text-[var(--muted)]">Status</dt><dd className="capitalize">{selectedTx.status}</dd></div>
              <div className="flex justify-between"><dt className="text-[var(--muted)]">Timestamp</dt><dd>{new Date(selectedTx.created_at).toLocaleString()}</dd></div>
              {selectedTx.reason && (
                <div className="border-t border-[var(--border)] pt-2">
                  <dt className="text-[var(--muted)]">Reason</dt>
                  <dd className="mt-0.5 text-[var(--text)]">{selectedTx.reason}</dd>
                </div>
              )}
            </dl>
          </div>
        </div>
      )}

      {/* Payment Receipt Modal (Modern Luxury Receipt Style) */}
      {selectedOrder && (() => {
        const txId =
          selectedOrder.provider_payment_id ||
          selectedOrder.provider_order_id ||
          selectedOrder.id;
        const isSuccess = selectedOrder.status === 'completed' || selectedOrder.status === 'succeeded';
        const isFailed = selectedOrder.status === 'failed' || selectedOrder.status === 'cancelled';
        return (
          <div role="dialog" aria-modal="true" className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-sm">
            <div className="w-full max-w-md overflow-hidden rounded-[28px] border border-[var(--border)] bg-[var(--surface)] text-[var(--text)] shadow-2xl">
              {/* Top Modal Bar */}
              <div className="flex items-center justify-between border-b border-[var(--border)] px-5 py-4">
                <h3 className="flex items-center gap-2 font-serif text-base font-semibold">
                  <Receipt size={16} className="text-[var(--accent)]" />
                  <span>Payment Receipt</span>
                </h3>
                <button
                  type="button"
                  onClick={() => setSelectedOrder(null)}
                  aria-label="Close receipt"
                  className="rounded-full p-1 text-[var(--muted)] transition hover:bg-[var(--raised)] hover:text-[var(--text)]"
                >
                  <X size={18} />
                </button>
              </div>

              <div className="space-y-4 p-5">
                {/* Status & Amount Hero */}
                <div className="flex flex-col items-center rounded-2xl border border-[var(--border)] bg-gradient-to-b from-[var(--raised)] to-[var(--surface)] px-4 py-5 text-center">
                  <div
                    className={`mb-2.5 flex h-11 w-11 items-center justify-center rounded-full border ${
                      isSuccess
                        ? 'border-emerald-500/40 bg-emerald-500/15 text-emerald-400'
                        : isFailed
                          ? 'border-rose-500/40 bg-rose-500/15 text-rose-400'
                          : 'border-amber-500/40 bg-amber-500/15 text-amber-400'
                    }`}
                  >
                    {isSuccess ? <CheckCircle2 size={22} /> : isFailed ? <ShieldAlert size={22} /> : <Clock size={22} />}
                  </div>
                  <p className="text-[11px] font-medium uppercase tracking-[0.16em] text-[var(--muted)]">
                    {isSuccess ? 'Payment Successful' : isFailed ? 'Payment Failed' : 'Payment Processing'}
                  </p>
                  <p className="mt-1 font-serif text-4xl font-bold text-[var(--text)]">
                    {formatPrice(selectedOrder.amount_minor, selectedOrder.currency)}
                  </p>
                  <span className="mt-2 rounded-full border border-[var(--border)] bg-[var(--surface)] px-3 py-0.5 text-[11px] font-medium capitalize text-[var(--muted)]">
                    {selectedOrder.order_kind.replace(/_/g, ' ')} · {selectedOrder.target_id.replace(/_/g, ' ')}
                  </span>
                </div>

                {/* Perforated Receipt Divider */}
                <div className="border-t border-dashed border-[var(--border)]" />

                {/* Structured Receipt Details */}
                <dl className="space-y-2.5 text-xs">
                  <div className="flex items-center justify-between gap-3">
                    <dt className="text-[var(--muted)]">Transaction ID</dt>
                    <dd className="flex items-center gap-1.5 font-mono text-[var(--text)]">
                      <span className="max-w-[180px] truncate">{txId}</span>
                      <button
                        type="button"
                        aria-label="Copy Transaction ID"
                        onClick={async () => {
                          try {
                            await navigator.clipboard.writeText(txId);
                            setCopiedReceiptId(true);
                            setTimeout(() => setCopiedReceiptId(false), 2000);
                          } catch {
                            setCopiedReceiptId(false);
                          }
                        }}
                        className="rounded-md border border-[var(--border)] bg-[var(--raised)] p-1 text-[var(--muted)] hover:border-[var(--accent)] hover:text-[var(--text)]"
                      >
                        {copiedReceiptId ? <Check size={12} className="text-emerald-400" /> : <Copy size={12} />}
                      </button>
                    </dd>
                  </div>
                  <div className="flex items-center justify-between gap-3">
                    <dt className="text-[var(--muted)]">Order Reference</dt>
                    <dd className="font-mono text-[var(--text)]">#{selectedOrder.id.slice(0, 8).toUpperCase()}</dd>
                  </div>
                  <div className="flex items-center justify-between gap-3">
                    <dt className="text-[var(--muted)]">Payment Gateway</dt>
                    <dd className="capitalize font-medium text-[var(--text)]">{selectedOrder.provider}</dd>
                  </div>
                  <div className="flex items-center justify-between gap-3">
                    <dt className="text-[var(--muted)]">Date &amp; Time</dt>
                    <dd className="text-right text-[var(--text)]">
                      {new Intl.DateTimeFormat('en-IN', {
                        dateStyle: 'medium',
                        timeStyle: 'short',
                        timeZone: 'Asia/Kolkata',
                      }).format(new Date(selectedOrder.created_at))}
                    </dd>
                  </div>
                </dl>

                {/* Bottom Actions */}
                <div className="grid grid-cols-2 gap-2 pt-1">
                  <button
                    type="button"
                    onClick={() => window.print()}
                    className="inline-flex min-h-[38px] items-center justify-center gap-1.5 rounded-full border border-[var(--border)] bg-[var(--raised)] px-4 py-2 text-xs font-medium text-[var(--text)] transition hover:border-[var(--accent)]"
                  >
                    <Printer size={13} />
                    <span>Print Receipt</span>
                  </button>
                  <Link
                    href="/legal/support"
                    className="inline-flex min-h-[38px] items-center justify-center rounded-full bg-[var(--accent)] px-4 py-2 text-xs font-semibold text-[var(--accent-ink)] transition hover:brightness-110"
                  >
                    Need Help?
                  </Link>
                </div>
              </div>
            </div>
          </div>
        );
      })()}

      <PurchaseReviewModal
        open={Boolean(reviewPackId)}
        orderKind="credit_pack"
        targetId={reviewPackId}
        returnPath="/credits"
        onClose={() => setReviewPackId(null)}
        onCompleted={(msg) => {
          setMessage(msg);
          void loadAll();
        }}
      />
    </div>
  );
}
