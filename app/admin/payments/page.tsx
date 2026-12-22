'use client';

import React, { useEffect, useState } from 'react';
import { CheckCircle2, CreditCard, RefreshCw, ShieldAlert, TestTube2 } from 'lucide-react';
import { adminFetch } from '../../../lib/admin-client';
import { AdminAlertBanners, AdminPageHeader, AdminSelect } from '../_components/AdminUI';

interface ProviderState {
  provider: 'razorpay' | 'paypal' | 'cashfree';
  is_active: boolean;
  mode: 'test' | 'live';
  merchant_or_client_id: string;
  has_secret: boolean;
  masked_secret: string | null;
  has_webhook_secret: boolean;
  masked_webhook_secret: string | null;
  supported_currencies: string[];
  last_validated_at: string | null;
  last_validation_status: string | null;
  last_validation_message: string | null;
  pending_orders: number;
}

interface OrderRow {
  id: string;
  email: string;
  provider: string;
  order_kind: string;
  target_id: string;
  amount_minor: number;
  currency: string;
  status: string;
  provider_order_id: string | null;
  provider_payment_id: string | null;
  created_at: string;
}

export default function AdminPaymentsPage() {
  const [providers, setProviders] = useState<ProviderState[]>([]);
  const [orders, setOrders] = useState<OrderRow[]>([]);
  const [orderStatusFilter, setOrderStatusFilter] = useState<string>('all');
  const [drafts, setDrafts] = useState<Record<string, { mode: 'test' | 'live'; id: string; secret: string; webhookSecret: string; currencies: string; active: boolean }>>({});
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  const loadAll = async () => {
    setLoading(true);
    try {
      const [provRes, ordRes] = await Promise.all([
        adminFetch<{ providers: ProviderState[] }>('/payments/providers'),
        adminFetch<{ items: OrderRow[] }>('/payments/orders'),
      ]);
      setProviders(provRes.providers);
      setOrders(ordRes.items);
      const next: typeof drafts = {};
      for (const p of provRes.providers) {
        next[p.provider] = {
          mode: p.mode,
          id: p.merchant_or_client_id,
          secret: '',
          webhookSecret: '',
          currencies: p.supported_currencies.join(', '),
          active: p.is_active,
        };
      }
      setDrafts(next);
    } catch (e: any) {
      setError(e?.message || 'Failed to load payment providers.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadAll();
  }, []);

  const saveProvider = async (p: ProviderState, nextActive?: boolean) => {
    const d = drafts[p.provider];
    if (!d) return;
    const targetActive = nextActive !== undefined ? nextActive : d.active;
    let confirmDisable = false;
    if (p.is_active && !targetActive && p.pending_orders > 0) {
      confirmDisable = window.confirm(
        `${p.provider.toUpperCase()} has ${p.pending_orders} pending order(s). Disable new checkouts? Webhooks for pending orders will stay active.`
      );
      if (!confirmDisable) return;
    }
    setBusy(p.provider);
    setError(null);
    setSuccess(null);
    try {
      await adminFetch(`/payments/providers/${p.provider}`, {
        method: 'PUT',
        body: JSON.stringify({
          is_active: targetActive,
          mode: d.mode,
          merchant_or_client_id: d.id,
          secret: d.secret || null,
          webhook_secret: d.webhookSecret || null,
          supported_currencies: d.currencies.split(',').map((s) => s.trim().toUpperCase()).filter(Boolean),
          confirm_disable_with_pending: confirmDisable,
        }),
      });
      setSuccess(`${p.provider.toUpperCase()} configuration saved.`);
      await loadAll();
    } catch (e: any) {
      setError(e?.message || `Failed to save ${p.provider}.`);
    } finally {
      setBusy(null);
    }
  };

  const testProvider = async (provider: string) => {
    setBusy(`test:${provider}`);
    setError(null);
    setSuccess(null);
    try {
      const res = await adminFetch<{ valid: boolean; message: string }>(`/payments/providers/${provider}/test`, {
        method: 'POST',
      });
      if (res.valid) setSuccess(res.message);
      else setError(res.message);
      await loadAll();
    } catch (e: any) {
      setError(e?.message || 'Validation failed.');
    } finally {
      setBusy(null);
    }
  };

  return (
    <div className="space-y-6">
      <AdminPageHeader
        title="Payment Providers & Orders"
        subtitle="Configure Razorpay, PayPal, and Cashfree credentials securely with independent active/inactive controls"
      />

      <AdminAlertBanners
        error={error}
        success={success}
        onClearError={() => setError(null)}
        onClearSuccess={() => setSuccess(null)}
      />

      {loading ? (
        <div className="p-8 text-center text-lavender text-xs">
          <RefreshCw className="animate-spin inline-block mr-2" size={16} /> Loading providers…
        </div>
      ) : (
        <div className="grid gap-6 lg:grid-cols-3">
          {providers.map((p) => {
            const d = drafts[p.provider];
            if (!d) return null;
            return (
              <div key={p.provider} className="rounded-2xl bg-[#1d1527] border border-white/10 p-5 space-y-4">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <CreditCard size={18} className="text-blush" />
                    <h2 className="font-serif text-lg text-ivory capitalize">{p.provider}</h2>
                  </div>
                  <span className={`px-2 py-0.5 rounded-full text-[10px] font-mono uppercase ${p.is_active ? 'bg-emerald-500/20 text-emerald-300' : 'bg-white/10 text-lavender'}`}>
                    {p.is_active ? 'Active' : 'Inactive'}
                  </span>
                </div>

                <div className="text-[11px] text-lavender space-y-1">
                  <p>Validation: {p.last_validation_status === 'valid' ? <span className="text-emerald-300 inline-flex items-center gap-1"><CheckCircle2 size={11} /> Valid</span> : <span className="text-amber-300 inline-flex items-center gap-1"><ShieldAlert size={11} /> {p.last_validation_status || 'Not tested'}</span>}</p>
                  {p.last_validation_message && <p className="text-lavender/80">{p.last_validation_message}</p>}
                  {p.pending_orders > 0 && <p className="text-champagne">Pending orders: {p.pending_orders}</p>}
                </div>

                <div className="space-y-3 text-xs">
                  <div>
                    <label className="block text-[11px] text-lavender mb-1">Mode</label>
                    <AdminSelect
                      ariaLabel={`${p.provider} mode`}
                      value={d.mode}
                      onChange={(val) => setDrafts((prev) => ({ ...prev, [p.provider]: { ...d, mode: val as 'test' | 'live' } }))}
                      options={[
                        { value: 'test', label: 'Test / Sandbox' },
                        { value: 'live', label: 'Live Production' },
                      ]}
                    />
                  </div>
                  <div>
                    <label className="block text-[11px] text-lavender mb-1">Merchant / Client / Key ID</label>
                    <input
                      value={d.id}
                      onChange={(e) => setDrafts((prev) => ({ ...prev, [p.provider]: { ...d, id: e.target.value } }))}
                      placeholder="Enter public ID"
                      className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-xs text-ivory"
                    />
                  </div>
                  <div>
                    <label className="block text-[11px] text-lavender mb-1">API Secret {p.masked_secret ? `(${p.masked_secret})` : ''}</label>
                    <input
                      type="password"
                      value={d.secret}
                      onChange={(e) => setDrafts((prev) => ({ ...prev, [p.provider]: { ...d, secret: e.target.value } }))}
                      placeholder={p.has_secret ? 'Leave blank to keep saved secret' : 'Enter secret'}
                      className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-xs text-ivory"
                    />
                  </div>
                  <div>
                    <label className="block text-[11px] text-lavender mb-1">Webhook Secret / ID {p.masked_webhook_secret ? `(${p.masked_webhook_secret})` : ''}</label>
                    <input
                      type="password"
                      value={d.webhookSecret}
                      onChange={(e) => setDrafts((prev) => ({ ...prev, [p.provider]: { ...d, webhookSecret: e.target.value } }))}
                      placeholder={p.has_webhook_secret ? 'Leave blank to keep saved secret' : 'Enter webhook secret'}
                      className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-xs text-ivory"
                    />
                  </div>
                  <div>
                    <label className="block text-[11px] text-lavender mb-1">Currencies (comma-separated)</label>
                    <input
                      value={d.currencies}
                      onChange={(e) => setDrafts((prev) => ({ ...prev, [p.provider]: { ...d, currencies: e.target.value } }))}
                      className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-xs text-ivory"
                    />
                  </div>
                </div>

                <div className="flex flex-wrap gap-2 pt-1">
                  <button
                    onClick={() => saveProvider(p)}
                    disabled={busy === p.provider}
                    className="flex-1 px-3 py-2 rounded-xl bg-white/10 hover:bg-white/15 text-xs text-ivory font-medium"
                  >
                    Save
                  </button>
                  <button
                    onClick={() => testProvider(p.provider)}
                    disabled={busy === `test:${p.provider}`}
                    className="px-3 py-2 rounded-xl border border-white/10 text-xs text-champagne inline-flex items-center gap-1"
                  >
                    <TestTube2 size={13} /> Test
                  </button>
                  <button
                    onClick={() => saveProvider(p, !p.is_active)}
                    disabled={busy === p.provider}
                    className={`px-3 py-2 rounded-xl text-xs font-semibold ${p.is_active ? 'bg-rose/20 text-rose' : 'bg-emerald-500/20 text-emerald-300'}`}
                  >
                    {p.is_active ? 'Disable' : 'Activate'}
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Orders & Disputes Table */}
      <section className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="font-serif text-lg text-ivory">Recent Payment Orders &amp; Disputes ({orders.length})</h2>
          <div className="flex flex-wrap gap-1.5">
            {['all', 'pending', 'paid', 'failed', 'refunded', 'disputed'].map((st) => (
              <button
                key={st}
                type="button"
                onClick={() => setOrderStatusFilter(st)}
                className={`px-2.5 py-1 rounded-lg text-[11px] font-mono uppercase border ${
                  orderStatusFilter === st
                    ? 'border-[#8F3557] bg-[#8F3557] text-white shadow-sm'
                    : 'border-white/10 bg-[#1d1527] text-lavender'
                }`}
              >
                {st}
              </button>
            ))}
          </div>
        </div>
        <div className="rounded-2xl bg-[#1d1527] border border-white/10 overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-[#171020] text-lavender font-mono border-b border-white/10">
              <tr>
                <th className="p-4">User</th>
                <th className="p-4">Transaction ID</th>
                <th className="p-4">Provider</th>
                <th className="p-4">Item</th>
                <th className="p-4">Amount</th>
                <th className="p-4">Status</th>
                <th className="p-4">Date</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-white/5">
              {orders.filter((o) => orderStatusFilter === 'all' || o.status === orderStatusFilter).length === 0 ? (
                <tr><td colSpan={7} className="p-6 text-center text-lavender">No matching payment orders.</td></tr>
              ) : (
                orders
                  .filter((o) => orderStatusFilter === 'all' || o.status === orderStatusFilter)
                  .map((o) => (
                  <tr key={o.id}>
                    <td className="p-4 text-ivory">{o.email}</td>
                    <td className="p-4 font-mono text-ivory/90">{o.provider_payment_id || o.provider_order_id || o.id.slice(0, 12)}</td>
                    <td className="p-4 text-champagne uppercase font-mono">{o.provider}</td>
                    <td className="p-4 text-lavender">{o.order_kind} · {o.target_id.slice(0, 12)}</td>
                    <td className="p-4 text-ivory">{o.currency} {(o.amount_minor / 100).toFixed(2)}</td>
                    <td className="p-4 font-mono">{o.status}</td>
                    <td className="p-4 text-lavender/70">{new Date(o.created_at).toLocaleString()}</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
