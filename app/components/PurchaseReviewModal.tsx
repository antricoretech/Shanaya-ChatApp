'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import { CheckCircle2, CreditCard, RefreshCw, ShieldAlert, ShieldCheck, X } from 'lucide-react';
import { useAuth } from '../../lib/auth-context';
import { launchProviderCheckout } from '../../lib/payments-checkout';
import type { ActiveProvider, CheckoutSession } from '../../lib/api/credits-client';

interface CheckoutQuote {
  order_kind: 'credit_pack' | 'subscription';
  target_id: string;
  title: string;
  description: string;
  benefits: string[];
  base_amount_minor: number;
  tax_amount_minor: number;
  fee_amount_minor: number;
  final_amount_minor: number;
  currency: string;
  billing_interval: string;
  renewal_terms: string;
  refund_summary: string;
  available_providers: ActiveProvider[];
}

function formatMinorPrice(minor: number, currency: string) {
  const major = minor / 100;
  try {
    return new Intl.NumberFormat('en-IN', { style: 'currency', currency }).format(major);
  } catch {
    return `${currency} ${major.toFixed(2)}`;
  }
}

export function PurchaseReviewModal({
  open,
  orderKind,
  targetId,
  returnPath,
  onClose,
  onCompleted,
}: {
  open: boolean;
  orderKind: 'credit_pack' | 'subscription';
  targetId: string | null;
  returnPath: string;
  onClose: () => void;
  onCompleted: (message: string) => void;
}) {
  const { transport } = useAuth();
  const [quote, setQuote] = useState<CheckoutQuote | null>(null);
  const [loading, setLoading] = useState(false);
  const [busy, setBusy] = useState(false);
  const [provider, setProvider] = useState<ActiveProvider['provider'] | ''>('');
  const [error, setError] = useState('');
  const [statusMessage, setStatusMessage] = useState('');
  const [idempotencyKey, setIdempotencyKey] = useState('');

  useEffect(() => {
    if (!open || !targetId) return;
    setIdempotencyKey(crypto.randomUUID());
    setLoading(true);
    setError('');
    setStatusMessage('');
    setQuote(null);
    transport
      .request<CheckoutQuote>('/payments/quote', {
        method: 'POST',
        body: { order_kind: orderKind, target_id: targetId },
      })
      .then((res) => {
        setQuote(res);
        setProvider(res.available_providers[0]?.provider ?? '');
      })
      .catch((err: any) => {
        setError(err?.message || 'Unable to load purchase quote right now.');
      })
      .finally(() => setLoading(false));
  }, [open, orderKind, targetId, transport]);

  if (!open || !targetId) return null;

  const confirmCheckout = async () => {
    if (!quote || !provider || busy) return;
    setBusy(true);
    setError('');
    setStatusMessage('');
    try {
      const session = await transport.request<CheckoutSession>('/payments/checkout', {
        method: 'POST',
        body: {
          provider,
          order_kind: orderKind,
          target_id: targetId,
          return_url: `${window.location.origin}${returnPath}`,
          idempotency_key: idempotencyKey || crypto.randomUUID(),
        },
      });
      await launchProviderCheckout(
        session,
        (msg) => {
          setStatusMessage(msg);
        },
        () => {
          onCompleted('Payment confirmation received. Updating your account.');
          onClose();
        }
      );
    } catch (err: any) {
      setError(err?.message || 'Checkout could not be initiated.');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label="Purchase review"
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-sm"
    >
      <div className="max-h-[90vh] w-full max-w-lg overflow-y-auto rounded-[28px] border border-[var(--border)] bg-[var(--surface)] p-6 text-[var(--text)] shadow-2xl space-y-4">
        <div className="flex items-center justify-between border-b border-[var(--border)] pb-3">
          <div>
            <p className="text-[11px] font-medium uppercase tracking-[0.18em] text-[var(--accent)]">
              Purchase Review
            </p>
            <h3 className="font-serif text-xl font-semibold text-[var(--text)]">
              {quote?.title || 'Loading offer…'}
            </h3>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close purchase review"
            className="grid h-9 w-9 place-items-center rounded-full border border-[var(--border)] bg-[var(--raised)] text-[var(--muted)] hover:text-[var(--text)]"
          >
            <X size={16} />
          </button>
        </div>

        {loading ? (
          <div className="flex items-center justify-center gap-2 py-10 text-xs text-[var(--muted)]">
            <RefreshCw size={16} className="animate-spin text-[var(--accent)]" />
            <span>Verifying server pricing and provider availability…</span>
          </div>
        ) : error && !quote ? (
          <div className="rounded-2xl border border-rose-500/30 bg-rose-500/10 p-4 text-xs text-rose-500 dark:text-rose-200">
            {error}
          </div>
        ) : quote ? (
          <>
            <p className="text-xs leading-relaxed text-[var(--muted)]">{quote.description}</p>

            {/* Benefits */}
            <div className="rounded-2xl border border-[var(--border)] bg-[var(--raised)] p-4 space-y-2">
              <p className="text-[11px] font-semibold uppercase tracking-wider text-[var(--muted)]">
                Included Benefits
              </p>
              <ul className="space-y-1.5 text-xs text-[var(--text)]">
                {quote.benefits.map((b) => (
                  <li key={b} className="flex items-center gap-2">
                    <CheckCircle2 size={13} className="shrink-0 text-[var(--accent)]" />
                    <span>{b}</span>
                  </li>
                ))}
              </ul>
            </div>

            {/* Price Breakdown */}
            <div className="rounded-2xl border border-[var(--border)] bg-[var(--raised)] p-4 space-y-1.5 text-xs">
              <div className="flex justify-between text-[var(--muted)]">
                <span>Subtotal ({quote.billing_interval === 'one_time' ? 'One-time' : quote.billing_interval})</span>
                <span>{formatMinorPrice(quote.base_amount_minor, quote.currency)}</span>
              </div>
              <div className="flex justify-between text-[var(--muted)]">
                <span>Taxes &amp; fees</span>
                <span>{formatMinorPrice(quote.tax_amount_minor + quote.fee_amount_minor, quote.currency)}</span>
              </div>
              <div className="flex justify-between border-t border-[var(--border)] pt-2 text-sm font-semibold text-[var(--text)]">
                <span>Final Payable Amount</span>
                <span>{formatMinorPrice(quote.final_amount_minor, quote.currency)}</span>
              </div>
            </div>

            {/* Terms & Digital Disclosure */}
            <div className="space-y-1.5 rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-3.5 text-[11px] leading-relaxed text-[var(--muted)]">
              <p><strong className="text-[var(--text)]">Renewal &amp; Validity:</strong> {quote.renewal_terms}</p>
              <p><strong className="text-[var(--text)]">Refunds:</strong> {quote.refund_summary}</p>
              <p>
                Shanaya is a fictional AI digital companion service. Digital credits and unlocks are granted only after verified payment confirmation.{' '}
                <Link href="/legal/terms" className="text-[var(--accent)] underline">Terms</Link> ·{' '}
                <Link href="/legal/refund-policy" className="text-[var(--accent)] underline">Refund Policy</Link> ·{' '}
                <Link href="/legal/digital-delivery" className="text-[var(--accent)] underline">Digital Delivery</Link>
              </p>
            </div>

            {/* Payment Provider Selection */}
            {quote.available_providers.length === 0 ? (
              <div className="flex items-start gap-2.5 rounded-2xl border border-amber-500/30 bg-amber-500/10 p-3.5 text-xs text-amber-700 dark:text-amber-200">
                <ShieldAlert size={16} className="mt-0.5 shrink-0" />
                <span>Purchases are currently unavailable because no payment providers are active.</span>
              </div>
            ) : (
              <div className="space-y-2">
                <label className="block text-xs font-medium text-[var(--text)]">Select Payment Method</label>
                <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
                  {quote.available_providers.map((p) => (
                    <button
                      key={p.provider}
                      type="button"
                      onClick={() => setProvider(p.provider)}
                      className={`flex items-center justify-center gap-1.5 rounded-xl border px-3 py-2.5 text-xs font-medium capitalize transition ${
                        provider === p.provider
                          ? 'border-[var(--accent)] bg-[var(--accent)]/15 text-[var(--text)]'
                          : 'border-[var(--border)] bg-[var(--raised)] text-[var(--muted)]'
                      }`}
                    >
                      <CreditCard size={13} />
                      <span>{p.provider}</span>
                      {p.mode === 'test' && <span className="text-[10px] opacity-75">(Test)</span>}
                    </button>
                  ))}
                </div>
              </div>
            )}

            {statusMessage && (
              <div className="rounded-xl border border-emerald-500/30 bg-emerald-500/10 p-3 text-xs text-emerald-700 dark:text-emerald-200">
                {statusMessage}
              </div>
            )}
            {error && (
              <div className="rounded-xl border border-rose-500/30 bg-rose-500/10 p-3 text-xs text-rose-500 dark:text-rose-200">
                {error}
              </div>
            )}

            <div className="flex items-center justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={onClose}
                className="rounded-full border border-[var(--border)] bg-[var(--raised)] px-4 py-2 text-xs font-medium text-[var(--text)]"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={busy || quote.available_providers.length === 0 || !provider}
                onClick={() => void confirmCheckout()}
                className="inline-flex items-center gap-2 rounded-full bg-[var(--accent)] px-5 py-2 text-xs font-semibold text-[var(--accent-ink)] shadow transition hover:brightness-110 disabled:opacity-45"
              >
                <ShieldCheck size={14} />
                <span>{busy ? 'Starting Checkout…' : `Pay ${formatMinorPrice(quote.final_amount_minor, quote.currency)}`}</span>
              </button>
            </div>
          </>
        ) : null}
      </div>
    </div>
  );
}
