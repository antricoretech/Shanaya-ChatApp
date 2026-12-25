'use client';

import React, { useEffect, useState } from 'react';
import { CheckCircle, Coins, CreditCard, Crown, Image as ImageIcon, Layers, Pencil, Plus, RefreshCw, Save, Trash2, Video, X } from 'lucide-react';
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

interface MembershipPlan {
  key: string;
  name: string;
  price_inr: number;
  photos_per_month: number;
  videos_per_month: number;
  perks: string[];
}

export default function AdminCreditsPage() {
  const [tab, setTab] = useState<'pricing' | 'packs' | 'content-packs' | 'plans' | 'membership'>('pricing');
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
  const [editingPackId, setEditingPackId] = useState<string | null>(null);
  const [packName, setPackName] = useState('');
  const [packDesc, setPackDesc] = useState('');
  const [packCredits, setPackCredits] = useState(50);
  const [packBonus, setPackBonus] = useState(0);
  const [packPriceMajor, setPackPriceMajor] = useState(199);
  const [packCurrency, setPackCurrency] = useState('INR');
  const [packActive, setPackActive] = useState(true);

  // Content packs
  const [contentPacks, setContentPacks] = useState<ContentPack[]>([]);
  const [editingContentPackId, setEditingContentPackId] = useState<string | null>(null);
  const [cpTitle, setCpTitle] = useState('');
  const [cpDesc, setCpDesc] = useState('');
  const [cpPrice, setCpPrice] = useState(25);
  const [cpRequiredPlan, setCpRequiredPlan] = useState<'Free' | 'Shanaya Plus' | 'Premium' | 'Premium Plus'>('Free');
  const [cpActive, setCpActive] = useState(true);

  // Subscription plans
  const [plans, setPlans] = useState<SubPlan[]>([]);
  const [editingPlanCode, setEditingPlanCode] = useState<string | null>(null);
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
  const [planActive, setPlanActive] = useState(true);

  // Membership quotas & entitlements
  const [membershipPlans, setMembershipPlans] = useState<MembershipPlan[]>([]);
  const [editMembershipPlan, setEditMembershipPlan] = useState<MembershipPlan | null>(null);
  const [mPriceInr, setMPriceInr] = useState(0);
  const [mPhotos, setMPhotos] = useState(0);
  const [mVideos, setMVideos] = useState(0);

  const loadAll = async () => {
    setLoading(true);
    try {
      const [pricing, pk, cp, pl, mp] = await Promise.all([
        adminFetch<{ signup_bonus_credits: number; free_message_allowance: number; chat_message_cost: number; image_request_cost: number }>('/credits/pricing'),
        adminFetch<CreditPack[]>('/credits/packs'),
        adminFetch<ContentPack[]>('/credits/content-packs'),
        adminFetch<SubPlan[]>('/credits/plans'),
        adminFetch<{ plans: MembershipPlan[] }>('/membership/plans').catch(() => ({ plans: [] as MembershipPlan[] })),
      ]);
      setSignupBonus(pricing.signup_bonus_credits ?? 100);
      setFreeAllowance(pricing.free_message_allowance);
      setChatCost(pricing.chat_message_cost);
      setImageCost(pricing.image_request_cost);
      setPacks(pk);
      setContentPacks(cp);
      setPlans(pl);
      setMembershipPlans(mp.plans || []);
    } catch (e: any) {
      setError(e?.message || 'Failed to load credit settings.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (typeof window !== 'undefined') {
      const qTab = new URLSearchParams(window.location.search).get('tab');
      if (qTab === 'pricing' || qTab === 'packs' || qTab === 'content-packs' || qTab === 'plans' || qTab === 'membership') {
        setTab(qTab);
      }
    }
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

  const resetPackForm = () => {
    setEditingPackId(null);
    setPackName('');
    setPackDesc('');
    setPackCredits(50);
    setPackBonus(0);
    setPackPriceMajor(199);
    setPackCurrency('INR');
    setPackActive(true);
  };

  const startEditPack = (p: CreditPack) => {
    setEditingPackId(p.id);
    setPackName(p.name);
    setPackDesc(p.description || '');
    setPackCredits(p.credits);
    setPackBonus(p.bonus_credits);
    setPackPriceMajor(Number((p.price_minor / 100).toFixed(2)));
    setPackCurrency(p.currency || 'INR');
    setPackActive(p.is_active);
  };

  const createPack = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError(null);
    setSuccess(null);
    try {
      const payload = {
        name: packName,
        description: packDesc,
        credits: packCredits,
        bonus_credits: packBonus,
        price_minor: Math.round(packPriceMajor * 100),
        currency: packCurrency,
        is_active: packActive,
        sort_order: editingPackId
          ? packs.find((pk) => pk.id === editingPackId)?.sort_order ?? packs.length
          : packs.length,
      };
      if (editingPackId) {
        await adminFetch(`/credits/packs/${editingPackId}`, {
          method: 'PATCH',
          body: JSON.stringify(payload),
        });
        setSuccess(`Credit pack '${packName}' updated.`);
      } else {
        await adminFetch('/credits/packs', {
          method: 'POST',
          body: JSON.stringify(payload),
        });
        setSuccess('Credit pack created.');
      }
      resetPackForm();
      await loadAll();
    } catch (e: any) {
      setError(e?.message || 'Failed to save credit pack.');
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

  const resetContentPackForm = () => {
    setEditingContentPackId(null);
    setCpTitle('');
    setCpDesc('');
    setCpPrice(25);
    setCpRequiredPlan('Free');
    setCpActive(true);
  };

  const startEditContentPack = (cp: ContentPack) => {
    setEditingContentPackId(cp.id);
    setCpTitle(cp.title);
    setCpDesc(cp.description || '');
    setCpPrice(cp.credit_price);
    setCpRequiredPlan(cp.required_plan || 'Free');
    setCpActive(cp.is_active);
  };

  const createContentPack = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError(null);
    setSuccess(null);
    try {
      const existing = editingContentPackId
        ? contentPacks.find((c) => c.id === editingContentPackId)
        : null;
      const payload = {
        title: cpTitle,
        description: cpDesc,
        credit_price: cpPrice,
        required_plan: cpRequiredPlan,
        is_active: cpActive,
        media_ids: existing?.media_ids ?? [],
      };
      if (editingContentPackId) {
        await adminFetch(`/credits/content-packs/${editingContentPackId}`, {
          method: 'PATCH',
          body: JSON.stringify(payload),
        });
        setSuccess(`Content pack '${cpTitle}' updated.`);
      } else {
        await adminFetch('/credits/content-packs', {
          method: 'POST',
          body: JSON.stringify(payload),
        });
        setSuccess('Content pack created.');
      }
      resetContentPackForm();
      await loadAll();
    } catch (e: any) {
      setError(e?.message || 'Failed to save content pack.');
    } finally {
      setSaving(false);
    }
  };

  const toggleContentPackActive = async (cp: ContentPack) => {
    try {
      await adminFetch(`/credits/content-packs/${cp.id}`, {
        method: 'PATCH',
        body: JSON.stringify({ ...cp, is_active: !cp.is_active }),
      });
      await loadAll();
    } catch (e: any) {
      setError(e?.message || 'Failed to update content pack.');
    }
  };

  const deleteContentPack = async (id: string) => {
    if (!window.confirm('Delete this content pack?')) return;
    try {
      await adminFetch(`/credits/content-packs/${id}`, { method: 'DELETE' });
      await loadAll();
    } catch (e: any) {
      setError(e?.message || 'Failed to delete content pack.');
    }
  };

  const resetPlanForm = () => {
    setEditingPlanCode(null);
    setPlanCode('premium');
    setPlanName('');
    setPlanDesc('');
    setPlanPriceMajor(399);
    setPlanCurrency('INR');
    setPlanDays(30);
    setPlanChatAllow(100);
    setPlanImgAllow(10);
    setPlanMomentsAllow(10);
    setPlanExclAccess(false);
    setPlanRollover(false);
    setPlanRolloverCap(0);
    setPlanActive(true);
  };

  const startEditPlan = (p: SubPlan) => {
    setEditingPlanCode(p.code);
    setPlanCode(p.code);
    setPlanName(p.name);
    setPlanDesc(p.description || '');
    setPlanPriceMajor(Number((p.price_minor / 100).toFixed(2)));
    setPlanCurrency(p.currency || 'INR');
    setPlanDays(p.billing_period_days);
    setPlanChatAllow(p.chat_messages_allowance);
    setPlanImgAllow(p.image_requests_allowance);
    setPlanMomentsAllow(p.moments_allowance);
    setPlanExclAccess(p.exclusive_content_access);
    setPlanRollover(p.rollover_enabled);
    setPlanRolloverCap(p.rollover_cap);
    setPlanActive(p.is_active);
  };

  const toggleSubPlanActive = async (p: SubPlan) => {
    try {
      await adminFetch('/credits/plans', {
        method: 'POST',
        body: JSON.stringify({ ...p, is_active: !p.is_active }),
      });
      setSuccess(`Subscription plan '${p.name}' ${p.is_active ? 'deactivated' : 'activated'}.`);
      await loadAll();
    } catch (e: any) {
      setError(e?.message || 'Failed to toggle subscription plan.');
    }
  };

  const savePlan = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError(null);
    setSuccess(null);
    try {
      const existing = plans.find((pl) => pl.code === planCode);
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
          included_collections: existing?.included_collections ?? [],
          rollover_enabled: planRollover,
          rollover_cap: planRolloverCap,
          is_active: planActive,
          sort_order: existing?.sort_order ?? plans.length,
        }),
      });
      setSuccess(`Subscription plan '${planCode}' saved.`);
      resetPlanForm();
      await loadAll();
    } catch (e: any) {
      setError(e?.message || 'Failed to save subscription plan.');
    } finally {
      setSaving(false);
    }
  };

  const openEditMembershipModal = (p: MembershipPlan) => {
    setEditMembershipPlan(p);
    setMPriceInr(p.price_inr);
    setMPhotos(p.photos_per_month);
    setMVideos(p.videos_per_month);
  };

  const handleSaveMembershipPlan = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editMembershipPlan) return;
    setSaving(true);
    setError(null);
    setSuccess(null);
    try {
      await adminFetch(`/membership/plans/${editMembershipPlan.key}`, {
        method: 'PUT',
        body: JSON.stringify({
          price_inr: Number(mPriceInr),
          photos: Number(mPhotos),
          videos: Number(mVideos),
        }),
      });
      setSuccess(`Membership tier '${editMembershipPlan.name}' quotas & pricing updated.`);
      setEditMembershipPlan(null);
      await loadAll();
    } catch (e: any) {
      setError(e?.message || `Failed to update tier ${editMembershipPlan.key}.`);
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
          ['membership', 'Membership Quotas', CreditCard],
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
            <div className="sm:col-span-3 flex items-center justify-between">
              <h2 className="font-serif text-base text-ivory">
                {editingPackId ? 'Edit Credit Pack' : 'Create Credit Pack'}
              </h2>
              {editingPackId && (
                <button type="button" onClick={resetPackForm} className="text-xs text-lavender hover:text-ivory flex items-center gap-1">
                  <X size={13} /> Cancel Edit
                </button>
              )}
            </div>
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
            <div className="sm:col-span-2 flex justify-end gap-2">
              <button type="submit" disabled={saving} className="px-4 py-2 rounded-xl bg-blush text-midnight text-xs font-semibold">
                {saving ? 'Saving…' : editingPackId ? 'Update Credit Pack' : 'Create Credit Pack'}
              </button>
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
                    <td className="p-4 text-ivory font-medium">
                      <div>{p.name}</div>
                      {p.description && <div className="text-[11px] text-lavender/70">{p.description}</div>}
                    </td>
                    <td className="p-4 text-champagne">{p.credits} {p.bonus_credits > 0 ? `+ ${p.bonus_credits} bonus` : ''}</td>
                    <td className="p-4 text-ivory">{p.currency} {(p.price_minor / 100).toFixed(2)}</td>
                    <td className="p-4">{p.is_active ? <span className="text-emerald-300">Active</span> : <span className="text-lavender">Inactive</span>}</td>
                    <td className="p-4 text-right space-x-2">
                      <button type="button" onClick={() => startEditPack(p)} className="px-2.5 py-1 rounded-lg border border-white/10 text-xs text-champagne inline-flex items-center gap-1">
                        <Pencil size={12} /> Edit
                      </button>
                      <button type="button" onClick={() => togglePackActive(p)} className="px-2.5 py-1 rounded-lg border border-white/10 text-xs text-ivory">
                        {p.is_active ? 'Deactivate' : 'Activate'}
                      </button>
                      <button type="button" onClick={() => deletePack(p.id)} className="p-1.5 rounded-lg text-rose"><Trash2 size={13} /></button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      ) : tab === 'content-packs' ? (
        <div className="space-y-6">
          <form onSubmit={createContentPack} className="rounded-2xl bg-[#1d1527] border border-white/10 p-6 grid gap-4 sm:grid-cols-4">
            <div className="sm:col-span-4 flex items-center justify-between">
              <h2 className="font-serif text-base text-ivory">
                {editingContentPackId ? 'Edit Content Pack' : 'Create Content Pack'}
              </h2>
              {editingContentPackId && (
                <button type="button" onClick={resetContentPackForm} className="text-xs text-lavender hover:text-ivory flex items-center gap-1">
                  <X size={13} /> Cancel Edit
                </button>
              )}
            </div>
            <div className="sm:col-span-4">
              <label className="block text-[11px] text-lavender mb-1">Content Pack Title</label>
              <input required placeholder="e.g. Rose Whispers" value={cpTitle} onChange={(e) => setCpTitle(e.target.value)} className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-xs text-ivory" />
            </div>
            <div className="sm:col-span-2">
              <label className="block text-[11px] text-lavender mb-1">Description</label>
              <input placeholder="Short description of this collection" value={cpDesc} onChange={(e) => setCpDesc(e.target.value)} className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-xs text-ivory" />
            </div>
            <div>
              <label className="block text-[11px] text-lavender mb-1">Credit Price (Credits)</label>
              <input type="number" min={0} required placeholder="Credits" value={cpPrice} onChange={(e) => setCpPrice(Number(e.target.value))} className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-xs text-ivory" />
            </div>
            <div>
              <label className="block text-[11px] text-lavender mb-1">Tier Badge (Display)</label>
              <select
                value={cpRequiredPlan}
                onChange={(e) => setCpRequiredPlan(e.target.value as 'Free' | 'Shanaya Plus' | 'Premium' | 'Premium Plus')}
                className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-xs text-ivory"
              >
                <option value="Free">Free</option>
                <option value="Shanaya Plus">Shanaya Plus</option>
                <option value="Premium">Premium</option>
                <option value="Premium Plus">Premium Plus</option>
              </select>
            </div>
            <p className="sm:col-span-4 text-[11px] text-lavender/80">
              Any user with wallet credits can unlock active Content Packs; Tier Badge indicates the suggested collection tier.
            </p>
            <label className="flex items-center gap-2 text-xs text-ivory">
              <input type="checkbox" checked={cpActive} onChange={(e) => setCpActive(e.target.checked)} />
              Active
            </label>
            <div className="sm:col-span-2 flex justify-end">
              <button type="submit" disabled={saving} className="px-4 py-2 rounded-xl bg-blush text-midnight text-xs font-semibold">
                {saving ? 'Saving…' : editingContentPackId ? 'Update Content Pack' : 'Add Content Pack'}
              </button>
            </div>
          </form>
          <div className="grid gap-3 sm:grid-cols-2">
            {contentPacks.map((cp) => (
              <div key={cp.id} className="rounded-2xl bg-[#1d1527] border border-white/10 p-4 flex items-center justify-between gap-3">
                <div>
                  <p className="font-semibold text-ivory">{cp.title}</p>
                  <p className="text-xs text-lavender">
                    {cp.credit_price} credits · {cp.required_plan} · {cp.media_ids.length} items
                  </p>
                  {cp.description && <p className="text-[11px] text-lavender/70 mt-0.5">{cp.description}</p>}
                </div>
                <div className="flex items-center gap-2 shrink-0">
                  <button type="button" onClick={() => startEditContentPack(cp)} className="px-2.5 py-1 rounded-lg border border-white/10 text-xs text-champagne inline-flex items-center gap-1">
                    <Pencil size={12} /> Edit
                  </button>
                  <button type="button" onClick={() => toggleContentPackActive(cp)} className="px-2.5 py-1 rounded-lg border border-white/10 text-xs text-ivory">
                    {cp.is_active ? 'Active' : 'Inactive'}
                  </button>
                  <button type="button" onClick={() => deleteContentPack(cp.id)} className="p-1.5 rounded-lg text-rose">
                    <Trash2 size={13} />
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      ) : tab === 'plans' ? (
        <div className="space-y-6">
          <form onSubmit={savePlan} className="rounded-2xl bg-[#1d1527] border border-white/10 p-6 grid gap-4 sm:grid-cols-3">
            <div className="sm:col-span-3 flex items-center justify-between">
              <h2 className="font-serif text-base text-ivory">
                {editingPlanCode ? `Edit Subscription Plan (${editingPlanCode})` : 'Create / Update Subscription Plan'}
              </h2>
              {editingPlanCode && (
                <button type="button" onClick={resetPlanForm} className="text-xs text-lavender hover:text-ivory flex items-center gap-1">
                  <X size={13} /> Cancel Edit
                </button>
              )}
            </div>
            <input required disabled={Boolean(editingPlanCode)} placeholder="Code (e.g. premium)" value={planCode} onChange={(e) => setPlanCode(e.target.value)} className="rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-xs text-ivory disabled:opacity-60" />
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
            <div className="flex items-center gap-2 text-xs text-ivory">
              <label className="flex items-center gap-2">
                <input type="checkbox" checked={planRollover} onChange={(e) => setPlanRollover(e.target.checked)} />
                Rollover cap:
              </label>
              <input type="number" min={0} value={planRolloverCap} onChange={(e) => setPlanRolloverCap(Number(e.target.value))} className="w-20 rounded-lg bg-[#130f1a] border border-white/10 px-2 py-1 text-xs text-ivory" />
            </div>
            <label className="flex items-center gap-2 text-xs text-ivory">
              <input type="checkbox" checked={planActive} onChange={(e) => setPlanActive(e.target.checked)} />
              Active Plan
            </label>
            <div className="sm:col-span-3 flex justify-end">
              <button type="submit" disabled={saving} className="px-4 py-2 rounded-xl bg-blush text-midnight text-xs font-semibold">
                {saving ? 'Saving…' : editingPlanCode ? 'Update Subscription Plan' : 'Save Subscription Plan'}
              </button>
            </div>
          </form>

          <div className="grid gap-4 md:grid-cols-2">
            {plans.map((p) => (
              <div key={p.code} className="rounded-2xl bg-[#1d1527] border border-white/10 p-5 space-y-2">
                <div className="flex items-center justify-between gap-2">
                  <h3 className="font-serif text-lg text-ivory">{p.name} ({p.code})</h3>
                  <div className="flex items-center gap-2">
                    <button type="button" onClick={() => startEditPlan(p)} className="px-2.5 py-1 rounded-lg border border-white/10 text-xs text-champagne inline-flex items-center gap-1">
                      <Pencil size={12} /> Edit
                    </button>
                    <button type="button" onClick={() => toggleSubPlanActive(p)} className={`px-2 py-1 rounded-lg border border-white/10 text-xs ${p.is_active ? 'text-emerald-300' : 'text-lavender'}`}>
                      {p.is_active ? 'Active' : 'Inactive'}
                    </button>
                  </div>
                </div>
                <p className="text-xs text-champagne">{p.currency} {(p.price_minor / 100).toFixed(2)} / {p.billing_period_days}d</p>
                <p className="text-xs text-lavender">Chat: {p.chat_messages_allowance} · Images: {p.image_requests_allowance} · Moments: {p.moments_allowance}</p>
                {p.description && <p className="text-[11px] text-lavender/70">{p.description}</p>}
              </div>
            ))}
          </div>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          {membershipPlans.map((p) => (
            <div key={p.key} className="rounded-2xl bg-[#1d1527] border border-white/10 p-6 flex flex-col justify-between shadow-xl">
              <div>
                <div className="flex items-center justify-between">
                  <span className="font-serif text-lg font-bold text-ivory">{p.name}</span>
                  <span className="text-[10px] font-mono uppercase px-2 py-0.5 rounded-full bg-white/5 border border-white/10 text-lavender">
                    {p.key}
                  </span>
                </div>
                <div className="my-4">
                  <div className="text-2xl font-serif font-bold text-champagne">
                    ₹{p.price_inr.toLocaleString('en-IN')} <span className="text-xs font-sans text-lavender font-normal">/ month</span>
                  </div>
                </div>
                <div className="space-y-2 py-3 border-y border-white/5 text-xs text-lavender">
                  <div className="flex items-center justify-between">
                    <span className="flex items-center gap-1.5">
                      <ImageIcon size={14} className="text-blush" />
                      <span>Photos Quota:</span>
                    </span>
                    <span className="font-mono font-semibold text-ivory">{p.photos_per_month} / mo</span>
                  </div>
                  <div className="flex items-center justify-between">
                    <span className="flex items-center gap-1.5">
                      <Video size={14} className="text-purple-400" />
                      <span>Videos Quota:</span>
                    </span>
                    <span className="font-mono font-semibold text-ivory">{p.videos_per_month} / mo</span>
                  </div>
                </div>
                <div className="mt-4">
                  <p className="text-[11px] font-semibold text-lavender uppercase tracking-wider mb-2">Entitled Perks</p>
                  <ul className="space-y-1.5 text-xs text-lavender/80">
                    {p.perks.map((perk, i) => (
                      <li key={i} className="flex items-center gap-1.5">
                        <CheckCircle size={12} className="text-emerald-400 shrink-0" />
                        <span>{perk}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              </div>
              <button
                type="button"
                onClick={() => openEditMembershipModal(p)}
                className="mt-6 w-full py-2.5 rounded-xl bg-white/5 hover:bg-white/10 text-xs font-semibold text-ivory border border-white/10"
              >
                Edit Quotas &amp; Pricing
              </button>
            </div>
          ))}
        </div>
      )}

      {editMembershipPlan && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/70 backdrop-blur-sm">
          <form onSubmit={handleSaveMembershipPlan} className="w-full max-w-md rounded-2xl bg-[#1d1527] border border-white/15 p-6 shadow-2xl space-y-4">
            <div className="flex items-center justify-between pb-3 border-b border-white/10">
              <h3 className="font-serif text-lg font-semibold text-ivory">Edit {editMembershipPlan.name} Tier</h3>
              <button type="button" onClick={() => setEditMembershipPlan(null)} className="text-lavender hover:text-ivory">
                <X size={18} />
              </button>
            </div>
            <div className="space-y-3 text-xs">
              <div>
                <label className="block text-lavender mb-1">Display Price (INR / month)</label>
                <input type="number" min={0} required value={mPriceInr} onChange={(e) => setMPriceInr(Number(e.target.value))} className="w-full rounded-xl bg-[#130f1a] border border-white/10 p-2.5 text-ivory" />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-lavender mb-1">Photos Quota / mo</label>
                  <input type="number" min={0} required value={mPhotos} onChange={(e) => setMPhotos(Number(e.target.value))} className="w-full rounded-xl bg-[#130f1a] border border-white/10 p-2.5 text-ivory" />
                </div>
                <div>
                  <label className="block text-lavender mb-1">Videos Quota / mo</label>
                  <input type="number" min={0} required value={mVideos} onChange={(e) => setMVideos(Number(e.target.value))} className="w-full rounded-xl bg-[#130f1a] border border-white/10 p-2.5 text-ivory" />
                </div>
              </div>
            </div>
            <div className="pt-2 flex justify-end gap-2">
              <button type="button" onClick={() => setEditMembershipPlan(null)} className="px-4 py-2 rounded-xl bg-white/5 text-xs text-lavender">Cancel</button>
              <button type="submit" disabled={saving} className="px-4 py-2 rounded-xl bg-blush text-midnight text-xs font-semibold">
                {saving ? 'Saving…' : 'Save Tier'}
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
