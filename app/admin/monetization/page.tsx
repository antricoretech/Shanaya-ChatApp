'use client';

import React, { useCallback, useEffect, useState } from 'react';
import {
  AlertTriangle, Calendar, CheckCircle2, Edit3, Pause, Play, Plus, RefreshCw, RotateCcw, Shield, X, XCircle,
} from 'lucide-react';
import { adminFetch } from '../../../lib/admin-client';

type AccessMode = 'original' | 'unlimited_free' | 'limited_free' | 'disabled';
type QuotaPeriod = 'campaign_lifetime' | 'daily' | 'weekly' | 'unlimited';

interface FeatureRule {
  feature_key: 'chat' | 'image_requests' | 'moments_photos' | 'moments_videos' | 'content_packs';
  access_mode: AccessMode;
  quota_limit: number | null;
  quota_period: QuotaPeriod;
}

interface MonetizationCampaign {
  id: string;
  name: string;
  description: string;
  preset: 'everything_free' | 'original_pricing' | 'custom';
  status: 'draft' | 'scheduled' | 'active' | 'paused' | 'expired' | 'cancelled' | 'archived';
  duration_type: 'fixed_window' | 'registration_window' | 'ongoing';
  registration_window_hours: number | null;
  audience_type: 'all_authenticated' | 'new_users' | 'existing_users' | 'selected_users';
  timezone_name: string;
  starts_at: string | null;
  ends_at: string | null;
  policy_version: number;
  rules: FeatureRule[];
}

interface OverviewPayload {
  effective_status: string;
  active_campaign: MonetizationCampaign | null;
  scheduled_campaigns: MonetizationCampaign[];
  campaigns: MonetizationCampaign[];
  metrics: {
    eligible_users: number;
    promotional_usage: number;
    credits_waived: number;
    estimated_provider_cost_usd: number;
  };
  audit_logs: Array<{
    id: string;
    admin_email: string;
    action: string;
    resource_id: string | null;
    created_at: string;
  }>;
}

const FEATURE_LABELS: Record<FeatureRule['feature_key'], string> = {
  chat: 'Shanaya Chat',
  image_requests: 'AI Image Requests',
  moments_photos: 'Premium Moments Photos',
  moments_videos: 'Premium Moments Videos',
  content_packs: 'Content Packs',
};

const DEFAULT_RULES: FeatureRule[] = (Object.keys(FEATURE_LABELS) as FeatureRule['feature_key'][]).map((k) => ({
  feature_key: k,
  access_mode: 'original',
  quota_limit: null,
  quota_period: 'campaign_lifetime',
}));

export default function AdminMonetizationPage() {
  const [data, setData] = useState<OverviewPayload | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [modalOpen, setModalOpen] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [name, setName] = useState('');
  const [description, setDescription] = useState('');
  const [preset, setPreset] = useState<'everything_free' | 'original_pricing' | 'custom'>('custom');
  const [durationType, setDurationType] = useState<'fixed_window' | 'registration_window' | 'ongoing'>('fixed_window');
  const [audienceType, setAudienceType] = useState<'all_authenticated' | 'new_users' | 'existing_users' | 'selected_users'>('all_authenticated');
  const [startsAt, setStartsAt] = useState('');
  const [endsAt, setEndsAt] = useState('');
  const [rules, setRules] = useState<FeatureRule[]>(DEFAULT_RULES);
  const [saving, setSaving] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await adminFetch<OverviewPayload>('/monetization/overview');
      setData(res);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Failed to load monetization overview');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  const applyPresetToRules = (nextPreset: 'everything_free' | 'original_pricing' | 'custom') => {
    setPreset(nextPreset);
    if (nextPreset === 'everything_free') {
      setRules((Object.keys(FEATURE_LABELS) as FeatureRule['feature_key'][]).map((k) => ({
        feature_key: k, access_mode: 'unlimited_free', quota_limit: null, quota_period: 'unlimited',
      })));
    } else if (nextPreset === 'original_pricing') {
      setRules(DEFAULT_RULES);
    }
  };

  const openCreate = () => {
    setEditingId(null);
    setName('');
    setDescription('');
    applyPresetToRules('custom');
    setDurationType('fixed_window');
    setAudienceType('all_authenticated');
    setStartsAt('');
    setEndsAt('');
    setModalOpen(true);
  };

  const openEdit = (c: MonetizationCampaign) => {
    setEditingId(c.id);
    setName(c.name);
    setDescription(c.description);
    setPreset(c.preset);
    setDurationType(c.duration_type);
    setAudienceType(c.audience_type);
    setStartsAt(c.starts_at ? c.starts_at.slice(0, 16) : '');
    setEndsAt(c.ends_at ? c.ends_at.slice(0, 16) : '');
    setRules(c.rules?.length ? c.rules : DEFAULT_RULES);
    setModalOpen(true);
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError(null);
    try {
      const payload = {
        name,
        description,
        preset,
        duration_type: durationType,
        audience_type: audienceType,
        timezone_name: 'Asia/Kolkata',
        starts_at: startsAt ? new Date(startsAt).toISOString() : null,
        ends_at: endsAt ? new Date(endsAt).toISOString() : null,
        rules: rules.map((r) => ({
          feature_key: r.feature_key,
          access_mode: r.access_mode,
          quota_limit: r.access_mode === 'limited_free' ? Number(r.quota_limit || 10) : null,
          quota_period: r.quota_period,
        })),
      };
      if (editingId) {
        await adminFetch(`/monetization/campaigns/${editingId}`, { method: 'PATCH', body: JSON.stringify(payload) });
      } else {
        await adminFetch('/monetization/campaigns', { method: 'POST', body: JSON.stringify(payload) });
      }
      setModalOpen(false);
      await load();
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Save failed');
    } finally {
      setSaving(false);
    }
  };

  const runAction = async (id: string, action: 'activate' | 'pause' | 'resume' | 'cancel' | 'schedule') => {
    setError(null);
    try {
      await adminFetch(`/monetization/campaigns/${id}/${action}`, { method: 'POST' });
      await load();
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : `Failed to ${action} campaign`);
    }
  };

  const restoreOriginal = async () => {
    setError(null);
    try {
      await adminFetch('/monetization/restore-original', { method: 'POST' });
      await load();
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Failed to restore original pricing');
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="font-serif text-3xl font-semibold text-[#3D2430] flex items-center gap-2">
            <Shield size={24} className="text-[#8F3557]" /> Access &amp; Monetization Control Center
          </h1>
          <p className="text-xs text-[#5E4F61] mt-1">
            Non-destructive override layer over existing credits, subscriptions, Moments, and Content Packs (Asia/Kolkata).
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <button onClick={() => void load()} className="px-3 py-2 rounded-xl border border-[#e5ddd5] bg-white text-xs font-medium text-[#5E4F61] hover:bg-[#faf7f4] flex items-center gap-1.5">
            <RefreshCw size={13} /> Refresh
          </button>
          <button onClick={() => void restoreOriginal()} className="px-3 py-2 rounded-xl border border-rose-200 bg-rose-50 text-xs font-semibold text-rose-800 hover:bg-rose-100 flex items-center gap-1.5">
            <RotateCcw size={13} /> Emergency Restore Original Pricing
          </button>
          <button onClick={openCreate} className="px-4 py-2 rounded-xl bg-[#8F3557] text-white text-xs font-semibold hover:bg-[#7A2B49] flex items-center gap-1.5">
            <Plus size={14} /> New Campaign
          </button>
        </div>
      </div>

      {error && (
        <div className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-xs text-rose-800 flex items-center justify-between">
          <span className="flex items-center gap-2"><AlertTriangle size={14} /> {error}</span>
          <button onClick={() => setError(null)}><X size={14} /></button>
        </div>
      )}

      {loading || !data ? (
        <div className="p-8 text-center text-xs text-[#7A6B7D]">Loading Access &amp; Monetization status…</div>
      ) : (
        <>
          {/* KPI Strip */}
          <div className="grid grid-cols-2 lg:grid-cols-5 gap-3">
            <div className="rounded-2xl border border-[#e5ddd5] bg-white p-4">
              <div className="text-[11px] uppercase text-[#7A6B7D]">Effective Status</div>
              <div className="text-lg font-serif font-semibold text-[#3D2430] mt-1">{data.effective_status.replace('_', ' ')}</div>
            </div>
            <div className="rounded-2xl border border-[#e5ddd5] bg-white p-4">
              <div className="text-[11px] uppercase text-[#7A6B7D]">Eligible Users</div>
              <div className="text-2xl font-serif font-semibold text-[#3D2430] mt-1">{data.metrics.eligible_users}</div>
            </div>
            <div className="rounded-2xl border border-[#e5ddd5] bg-white p-4">
              <div className="text-[11px] uppercase text-[#7A6B7D]">Promo Usage</div>
              <div className="text-2xl font-serif font-semibold text-[#3D2430] mt-1">{data.metrics.promotional_usage}</div>
            </div>
            <div className="rounded-2xl border border-[#e5ddd5] bg-white p-4">
              <div className="text-[11px] uppercase text-[#7A6B7D]">Credits Waived</div>
              <div className="text-2xl font-serif font-semibold text-[#3D2430] mt-1">{data.metrics.credits_waived}</div>
            </div>
            <div className="rounded-2xl border border-[#e5ddd5] bg-white p-4">
              <div className="text-[11px] uppercase text-[#7A6B7D]">Est. Provider Cost</div>
              <div className="text-2xl font-serif font-semibold text-[#3D2430] mt-1">${data.metrics.estimated_provider_cost_usd}</div>
            </div>
          </div>

          {/* Active Campaign Feature Matrix */}
          <div className="rounded-2xl border border-[#e5ddd5] bg-white p-5 space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="font-serif text-lg font-semibold text-[#3D2430] flex items-center gap-2">
                <CheckCircle2 size={18} className={data.active_campaign ? 'text-emerald-600' : 'text-[#7A6B7D]'} />
                {data.active_campaign ? `Active Campaign: ${data.active_campaign.name}` : 'No Active Override — Original Pricing Enforced'}
              </h2>
              {data.active_campaign?.ends_at && (
                <span className="text-xs text-[#7A6B7D]">Ends: {new Date(data.active_campaign.ends_at).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata' })} IST</span>
              )}
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-5 gap-2">
              {(Object.keys(FEATURE_LABELS) as FeatureRule['feature_key'][]).map((fk) => {
                const rule = data.active_campaign?.rules.find((r) => r.feature_key === fk);
                const mode = rule?.access_mode || 'original';
                return (
                  <div key={fk} className="rounded-xl bg-[#FAF7F4] border border-[#f0e9e4] p-3">
                    <div className="text-[11px] font-medium text-[#5E4F61]">{FEATURE_LABELS[fk]}</div>
                    <div className="text-xs font-semibold text-[#3D2430] mt-1">
                      {mode === 'limited_free' ? `Limited (${rule?.quota_limit} / ${rule?.quota_period})` : mode.replace('_', ' ')}
                    </div>
                  </div>
                );
              })}
            </div>
          </div>

          {/* Campaign List */}
          <div className="space-y-3">
            <h2 className="font-serif text-lg font-semibold text-[#3D2430]">Campaigns ({data.campaigns.length})</h2>
            {data.campaigns.map((c) => (
              <div key={c.id} className="rounded-2xl border border-[#e5ddd5] bg-white p-4 space-y-3">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <div className="flex items-center gap-2 flex-wrap">
                      <span className={`px-2 py-0.5 rounded-full text-[10px] font-semibold uppercase ${c.status === 'active' ? 'bg-emerald-100 text-emerald-800' : 'bg-[#F3EAE8] text-[#8F3557]'}`}>
                        {c.status}
                      </span>
                      <span className="text-[11px] text-[#7A6B7D]">Preset: {c.preset} · Audience: {c.audience_type} · v{c.policy_version}</span>
                    </div>
                    <h3 className="font-serif text-lg font-semibold text-[#3D2430] mt-1">{c.name}</h3>
                    <p className="text-xs text-[#5E4F61]">{c.description}</p>
                    {(c.starts_at || c.ends_at) && (
                      <p className="text-[11px] text-[#7A6B7D] mt-1 flex items-center gap-1">
                        <Calendar size={11} />
                        {c.starts_at ? new Date(c.starts_at).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata' }) : 'Immediate'} →{' '}
                        {c.ends_at ? new Date(c.ends_at).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata' }) : 'Ongoing'} IST
                      </p>
                    )}
                  </div>
                  <div className="flex items-center gap-1.5">
                    {c.status === 'draft' && (
                      <button onClick={() => void runAction(c.id, 'activate')} className="px-3 py-1.5 rounded-lg bg-emerald-600 text-white text-xs font-medium hover:bg-emerald-700 flex items-center gap-1"><Play size={12} /> Activate</button>
                    )}
                    {c.status === 'active' && (
                      <button onClick={() => void runAction(c.id, 'pause')} className="px-3 py-1.5 rounded-lg bg-amber-500 text-white text-xs font-medium hover:bg-amber-600 flex items-center gap-1"><Pause size={12} /> Pause</button>
                    )}
                    {c.status === 'paused' && (
                      <button onClick={() => void runAction(c.id, 'resume')} className="px-3 py-1.5 rounded-lg bg-emerald-600 text-white text-xs font-medium hover:bg-emerald-700 flex items-center gap-1"><Play size={12} /> Resume</button>
                    )}
                    <button onClick={() => openEdit(c)} className="p-1.5 rounded-lg border border-[#e5ddd5] text-[#5E4F61] hover:bg-[#FAF7F4]" title="Edit"><Edit3 size={13} /></button>
                    {c.status !== 'cancelled' && (
                      <button onClick={() => void runAction(c.id, 'cancel')} className="p-1.5 rounded-lg border border-rose-200 text-rose-700 hover:bg-rose-50" title="Cancel"><XCircle size={13} /></button>
                    )}
                  </div>
                </div>
              </div>
            ))}
          </div>

          {data.audit_logs.length > 0 && (
            <div className="rounded-2xl border border-[#e5ddd5] bg-white p-4">
              <h3 className="font-serif text-base font-semibold text-[#3D2430] mb-2">Monetization Audit Log</h3>
              <div className="space-y-1 max-h-44 overflow-y-auto text-xs text-[#5E4F61]">
                {data.audit_logs.map((a) => (
                  <div key={a.id} className="flex justify-between py-1 border-b border-[#f5efe9] last:border-0">
                    <span><strong className="text-[#3D2430]">{a.action}</strong> · {a.admin_email}</span>
                    <span className="text-[11px] text-[#7A6B7D]">{new Date(a.created_at).toLocaleString()}</span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </>
      )}

      {modalOpen && (
        <div className="fixed inset-0 z-50 bg-black/50 flex items-center justify-center p-4 overflow-y-auto">
          <form onSubmit={handleSave} className="w-full max-w-2xl rounded-2xl bg-white border border-[#e5ddd5] p-6 space-y-4 max-h-[90vh] overflow-y-auto">
            <div className="flex items-center justify-between">
              <h2 className="font-serif text-xl font-semibold text-[#3D2430]">{editingId ? 'Edit Campaign' : 'Create Monetization Campaign'}</h2>
              <button type="button" onClick={() => setModalOpen(false)}><X size={16} /></button>
            </div>
            <input required placeholder="Campaign Name" value={name} onChange={(e) => setName(e.target.value)} className="w-full px-3 py-2 rounded-xl border border-[#e5ddd5] text-xs" />
            <textarea rows={2} placeholder="Description" value={description} onChange={(e) => setDescription(e.target.value)} className="w-full px-3 py-2 rounded-xl border border-[#e5ddd5] text-xs" />

            <div className="grid grid-cols-3 gap-2">
              <select value={preset} onChange={(e) => applyPresetToRules(e.target.value as typeof preset)} className="px-2 py-2 rounded-xl border border-[#e5ddd5] text-xs">
                <option value="everything_free">Preset A: Everything Free</option>
                <option value="original_pricing">Preset B: Original Pricing</option>
                <option value="custom">Preset C: Custom Access</option>
              </select>
              <select value={durationType} onChange={(e) => setDurationType(e.target.value as typeof durationType)} className="px-2 py-2 rounded-xl border border-[#e5ddd5] text-xs">
                <option value="fixed_window">Fixed Window</option>
                <option value="registration_window">Registration Window</option>
                <option value="ongoing">Ongoing</option>
              </select>
              <select value={audienceType} onChange={(e) => setAudienceType(e.target.value as typeof audienceType)} className="px-2 py-2 rounded-xl border border-[#e5ddd5] text-xs">
                <option value="all_authenticated">All Authenticated</option>
                <option value="new_users">New Users</option>
                <option value="existing_users">Existing Users</option>
                <option value="selected_users">Selected Users</option>
              </select>
            </div>

            <div className="grid grid-cols-2 gap-2">
              <label className="text-[11px] text-[#7A6B7D]">Starts At<input type="datetime-local" value={startsAt} onChange={(e) => setStartsAt(e.target.value)} className="mt-1 w-full px-2 py-1.5 rounded-xl border border-[#e5ddd5] text-xs text-[#3D2430]" /></label>
              <label className="text-[11px] text-[#7A6B7D]">Ends At (Exclusive)<input type="datetime-local" value={endsAt} onChange={(e) => setEndsAt(e.target.value)} className="mt-1 w-full px-2 py-1.5 rounded-xl border border-[#e5ddd5] text-xs text-[#3D2430]" /></label>
            </div>

            <div className="space-y-2 border-t border-[#f0e9e4] pt-3">
              <div className="text-xs font-semibold text-[#3D2430]">Feature Access Matrix</div>
              {rules.map((r, idx) => (
                <div key={r.feature_key} className="grid grid-cols-12 gap-2 items-center text-xs">
                  <span className="col-span-4 font-medium text-[#5E4F61]">{FEATURE_LABELS[r.feature_key]}</span>
                  <select
                    value={r.access_mode}
                    onChange={(e) => {
                      const next = [...rules];
                      next[idx] = { ...r, access_mode: e.target.value as AccessMode };
                      setPreset('custom');
                      setRules(next);
                    }}
                    className="col-span-3 px-2 py-1.5 rounded-lg border border-[#e5ddd5]"
                  >
                    <option value="original">Original</option>
                    <option value="unlimited_free">Unlimited Free</option>
                    <option value="limited_free">Limited Free</option>
                    <option value="disabled">Disabled</option>
                  </select>
                  <input
                    type="number"
                    min={1}
                    disabled={r.access_mode !== 'limited_free'}
                    placeholder="Limit"
                    value={r.quota_limit ?? ''}
                    onChange={(e) => {
                      const next = [...rules];
                      next[idx] = { ...r, quota_limit: e.target.value ? Number(e.target.value) : null };
                      setRules(next);
                    }}
                    className="col-span-2 px-2 py-1.5 rounded-lg border border-[#e5ddd5] disabled:bg-gray-50"
                  />
                  <select
                    value={r.quota_period}
                    onChange={(e) => {
                      const next = [...rules];
                      next[idx] = { ...r, quota_period: e.target.value as QuotaPeriod };
                      setRules(next);
                    }}
                    className="col-span-3 px-2 py-1.5 rounded-lg border border-[#e5ddd5]"
                  >
                    <option value="campaign_lifetime">Lifetime</option>
                    <option value="daily">Daily</option>
                    <option value="weekly">Weekly</option>
                    <option value="unlimited">Unlimited</option>
                  </select>
                </div>
              ))}
            </div>

            <button type="submit" disabled={saving} className="w-full py-2.5 rounded-xl bg-[#8F3557] text-white text-xs font-semibold hover:bg-[#7A2B49] disabled:opacity-50">
              {saving ? 'Saving…' : editingId ? 'Save Campaign Policy' : 'Create Draft Campaign'}
            </button>
          </form>
        </div>
      )}
    </div>
  );
}
