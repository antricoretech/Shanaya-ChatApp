'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import { ArrowRight, Coins, CreditCard, History, RefreshCw, ShieldAlert, Sparkles } from 'lucide-react';
import { useAuth } from '../../lib/auth-context';
import { launchProviderCheckout } from '../../lib/payments-checkout';
import type { ActiveProvider, CheckoutSession, CreditPack, CreditSummary, CreditTransaction } from '../../lib/api/credits-client';

export default function CreditsPage() {
  const { user, loading: authLoading, transport } = useAuth();
  const [summary, setSummary] = useState<CreditSummary | null>(null);
  const [packs, setPacks] = useState<CreditPack[]>([]);
  const [providers, setProviders] = useState<ActiveProvider[]>([]);
  const [transactions, setTransactions] = useState<CreditTransaction[]>([]);
  const [selectedPack, setSelectedPack] = useState<CreditPack | null>(null);
  const [selectedProvider, setSelectedProvider] = useState<ActiveProvider['provider'] | ''>('');
  const [checkoutOrder, setCheckoutOrder] = useState<CheckoutSession | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [message, setMessage] = useState('');

  const loadAll = async () => {
    setLoading(true);
    setError('');
    try {
      const [packsRes, provRes] = await Promise.all([
        fetch('/api/v1/credits/packs', { cache: 'no-store' }).then((r) => r.json()),
        fetch('/api/v1/payments/providers', { cache: 'no-store' }).then((r) => r.json()),
      ]);
      setPacks(packsRes.items || []);
      const activeProvs: ActiveProvider[] = provRes.providers || [];
      setProviders(activeProvs);
      if (activeProvs.length > 0 && !selectedProvider) {
        setSelectedProvider(activeProvs[0].provider);
      }

      if (user) {
        const [sumRes, txRes] = await Promise.all([
          transport.request<CreditSummary>('/credits/summary'),
          transport.request<{ items: CreditTransaction[] }>('/credits/transactions'),
        ]);
        setSummary(sumRes);
        setTransactions(txRes.items || []);
      }
    } catch (e: any) {
      setError(e?.message || 'Could not load credits and packs.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (!authLoading) void loadAll();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [authLoading, user]);

  const startCheckout = async () => {
    if (!selectedPack || !selectedProvider) return;
    setBusy(true);
    setError('');
    setMessage('');
    try {
      const session = await transport.request<CheckoutSession>('/payments/checkout', {
        method: 'POST',
        body: {
          provider: selectedProvider,
          order_kind: 'credit_pack',
          target_id: selectedPack.id,
          return_url: `${window.location.origin}/credits`,
          idempotency_key: crypto.randomUUID(),
        },
      });
      setCheckoutOrder(session);
      await launchProviderCheckout(
        session,
        (msg) => setMessage(msg),
        () => void loadAll()
      );
    } catch (e: any) {
      setError(e?.message || 'Checkout could not be started.');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-8">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <p className="text-xs tracking-[.2em] text-rose">WALLET &amp; CREDITS</p>
          <h2 className="mt-2 font-serif text-5xl">Credits &amp; History</h2>
          <p className="muted mt-2 text-sm">
            Purchased credits never expire. Subscription allowances reset with your billing period.
          </p>
        </div>
        <button onClick={() => void loadAll()} className="btn btn-outline inline-flex items-center gap-2 text-xs">
          <RefreshCw size={15} /> Refresh
        </button>
      </div>

      {error && (
        <div role="alert" className="panel border-rose/40 p-4 text-sm text-blush">
          {error}
        </div>
      )}
      {message && (
        <div role="status" className="panel border-champagne/40 p-4 text-sm text-champagne">
          {message}
        </div>
      )}

      {!user && !authLoading ? (
        <div className="panel p-8 text-center space-y-4">
          <Coins className="mx-auto text-champagne" size={28} />
          <p className="font-serif text-2xl">Sign in to view your credit balance and purchase packs</p>
          <p className="muted text-sm">Every account starts with 15 free completed messages with Shanaya.</p>
          <Link href="/sign-in" className="btn btn-primary inline-flex items-center gap-2">
            Sign in / Create account <ArrowRight size={16} />
          </Link>
        </div>
      ) : loading ? (
        <p className="muted text-sm">Loading wallet &amp; packs…</p>
      ) : (
        <>
          {summary && (
            <div className="grid gap-5 md:grid-cols-3">
              <div className="panel p-5 space-y-1">
                <p className="text-[10px] tracking-[.16em] text-lavender">PURCHASED CREDITS (NON-EXPIRING)</p>
                <p className="text-3xl font-semibold text-champagne">{summary.balance}</p>
                <p className="text-xs text-blush">
                  {summary.free_messages_remaining > 0
                    ? `${summary.free_messages_remaining} of ${summary.free_messages_limit} free messages remaining`
                    : `${summary.chat_message_cost} credit per message · ${summary.image_request_cost} credits per Image Request`}
                </p>
              </div>
              <div className="panel p-5 space-y-1">
                <p className="text-[10px] tracking-[.16em] text-lavender">SUBSCRIPTION ALLOWANCES ({summary.subscription.plan_name.toUpperCase()})</p>
                <p className="text-sm text-ivory">
                  Chat: {summary.subscription.chat_remaining}/{summary.subscription.chat_granted} · Images:{' '}
                  {summary.subscription.image_remaining}/{summary.subscription.image_granted} · Moments:{' '}
                  {summary.subscription.moments_remaining}/{summary.subscription.moments_granted}
                </p>
                <p className="text-xs text-lavender">
                  {summary.subscription.period_end
                    ? `Resets ${new Date(summary.subscription.period_end).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' })}`
                    : 'No recurring allowance active'}
                </p>
              </div>
              <div className="panel p-5 space-y-2">
                <p className="text-[10px] tracking-[.16em] text-lavender">RATES</p>
                <p className="text-sm text-ivory">Chat Message: {summary.chat_message_cost} credit</p>
                <p className="text-sm text-ivory">Image Request: {summary.image_request_cost} credits</p>
              </div>
            </div>
          )}

          {/* Credit Packs */}
          <section className="space-y-4">
            <h3 className="font-serif text-3xl">Available Credit Packs</h3>
            {packs.length === 0 ? (
              <div className="panel p-6 text-sm text-lavender">
                No credit packs are currently configured or active.
              </div>
            ) : (
              <div className="grid gap-5 md:grid-cols-3">
                {packs.map((pack) => {
                  const selected = selectedPack?.id === pack.id;
                  return (
                    <div
                      key={pack.id}
                      className={`panel flex flex-col justify-between p-6 transition ${
                        selected ? 'border-blush ring-1 ring-blush/40' : ''
                      }`}
                    >
                      <div className="space-y-2">
                        <div className="flex items-center justify-between">
                          <h4 className="font-serif text-2xl">{pack.name}</h4>
                          <Sparkles size={16} className="text-champagne" />
                        </div>
                        <p className="text-2xl font-semibold text-champagne">
                          {pack.credits} Credits{pack.bonus_credits > 0 ? ` + ${pack.bonus_credits} Bonus` : ''}
                        </p>
                        {pack.description && <p className="muted text-xs">{pack.description}</p>}
                        <p className="pt-2 text-lg font-medium text-ivory">
                          {pack.currency} {(pack.price_minor / 100).toFixed(2)}
                        </p>
                      </div>
                      <button
                        type="button"
                        onClick={() => setSelectedPack(pack)}
                        className={`mt-5 btn ${selected ? 'btn-primary' : 'btn-outline'} w-full`}
                      >
                        {selected ? 'Selected' : 'Select pack'}
                      </button>
                    </div>
                  );
                })}
              </div>
            )}
          </section>

          {/* Checkout Provider Selection */}
          {selectedPack && (
            <section className="panel p-6 space-y-4">
              <h3 className="font-serif text-2xl">Checkout Summary</h3>
              <div className="flex flex-wrap items-center justify-between gap-4 border-b border-white/10 pb-4 text-sm">
                <span>
                  {selectedPack.name} ({selectedPack.total_credits} total credits)
                </span>
                <span className="font-semibold text-champagne">
                  Final Amount: {selectedPack.currency} {(selectedPack.price_minor / 100).toFixed(2)}
                </span>
              </div>

              {providers.length === 0 ? (
                <div className="flex items-center gap-3 rounded-xl border border-amber-400/30 bg-amber-500/10 p-4 text-xs text-amber-200">
                  <ShieldAlert size={18} />
                  <span>
                    Purchases are currently unavailable because no payment provider is active and validated by an administrator.
                  </span>
                </div>
              ) : (
                <div className="space-y-4">
                  <div className="flex flex-wrap gap-3">
                    {providers.map((p) => (
                      <button
                        key={p.provider}
                        type="button"
                        onClick={() => setSelectedProvider(p.provider)}
                        className={`flex items-center gap-2 rounded-xl border px-4 py-2.5 text-xs font-medium capitalize ${
                          selectedProvider === p.provider
                            ? 'border-blush bg-blush/20 text-ivory'
                            : 'border-white/10 bg-[#17131E] text-lavender'
                        }`}
                      >
                        <CreditCard size={14} />
                        {p.provider} ({p.mode})
                      </button>
                    ))}
                  </div>
                  <button
                    type="button"
                    disabled={busy || !selectedProvider}
                    onClick={() => void startCheckout()}
                    className="btn btn-primary inline-flex items-center gap-2"
                  >
                    {busy ? 'Creating Order…' : `Pay ${selectedPack.currency} ${(selectedPack.price_minor / 100).toFixed(2)}`}
                    <ArrowRight size={16} />
                  </button>
                  {checkoutOrder && (
                    <p className="text-xs text-lavender">
                      Order Reference: <span className="font-mono text-ivory">{checkoutOrder.order_id}</span> · Status:{' '}
                      <span className="text-champagne">{checkoutOrder.status}</span>
                    </p>
                  )}
                </div>
              )}
            </section>
          )}

          {/* Transaction History */}
          <section className="space-y-4">
            <div className="flex items-center gap-2">
              <History size={18} className="text-rose" />
              <h3 className="font-serif text-3xl">Transaction History</h3>
            </div>
            <div className="panel overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-white/10 text-lavender font-mono">
                  <tr>
                    <th className="p-4">Date</th>
                    <th className="p-4">Action</th>
                    <th className="p-4">Source</th>
                    <th className="p-4">Credit Change</th>
                    <th className="p-4">Status</th>
                    <th className="p-4">Balance</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-white/5">
                  {transactions.length === 0 ? (
                    <tr>
                      <td colSpan={6} className="p-6 text-center text-lavender">
                        No credit transactions yet.
                      </td>
                    </tr>
                  ) : (
                    transactions.map((tx) => (
                      <tr key={tx.id}>
                        <td className="p-4 text-lavender">
                          {new Date(tx.created_at).toLocaleString('en-IN', {
                            day: 'numeric',
                            month: 'short',
                            hour: '2-digit',
                            minute: '2-digit',
                          })}
                        </td>
                        <td className="p-4 text-ivory">
                          <div>{tx.action_type.replaceAll('_', ' ')}</div>
                          {tx.reason && <div className="text-[11px] text-lavender">{tx.reason}</div>}
                        </td>
                        <td className="p-4 text-lavender">{tx.source.replaceAll('_', ' ')}</td>
                        <td className={`p-4 font-semibold ${tx.amount > 0 ? 'text-emerald-300' : tx.amount < 0 ? 'text-blush' : 'text-lavender'}`}>
                          {tx.amount > 0 ? `+${tx.amount}` : tx.amount}
                        </td>
                        <td className="p-4 font-mono text-champagne">{tx.status}</td>
                        <td className="p-4 font-mono text-ivory">{tx.resulting_balance}</td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </section>
        </>
      )}
    </div>
  );
}
