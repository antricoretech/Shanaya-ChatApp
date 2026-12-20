'use client';

import { useCallback, useEffect, useState } from 'react';
import Link from 'next/link';
import {
  ArrowRight,
  CheckCircle2,
  Coins,
  CreditCard,
  Crown,
  HelpCircle,
  History,
  Package,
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
  created_at: string;
}

function formatPrice(minor: number, currency: string) {
  const major = minor / 100;
  try {
    return new Intl.NumberFormat('en-IN', { style: 'currency', currency }).format(major);
  } catch {
    return `${currency} ${major.toFixed(2)}`;
  }
}

export default function CreditsPage() {
  const { user, loading: authLoading, transport } = useAuth();
  const [summary, setSummary] = useState<CreditSummary | null>(null);
  const [packs, setPacks] = useState<CreditPack[]>([]);
  const [contentPacks, setContentPacks] = useState<ContentPackItem[]>([]);
  const [transactions, setTransactions] = useState<CreditTransaction[]>([]);
  const [orders, setOrders] = useState<PaymentOrderItem[]>([]);
  const [historyTab, setHistoryTab] = useState<'credits' | 'payments'>('credits');
  const [selectedTx, setSelectedTx] = useState<CreditTransaction | null>(null);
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
    <div className="w-full space-y-4 sm:space-y-5">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="space-y-0.5">
          <p className="text-[10px] font-medium uppercase tracking-[0.2em] text-[var(--accent)]">
            Account &amp; Billing
          </p>
          <h1 className="font-serif text-2xl font-semibold text-[var(--text)] sm:text-3xl">
            Wallet &amp; Credits
          </h1>
          <p className="text-xs text-[var(--muted)]">
            Purchased credits never expire and work across chat, Image Requests, and exclusive Moments.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Link
            href="/membership"
            className="inline-flex min-h-[36px] items-center gap-1.5 rounded-full border border-[var(--border)] bg-[var(--surface)] px-3.5 py-1.5 text-xs font-medium text-[var(--text)] hover:border-[var(--accent)]"
          >
            <Crown size={14} className="text-[var(--accent)]" />
            <span>Membership</span>
          </Link>
          <button
            type="button"
            onClick={() => void loadAll()}
            aria-label="Refresh wallet"
            className="inline-flex min-h-[36px] items-center gap-1.5 rounded-full border border-[var(--border)] bg-[var(--surface)] px-3.5 py-1.5 text-xs font-medium text-[var(--text)] hover:border-[var(--accent)]"
          >
            <RefreshCw size={13} />
            <span>Refresh</span>
          </button>
        </div>
      </div>

      {error && (
        <div className="flex items-center gap-2.5 rounded-2xl border border-rose-500/30 bg-rose-500/10 px-4 py-3 text-xs text-rose-500 dark:text-rose-200">
          <ShieldAlert size={16} className="shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {message && (
        <div className="flex items-center gap-2.5 rounded-2xl border border-emerald-500/30 bg-emerald-500/10 px-4 py-3 text-xs text-emerald-700 dark:text-emerald-200">
          <CheckCircle2 size={16} className="shrink-0" />
          <span>{message}</span>
        </div>
      )}

      {/* Main Wallet Content */}
      <div className="space-y-4 sm:space-y-5">
        <div className="min-w-0 space-y-4 sm:space-y-5">
          {/* Balance & Allowances Summary */}
          {user && summary ? (
            <section className="grid grid-cols-1 gap-3 sm:grid-cols-3">
              <div className="rounded-[20px] border border-[var(--border)] bg-[var(--surface)] p-4 shadow-sm">
                <p className="text-[10px] font-medium uppercase tracking-wider text-[var(--muted)]">
                  Available Credits
                </p>
                <p className="mt-1 flex items-center gap-2 font-serif text-3xl font-semibold text-[var(--text)]">
                  <Coins size={20} className="text-[var(--accent)]" />
                  <span>{summary.balance}</span>
                </p>
                <p className="mt-1 text-[11px] text-[var(--muted)]">
                  Non-expiring · {summary.chat_message_cost} credit/msg · Image Request: {summary.image_request_cost} credits
                </p>
              </div>

              <div className="rounded-[20px] border border-[var(--border)] bg-[var(--surface)] p-4 shadow-sm">
                <p className="text-[10px] font-medium uppercase tracking-wider text-[var(--muted)]">
                  Current Plan
                </p>
                <p className="mt-1 font-serif text-xl font-semibold text-[var(--text)]">
                  {summary.subscription.plan_name}
                </p>
                <p className="mt-0.5 text-[11px] capitalize text-[var(--muted)]">
                  Status: {summary.subscription.status}
                  {summary.subscription.period_end
                    ? ` · Resets ${new Date(summary.subscription.period_end).toLocaleDateString()}`
                    : ''}
                </p>
                <Link href="/membership" className="mt-1 inline-block text-[11px] font-medium text-[var(--accent)] underline">
                  Manage plan →
                </Link>
              </div>

              <div className="rounded-[20px] border border-[var(--border)] bg-[var(--surface)] p-4 shadow-sm space-y-1">
                <p className="text-[10px] font-medium uppercase tracking-wider text-[var(--muted)]">
                  Remaining Allowances
                </p>
                <div className="space-y-0.5 text-[11px] text-[var(--text)]">
                  <div className="flex justify-between">
                    <span className="text-[var(--muted)]">Free messages</span>
                    <span className="font-medium">{summary.free_messages_remaining} / {summary.free_messages_limit}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-[var(--muted)]">Plan chat</span>
                    <span className="font-medium">{summary.subscription.chat_remaining} / {summary.subscription.chat_granted}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-[var(--muted)]">Plan images</span>
                    <span className="font-medium">{summary.subscription.image_remaining} / {summary.subscription.image_granted}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-[var(--muted)]">Plan Moments</span>
                    <span className="font-medium">{summary.subscription.moments_remaining} / {summary.subscription.moments_granted}</span>
                  </div>
                </div>
              </div>
            </section>
          ) : authLoading || (user && !summary && !error) ? (
            <section aria-label="Loading wallet summary" className="grid grid-cols-1 gap-3 sm:grid-cols-3">
              {[0, 1, 2].map((idx) => (
                <div
                  key={idx}
                  className="min-h-[104px] animate-pulse rounded-[20px] border border-[var(--border)] bg-[var(--surface)] p-4 shadow-sm"
                >
                  <div className="h-3 w-24 rounded bg-[var(--raised)]" />
                  <div className="mt-2.5 h-7 w-20 rounded bg-[var(--raised)]" />
                  <div className="mt-2.5 h-3 w-36 rounded bg-[var(--raised)]" />
                </div>
              ))}
            </section>
          ) : !authLoading && !user ? (
            <section className="flex flex-wrap items-center justify-between gap-3 rounded-[20px] border border-[var(--border)] bg-[var(--surface)] px-5 py-3.5 shadow-sm">
              <div>
                <h2 className="font-serif text-lg font-semibold text-[var(--text)]">Sign in to view your wallet</h2>
                <p className="mt-0.5 text-[11px] text-[var(--muted)]">
                  Track your credit balance, subscription allowances, and purchase history across devices.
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

          {/* Available Credit Packages */}
          <section className="space-y-2.5">
            <div className="flex items-center justify-between">
              <h2 className="font-serif text-lg font-semibold text-[var(--text)] sm:text-xl">
                Credit Packages
              </h2>
            </div>

            {loading && packs.length === 0 ? (
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4" aria-label="Loading credit packages">
                {[0, 1, 2, 3].map((idx) => (
                  <div
                    key={idx}
                    className="min-h-[172px] animate-pulse rounded-[20px] border border-[var(--border)] bg-[var(--surface)] p-4 shadow-sm"
                  >
                    <div className="h-5 w-28 rounded bg-[var(--raised)]" />
                    <div className="mt-2.5 h-3 w-full rounded bg-[var(--raised)]" />
                    <div className="mt-4 h-6 w-20 rounded bg-[var(--raised)]" />
                    <div className="mt-4 h-8 w-full rounded-full bg-[var(--raised)]" />
                  </div>
                ))}
              </div>
            ) : packs.length === 0 ? (
              <div className="rounded-[20px] border border-[var(--border)] bg-[var(--surface)] p-5 text-center text-xs text-[var(--muted)]">
                No credit packs are currently active. Check back soon or explore Membership plans.
              </div>
            ) : (
              <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-2 lg:grid-cols-4">
                {packs.map((pack) => (
                  <div
                    key={pack.id}
                    className="flex flex-col justify-between gap-3.5 rounded-[20px] border border-[var(--border)] bg-[var(--surface)] p-4 sm:p-5 shadow-sm transition hover:border-[var(--accent)]"
                  >
                    <div className="space-y-1.5">
                      <div className="flex items-center justify-between gap-2">
                        <h3 className="font-serif text-base font-semibold text-[var(--text)]">{pack.name}</h3>
                        {pack.bonus_credits > 0 && (
                          <span className="inline-flex items-center gap-1 rounded-full bg-[var(--accent)]/15 px-2 py-0.5 text-[10px] font-semibold text-[var(--accent)]">
                            <Sparkles size={10} />+{pack.bonus_credits} bonus
                          </span>
                        )}
                      </div>
                      <p className="line-clamp-2 text-[11px] text-[var(--muted)]">{pack.description}</p>
                      <p className="pt-0.5 font-serif text-xl font-semibold text-[var(--text)]">
                        {pack.total_credits} <span className="text-xs font-sans font-normal text-[var(--muted)]">credits</span>
                      </p>
                    </div>

                    <div className="flex items-center justify-between border-t border-[var(--border)] pt-3">
                      <span className="text-sm font-semibold text-[var(--text)]">
                        {formatPrice(pack.price_minor, pack.currency)}
                      </span>
                      {user ? (
                        <button
                          type="button"
                          onClick={() => setReviewPackId(pack.id)}
                          className="rounded-full bg-[var(--accent)] px-4 py-1.5 text-xs font-semibold text-[var(--accent-ink)] transition hover:brightness-110"
                        >
                          Review &amp; Buy
                        </button>
                      ) : (
                        <Link
                          href="/sign-in?next=/credits"
                          className="rounded-full border border-[var(--border)] bg-[var(--raised)] px-3.5 py-1.5 text-xs font-medium text-[var(--text)]"
                        >
                          Sign in
                        </Link>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </section>

          {/* Content Packs */}
          {user && contentPacks.length > 0 ? (
            <section className="space-y-3">
              <h2 className="font-serif text-xl font-semibold text-[var(--text)]">Content Packages</h2>
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                {contentPacks.map((cp) => (
                  <div
                    key={cp.id}
                    className="flex flex-col justify-between gap-3 rounded-[22px] border border-[var(--border)] bg-[var(--surface)] p-5 shadow-sm"
                  >
                    <div>
                      <div className="flex items-center justify-between gap-2">
                        <h3 className="flex items-center gap-2 font-serif text-lg font-semibold text-[var(--text)]">
                          <Package size={16} className="text-[var(--accent)]" />
                          <span>{cp.title}</span>
                        </h3>
                        <span className="text-[11px] text-[var(--muted)]">{cp.media_count} items</span>
                      </div>
                      <p className="mt-1 text-xs text-[var(--muted)]">{cp.description}</p>
                    </div>
                    <div className="flex items-center justify-between border-t border-[var(--border)] pt-3">
                      <span className="text-xs font-semibold text-[var(--text)]">{cp.credit_price} credits</span>
                      {cp.is_unlocked ? (
                        <span className="inline-flex items-center gap-1 text-xs font-medium text-emerald-600 dark:text-emerald-300">
                          <CheckCircle2 size={14} /> Unlocked
                        </span>
                      ) : (
                        <button
                          type="button"
                          disabled={unlockingPackId === cp.id}
                          onClick={() => void handleUnlockContentPack(cp.id)}
                          className="rounded-full bg-[var(--accent)] px-4 py-1.5 text-xs font-semibold text-[var(--accent-ink)] disabled:opacity-50"
                        >
                          {unlockingPackId === cp.id ? 'Unlocking…' : `Unlock for ${cp.credit_price} credits`}
                        </button>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </section>
          ) : (authLoading || loading) ? (
            <section aria-label="Loading history" className="min-h-[220px] animate-pulse rounded-[24px] border border-[var(--border)] bg-[var(--surface)] p-5 shadow-sm">
              <div className="h-5 w-40 rounded bg-[var(--raised)]" />
              <div className="mt-4 space-y-3">
                <div className="h-12 w-full rounded-xl bg-[var(--raised)]" />
                <div className="h-12 w-full rounded-xl bg-[var(--raised)]" />
              </div>
            </section>
          ) : null}

          {/* Credit Usage & Payment History */}
          {user && (
            <section className="space-y-2.5 rounded-[20px] border border-[var(--border)] bg-[var(--surface)] p-4 shadow-sm">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="flex items-center gap-2 font-serif text-lg font-semibold text-[var(--text)]">
                  <History size={16} className="text-[var(--accent)]" />
                  <span>History</span>
                </h2>
                <div className="inline-flex rounded-full border border-[var(--border)] bg-[var(--raised)] p-1">
                  {([
                    ['credits', `Credit Ledger (${transactions.length})`],
                    ['payments', `Payments (${orders.length})`],
                  ] as const).map(([k, label]) => (
                    <button
                      key={k}
                      type="button"
                      onClick={() => setHistoryTab(k)}
                      className={`rounded-full px-3.5 py-1 text-xs font-medium transition ${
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
                  <p className="py-6 text-center text-xs text-[var(--muted)]">No credit transactions yet.</p>
                ) : (
                  <div className="max-h-[150px] overflow-x-auto overflow-y-auto">
                    <table className="w-full text-left text-xs">
                      <thead className="border-b border-[var(--border)] text-[var(--muted)]">
                        <tr>
                          <th className="py-2.5 pr-4">Date</th>
                          <th className="py-2.5 pr-4">Action</th>
                          <th className="py-2.5 pr-4">Source</th>
                          <th className="py-2.5 pr-4">Change</th>
                          <th className="py-2.5 pr-4">Balance</th>
                          <th className="py-2.5 text-right">Details</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-[var(--border)]">
                        {transactions.map((tx) => (
                          <tr key={tx.id}>
                            <td className="py-2.5 pr-4 text-[var(--muted)]">{new Date(tx.created_at).toLocaleDateString()}</td>
                            <td className="py-2.5 pr-4 font-medium capitalize text-[var(--text)]">{tx.action_type.replace(/_/g, ' ')}</td>
                            <td className="py-2.5 pr-4 capitalize text-[var(--muted)]">{tx.source.replace(/_/g, ' ')}</td>
                            <td className={`py-2.5 pr-4 font-mono font-semibold ${tx.amount >= 0 ? 'text-emerald-600 dark:text-emerald-300' : 'text-[var(--accent)]'}`}>
                              {tx.amount >= 0 ? `+${tx.amount}` : tx.amount}
                            </td>
                            <td className="py-2.5 pr-4 font-mono text-[var(--text)]">{tx.resulting_balance}</td>
                            <td className="py-2.5 text-right">
                              <button
                                type="button"
                                onClick={() => setSelectedTx(tx)}
                                className="text-[var(--accent)] hover:underline"
                              >
                                View
                              </button>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )
              ) : orders.length === 0 ? (
                <p className="py-6 text-center text-xs text-[var(--muted)]">No payment orders recorded yet.</p>
              ) : (
                <div className="max-h-[150px] overflow-x-auto overflow-y-auto">
                  <table className="w-full text-left text-xs">
                    <thead className="border-b border-[var(--border)] text-[var(--muted)]">
                      <tr>
                        <th className="py-2.5 pr-4">Date</th>
                        <th className="py-2.5 pr-4">Order</th>
                        <th className="py-2.5 pr-4">Provider</th>
                        <th className="py-2.5 pr-4">Amount</th>
                        <th className="py-2.5">Status</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[var(--border)]">
                      {orders.map((ord) => (
                        <tr key={ord.id}>
                          <td className="py-2.5 pr-4 text-[var(--muted)]">{new Date(ord.created_at).toLocaleDateString()}</td>
                          <td className="py-2.5 pr-4 capitalize text-[var(--text)]">{ord.order_kind.replace(/_/g, ' ')}</td>
                          <td className="py-2.5 pr-4 capitalize text-[var(--muted)]">{ord.provider}</td>
                          <td className="py-2.5 pr-4 font-mono text-[var(--text)]">{formatPrice(ord.amount_minor, ord.currency)}</td>
                          <td className="py-2.5 capitalize text-[var(--accent)]">{ord.status}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>
          )}
        </div>

        {/* Growth, Referrals, Festival Codes, Daily Check-In & Leaderboard */}
        <GrowthHub isSignedIn={Boolean(user)} onBalanceUpdated={() => void loadAll()} />

        {/* Billing & Support Info Below Plans */}
        <section className="grid grid-cols-1 gap-3.5 md:grid-cols-2">
          <div className="flex flex-col justify-between gap-3 rounded-[20px] border border-[var(--border)] bg-[var(--surface)] p-4 sm:p-5 shadow-sm">
            <div className="space-y-2">
              <h3 className="flex items-center gap-2 font-serif text-base font-semibold text-[var(--text)]">
                <HelpCircle size={15} className="text-[var(--accent)]" />
                <span>Purchase Assistance</span>
              </h3>
              <ul className="space-y-1.5 text-xs leading-relaxed text-[var(--muted)]">
                <li>• Purchased credits never expire and remain on your account regardless of membership status.</li>
                <li>• Credits are granted only after verified payment provider confirmation.</li>
                <li>• Reopening previously unlocked Moments never charges a second time.</li>
              </ul>
            </div>
            <div className="flex flex-wrap gap-3 border-t border-[var(--border)] pt-2.5 text-xs">
              <Link href="/legal/refund-policy" className="text-[var(--accent)] underline">Refund Policy</Link>
              <Link href="/legal/billing-policy" className="text-[var(--accent)] underline">Billing Terms</Link>
              <Link href="/legal/support" className="text-[var(--accent)] underline">Contact Support</Link>
            </div>
          </div>

          <div className="flex flex-col justify-between gap-2 rounded-[20px] border border-[var(--border)] bg-[var(--surface)] p-4 sm:p-5 shadow-sm">
            <div className="space-y-2">
              <h3 className="flex items-center gap-2 font-serif text-base font-semibold text-[var(--text)]">
                <CreditCard size={15} className="text-[var(--accent)]" />
                <span>Service Disclosure</span>
              </h3>
              <p className="text-xs leading-relaxed text-[var(--muted)]">
                Shanaya provides private digital entertainment experiences, interactive conversations, Image Requests, and exclusive digital Moments delivered electronically to your account upon confirmation. Credits are prepaid digital usage units with no monetary or cash value, are non-transferable, and may only be redeemed within the platform. All transactions, renewals, and digital unlocks are governed by our{' '}
                <Link href="/legal/terms" className="text-[var(--accent)] underline">Terms</Link>,{' '}
                <Link href="/legal/billing-policy" className="text-[var(--accent)] underline">Billing Policy</Link>,{' '}
                <Link href="/legal/digital-delivery" className="text-[var(--accent)] underline">Digital Delivery</Link>, and{' '}
                <Link href="/legal/refund-policy" className="text-[var(--accent)] underline">Refund Policy</Link>.
              </p>
            </div>
          </div>
        </section>
      </div>

      {/* Transaction Detail Modal */}
      {selectedTx && (
        <div role="dialog" aria-modal="true" className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-sm">
          <div className="w-full max-w-md rounded-[26px] border border-[var(--border)] bg-[var(--surface)] p-6 text-[var(--text)] shadow-2xl space-y-4">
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
