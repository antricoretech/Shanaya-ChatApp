'use client';

import React, { useEffect, useState } from 'react';
import { Coins, Crown, Layers, Plus, RefreshCw, Save, Trash2 } from 'lucide-react';
import { adminFetch } from '../../../lib/admin-client';
import { AdminAlertBanners, AdminPageHeader } from '../_components/AdminUI';

interface CreditPack {
  id: string;
  name: string;
  description: string;
  credits: number;
  bonus_credits: number;
  price_minor: number;
  currency: string;
  sort_order: number;
  is_active: boolean;
}

interface ContentPack {
  id: string;
  title: string;
  description: string;
  credit_price: number;
  required_plan: 'Free' | 'Premium' | 'Premium Plus';
  is_active: boolean;
  media_ids: string[];
}

interface SubPlan {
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
  is_active: boolean;
  sort_order: number;
}

export default function AdminCreditsPage() {
  const [tab, setTab] = useState<'pricing' | 'packs' | 'content-packs' | 'plans'>('pricing');
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  // Pricing
  const [signupBonus, setSignupBonus] = useState(100);
  const [freeAllowance, setFreeAllowance] = useState(15);
  const [chatCost, setChatCost] = useState(1);
  const [imageCost, setImageCost] = useState(5);

  // Credit packs
  const [packs, setPacks] = useState<CreditPack[]>([]);
  const [packName, setPackName] = useState('');
  const [packDesc, setPackDesc] = useState('');
  const [packCredits, setPackCredits] = useState(50);
  const [packBonus, setPackBonus] = useState(0);
  const [packPriceMajor, setPackPriceMajor] = useState(199);
  const [packCurrency, setPackCurrency] = useState('INR');
  const [packActive, setPackActive] = useState(true);

  // Content packs
  const [contentPacks, setContentPacks] = useState<ContentPack[]>([]);
  const [cpTitle, setCpTitle] = useState('');
  const [cpDesc, setCpDesc] = useState('');
  const [cpPrice, setCpPrice] = useState(25);

  // Subscription plans
  const [plans, setPlans] = useState<SubPlan[]>([]);
  const [planCode, setPlanCode] = useState('premium');
  const [planName, setPlanName] = useState('');
  const [planDesc, setPlanDesc] = useState('');
  const [planPriceMajor, setPlanPriceMajor] = useState(399);
  const [planCurrency, setPlanCurrency] = useState('INR');
  const [planDays, setPlanDays] = useState(30);
  const [planChatAllow, setPlanChatAllow] = useState(100);
  const [planImgAllow, setPlanImgAllow] = useState(10);
  const [planMomentsAllow, setPlanMomentsAllow] = useState(10);
  const [planExclAccess, setPlanExclAccess] = useState(false);
  const [planRollover, setPlanRollover] = useState(false);
  const [planRolloverCap, setPlanRolloverCap] = useState(0);
  const [planActive, setPlanActive] = useState(false);

  const loadAll = async () => {
    setLoading(true);
    try {
      const [pricing, pk, cp, pl] = await Promise.all([
        adminFetch<{ signup_bonus_credits: number; free_message_allowance: number; chat_message_cost: number; image_request_cost: number }>('/credits/pricing'),
        adminFetch<CreditPack[]>('/credits/packs'),
        adminFetch<ContentPack[]>('/credits/content-packs'),
        adminFetch<SubPlan[]>('/credits/plans'),
      ]);
      setSignupBonus(pricing.signup_bonus_credits ?? 100);
      setFreeAllowance(pricing.free_message_allowance);
      setChatCost(pricing.chat_message_cost);
      setImageCost(pricing.image_request_cost);
      setPacks(pk);
      setContentPacks(cp);
      setPlans(pl);
    } catch (e: any) {
      setError(e?.message || 'Failed to load credit settings.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadAll();
  }, []);

  const savePricing = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError(null);
    setSuccess(null);
    try {
      await adminFetch('/credits/pricing', {
        method: 'PUT',
        body: JSON.stringify({
          signup_bonus_credits: signupBonus,
          free_message_allowance: freeAllowance,
          chat_message_cost: chatCost,
          image_request_cost: imageCost,
        }),
      });
      setSuccess('Credit pricing updated for future actions.');
    } catch (e: any) {
      setError(e?.message || 'Failed to update pricing.');
    } finally {
      setSaving(false);
    }
  };

  const createPack = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError(null);
    try {
      await adminFetch('/credits/packs', {
        method: 'POST',
        body: JSON.stringify({
          name: packName,
          description: packDesc,
          credits: packCredits,
          bonus_credits: packBonus,
          price_minor: Math.round(packPriceMajor * 100),
          currency: packCurrency,
          is_active: packActive,
          sort_order: packs.length,
        }),
      });
      setPackName('');
      setPackDesc('');
      setSuccess('Credit pack created.');
      await loadAll();
    } catch (e: any) {
      setError(e?.message || 'Failed to create credit pack.');
    } finally {
      setSaving(false);
    }
  };

  const togglePackActive = async (p: CreditPack) => {
    try {
      await adminFetch(`/credits/packs/${p.id}`, {
        method: 'PATCH',
        body: JSON.stringify({ ...p, is_active: !p.is_active }),
      });
      await loadAll();
    } catch (e: any) {
      setError(e?.message || 'Failed to update pack.');
    }
  };

  const deletePack = async (id: string) => {
    if (!window.confirm('Delete this credit pack?')) return;
    try {
      await adminFetch(`/credits/packs/${id}`, { method: 'DELETE' });
      await loadAll();
    } catch (e: any) {
      setError(e?.message || 'Failed to delete pack.');
    }
  };

  const createContentPack = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError(null);
    try {
      await adminFetch('/credits/content-packs', {
        method: 'POST',
        body: JSON.stringify({
          title: cpTitle,
          description: cpDesc,
          credit_price: cpPrice,
          required_plan: 'Free',
          is_active: true,
          media_ids: [],
        }),
      });
      setCpTitle('');
      setCpDesc('');
      setSuccess('Content pack created.');
      await loadAll();
    } catch (e: any) {
      setError(e?.message || 'Failed to create content pack.');
    } finally {
      setSaving(false);
    }
  };

  const savePlan = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError(null);
    try {
      await adminFetch('/credits/plans', {
        method: 'POST',
        body: JSON.stringify({
          code: planCode,
          name: planName,
          description: planDesc,
          price_minor: Math.round(planPriceMajor * 100),
          currency: planCurrency,
          billing_period_days: planDays,
          chat_messages_allowance: planChatAllow,
          image_requests_allowance: planImgAllow,
          moments_allowance: planMomentsAllow,
          exclusive_content_access: planExclAccess,
          included_collections: [],
          rollover_enabled: planRollover,
          rollover_cap: planRolloverCap,
          is_active: planActive,
          sort_order: plans.length,
        }),
      });
      setSuccess(`Subscription plan '${planCode}' saved.`);
      await loadAll();
    } catch (e: any) {
      setError(e?.message || 'Failed to save subscription plan.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-6">
      <AdminPageHeader
        title="Credits, Packs & Subscription Plans"
        subtitle="Configure free message allowance, chat & Image Request rates, credit packs, content packs, and subscription benefits"
      />

      <AdminAlertBanners
        error={error}
        success={success}
        onClearError={() => setError(null)}
        onClearSuccess={() => setSuccess(null)}
      />

      <div className="flex flex-wrap gap-2">
        {([
          ['pricing', 'Pricing & Allowances', Coins],
          ['packs', 'Credit Packs', Plus],
          ['content-packs', 'Content Packs', Layers],
          ['plans', 'Subscription Plans', Crown],
        ] as const).map(([key, label, Icon]) => (
          <button
            key={key}
            onClick={() => setTab(key)}
            className={`flex items-center gap-1.5 px-4 py-2 rounded-xl text-xs font-medium border transition ${
              tab === key ? 'bg-[#8F3557] text-white border-[#8F3557] shadow-sm' : 'bg-[#1d1527] text-lavender border-white/10'
            }`}
          >
            <Icon size={14} />
            <span>{label}</span>
          </button>
        ))}
      </div>

      {loading ? (
        <div className="p-8 text-center text-lavender text-xs">
          <RefreshCw className="animate-spin inline-block mr-2" size={16} /> Loading credit configuration…
        </div>
      ) : tab === 'pricing' ? (
        <form onSubmit={savePricing} className="grid gap-6 lg:grid-cols-2">
          <div className="rounded-2xl bg-[#1d1527] border border-white/10 p-6 space-y-4">
            <h2 className="font-serif text-lg text-ivory">Global Rates &amp; Free Allowance</h2>
            <div>
              <label className="block text-xs text-lavender mb-1">Initial Signup Bonus Credits (default 100)</label>
              <input
                type="number"
                min={0}
                value={signupBonus}
                onChange={(e) => setSignupBonus(Math.max(0, Number(e.target.value)))}
                className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-4 py-2 text-xs text-ivory"
              />
            </div>
            <div>
              <label className="block text-xs text-lavender mb-1">Free Messages Per Account (default 15)</label>
              <input
                type="number"
                min={0}
                value={freeAllowance}
                onChange={(e) => setFreeAllowance(Math.max(0, Number(e.target.value)))}
                className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-4 py-2 text-xs text-ivory"
              />
            </div>
            <div>
              <label className="block text-xs text-lavender mb-1">Chat Message Cost (credits, default 1)</label>
              <input
                type="number"
                min={0}
                value={chatCost}
                onChange={(e) => setChatCost(Math.max(0, Number(e.target.value)))}
                className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-4 py-2 text-xs text-ivory"
              />
            </div>
            <div>
              <label className="block text-xs text-lavender mb-1">Image Request Cost (credits, charged separately)</label>
              <input
                type="number"
                min={0}
                value={imageCost}
                onChange={(e) => setImageCost(Math.max(0, Number(e.target.value)))}
                className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-4 py-2 text-xs text-ivory"
              />
            </div>
            <button
              type="submit"
              disabled={saving}
              className="flex items-center gap-2 px-4 py-2 rounded-xl bg-blush hover:bg-blush/90 text-xs font-semibold text-midnight"
            >
              <Save size={14} />
              <span>{saving ? 'Saving…' : 'Publish Pricing Changes'}</span>
            </button>
          </div>

          <div className="rounded-2xl bg-[#1d1527] border border-white/10 p-6 space-y-3">
            <h2 className="font-serif text-lg text-ivory">User-Facing Label Preview</h2>
            <p className="text-xs text-lavender">How these rates appear to users before publishing:</p>
            <div className="rounded-xl bg-[#130f1a] border border-white/10 p-4 space-y-2 text-xs text-ivory">
              <p>• Welcome bonus: <span className="text-emerald-300">{signupBonus} credits on signup</span></p>
              <p>• Free counter: <span className="text-champagne">{freeAllowance} of {freeAllowance} free messages remaining</span></p>
              <p>• After free messages: <span className="text-blush">{chatCost} credit per message</span></p>
              <p>• Image button label: <span className="text-blush">Image Request · {imageCost} credits</span></p>
            </div>
          </div>
        </form>
      ) : tab === 'packs' ? (
        <div className="space-y-6">
          <form onSubmit={createPack} className="rounded-2xl bg-[#1d1527] border border-white/10 p-6 grid gap-4 sm:grid-cols-3">
            <input required placeholder="Pack Name (e.g. Starter 50)" value={packName} onChange={(e) => setPackName(e.target.value)} className="rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-xs text-ivory" />
            <input placeholder="Short description" value={packDesc} onChange={(e) => setPackDesc(e.target.value)} className="rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-xs text-ivory sm:col-span-2" />
            <div>
              <label className="block text-[11px] text-lavender mb-1">Credits</label>
              <input type="number" min={1} required value={packCredits} onChange={(e) => setPackCredits(Number(e.target.value))} className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-xs text-ivory" />
            </div>
            <div>
              <label className="block text-[11px] text-lavender mb-1">Bonus Credits</label>
              <input type="number" min={0} value={packBonus} onChange={(e) => setPackBonus(Number(e.target.value))} className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-xs text-ivory" />
            </div>
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="block text-[11px] text-lavender mb-1">Price</label>
                <input type="number" min={1} required value={packPriceMajor} onChange={(e) => setPackPriceMajor(Number(e.target.value))} className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-xs text-ivory" />
              </div>
              <div>
                <label className="block text-[11px] text-lavender mb-1">Currency</label>
                <input required value={packCurrency} onChange={(e) => setPackCurrency(e.target.value.toUpperCase())} className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-xs text-ivory" />
              </div>
            </div>
            <label className="flex items-center gap-2 text-xs text-ivory">
              <input type="checkbox" checked={packActive} onChange={(e) => setPackActive(e.target.checked)} />
              Active for checkout
            </label>
            <div className="sm:col-span-2 flex justify-end">
              <button type="submit" disabled={saving} className="px-4 py-2 rounded-xl bg-blush text-midnight text-xs font-semibold">Create Credit Pack</button>
            </div>
          </form>

          <div className="rounded-2xl bg-[#1d1527] border border-white/10 overflow-hidden">
            <table className="w-full text-left text-xs">
              <thead className="bg-[#171020] text-lavender font-mono border-b border-white/10">
                <tr>
                  <th className="p-4">Name</th>
                  <th className="p-4">Credits</th>
                  <th className="p-4">Price</th>
                  <th className="p-4">Status</th>
                  <th className="p-4 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/5">
                {packs.map((p) => (
                  <tr key={p.id}>
                    <td className="p-4 text-ivory font-medium">{p.name}</td>
                    <td className="p-4 text-champagne">{p.credits} {p.bonus_credits > 0 ? `+ ${p.bonus_credits} bonus` : ''}</td>
                    <td className="p-4 text-ivory">{p.currency} {(p.price_minor / 100).toFixed(2)}</td>
                    <td className="p-4">{p.is_active ? <span className="text-emerald-300">Active</span> : <span className="text-lavender">Inactive</span>}</td>
                    <td className="p-4 text-right space-x-2">
                      <button onClick={() => togglePackActive(p)} className="px-2.5 py-1 rounded-lg border border-white/10 text-xs text-ivory">
                        {p.is_active ? 'Deactivate' : 'Activate'}
                      </button>
                      <button onClick={() => deletePack(p.id)} className="p-1.5 rounded-lg text-rose"><Trash2 size={13} /></button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      ) : tab === 'content-packs' ? (
        <div className="space-y-6">
          <form onSubmit={createContentPack} className="rounded-2xl bg-[#1d1527] border border-white/10 p-6 grid gap-4 sm:grid-cols-3">
            <input required placeholder="Content Pack Title" value={cpTitle} onChange={(e) => setCpTitle(e.target.value)} className="rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-xs text-ivory" />
            <input placeholder="Description" value={cpDesc} onChange={(e) => setCpDesc(e.target.value)} className="rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-xs text-ivory" />
            <div className="flex gap-2">
              <input type="number" min={0} required value={cpPrice} onChange={(e) => setCpPrice(Number(e.target.value))} className="w-28 rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-xs text-ivory" />
              <button type="submit" disabled={saving} className="flex-1 px-4 py-2 rounded-xl bg-blush text-midnight text-xs font-semibold">Add Content Pack</button>
            </div>
          </form>
          <div className="grid gap-3 sm:grid-cols-2">
            {contentPacks.map((cp) => (
              <div key={cp.id} className="rounded-2xl bg-[#1d1527] border border-white/10 p-4 flex items-center justify-between">
                <div>
                  <p className="font-semibold text-ivory">{cp.title}</p>
                  <p className="text-xs text-lavender">{cp.credit_price} credits · {cp.media_ids.length} items</p>
                </div>
                <span className="text-xs text-emerald-300">{cp.is_active ? 'Active' : 'Inactive'}</span>
              </div>
            ))}
          </div>
        </div>
      ) : (
        <div className="space-y-6">
          <form onSubmit={savePlan} className="rounded-2xl bg-[#1d1527] border border-white/10 p-6 grid gap-4 sm:grid-cols-3">
            <input required placeholder="Code (e.g. premium)" value={planCode} onChange={(e) => setPlanCode(e.target.value)} className="rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-xs text-ivory" />
            <input required placeholder="Display Name" value={planName} onChange={(e) => setPlanName(e.target.value)} className="rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-xs text-ivory" />
            <input placeholder="Description" value={planDesc} onChange={(e) => setPlanDesc(e.target.value)} className="rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-xs text-ivory" />
            <div>
              <label className="block text-[11px] text-lavender mb-1">Price ({planCurrency})</label>
              <input type="number" min={0} value={planPriceMajor} onChange={(e) => setPlanPriceMajor(Number(e.target.value))} className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-xs text-ivory" />
            </div>
            <div>
              <label className="block text-[11px] text-lavender mb-1">Currency</label>
              <input value={planCurrency} onChange={(e) => setPlanCurrency(e.target.value.toUpperCase())} className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-xs text-ivory" />
            </div>
            <div>
              <label className="block text-[11px] text-lavender mb-1">Period (days)</label>
              <input type="number" min={1} value={planDays} onChange={(e) => setPlanDays(Number(e.target.value))} className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-xs text-ivory" />
            </div>
            <div>
              <label className="block text-[11px] text-lavender mb-1">Chat Allowance</label>
              <input type="number" min={0} value={planChatAllow} onChange={(e) => setPlanChatAllow(Number(e.target.value))} className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-xs text-ivory" />
            </div>
            <div>
              <label className="block text-[11px] text-lavender mb-1">Image Requests Allowance</label>
              <input type="number" min={0} value={planImgAllow} onChange={(e) => setPlanImgAllow(Number(e.target.value))} className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-xs text-ivory" />
            </div>
            <div>
              <label className="block text-[11px] text-lavender mb-1">Moments Allowance</label>
              <input type="number" min={0} value={planMomentsAllow} onChange={(e) => setPlanMomentsAllow(Number(e.target.value))} className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-xs text-ivory" />
            </div>
            <label className="flex items-center gap-2 text-xs text-ivory">
              <input type="checkbox" checked={planExclAccess} onChange={(e) => setPlanExclAccess(e.target.checked)} />
              Full Exclusive Content Access
            </label>
            <label className="flex items-center gap-2 text-xs text-ivory">
              <input type="checkbox" checked={planRollover} onChange={(e) => setPlanRollover(e.target.checked)} />
              Rollover (cap {planRolloverCap})
            </label>
            <label className="flex items-center gap-2 text-xs text-ivory">
              <input type="checkbox" checked={planActive} onChange={(e) => setPlanActive(e.target.checked)} />
              Active Plan
            </label>
            <div className="sm:col-span-3 flex justify-end">
              <button type="submit" disabled={saving} className="px-4 py-2 rounded-xl bg-blush text-midnight text-xs font-semibold">Save Subscription Plan</button>
            </div>
          </form>

          <div className="grid gap-4 md:grid-cols-2">
            {plans.map((p) => (
              <div key={p.code} className="rounded-2xl bg-[#1d1527] border border-white/10 p-5 space-y-2">
                <div className="flex items-center justify-between">
                  <h3 className="font-serif text-lg text-ivory">{p.name} ({p.code})</h3>
                  <span className={p.is_active ? 'text-xs text-emerald-300' : 'text-xs text-lavender'}>{p.is_active ? 'Active' : 'Inactive'}</span>
                </div>
                <p className="text-xs text-champagne">{p.currency} {(p.price_minor / 100).toFixed(2)} / {p.billing_period_days}d</p>
                <p className="text-xs text-lavender">Chat: {p.chat_messages_allowance} · Images: {p.image_requests_allowance} · Moments: {p.moments_allowance}</p>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
