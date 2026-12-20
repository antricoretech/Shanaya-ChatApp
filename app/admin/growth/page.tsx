'use client';

import React, { useEffect, useState } from 'react';
import { CheckCircle, Gift, Pencil, Plus, RefreshCw, Save, ShieldAlert, Trash2, Users, X } from 'lucide-react';
import { adminFetch } from '../../../lib/admin-client';
import { AdminAlertBanners, AdminPageHeader } from '../_components/AdminUI';

interface GrowthConfig {
  enabled: boolean;
  inviter_credits: number;
  invitee_credits: number;
  milestone_every: number;
  milestone_bonus_credits: number;
  monthly_cap: number;
  streak_daily_credits: number;
  streak_day7_bonus: number;
}

interface PromoCampaign {
  id: string;
  code: string;
  title: string;
  festival_tag: string | null;
  campaign_type: 'claim_credits' | 'topup_bonus';
  bonus_credits: number;
  bonus_percent: number;
  audience: 'all' | 'new_signups' | 'free' | 'paid';
  starts_at: string | null;
  expires_at: string | null;
  max_redemptions: number | null;
  redemptions_count: number;
  per_user_limit: number;
  is_active: boolean;
  created_at: string;
}

interface ReferralRow {
  id: string;
  referral_code: string;
  status: string;
  hold_reason: string | null;
  referrer_email: string;
  referred_email: string;
  inviter_credits: number;
  invitee_credits: number;
  milestone_bonus_credits: number;
  created_at: string;
}

interface ReferralSummary {
  total: number;
  pending_verification: number;
  verified_awaiting_chat: number;
  rewarded: number;
  held_for_review: number;
  rejected: number;
  total_credits_paid: number;
}

export default function AdminGrowthPage() {
  const [tab, setTab] = useState<'campaigns' | 'referrals' | 'config'>('campaigns');
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  const [config, setConfig] = useState<GrowthConfig>({
    enabled: true,
    inviter_credits: 50,
    invitee_credits: 50,
    milestone_every: 5,
    milestone_bonus_credits: 100,
    monthly_cap: 20,
    streak_daily_credits: 5,
    streak_day7_bonus: 25,
  });
  const [campaigns, setCampaigns] = useState<PromoCampaign[]>([]);
  const [referrals, setReferrals] = useState<ReferralRow[]>([]);
  const [summary, setSummary] = useState<ReferralSummary | null>(null);
  const [statusFilter, setStatusFilter] = useState('');

  // Campaign form
  const [editingCampId, setEditingCampId] = useState<string | null>(null);
  const [cCode, setCCode] = useState('');
  const [cTitle, setCTitle] = useState('');
  const [cTag, setCTag] = useState('');
  const [cType, setCType] = useState<'claim_credits' | 'topup_bonus'>('claim_credits');
  const [cCredits, setCCredits] = useState(50);
  const [cPercent, setCPercent] = useState(20);
  const [cAudience, setCAudience] = useState<'all' | 'new_signups' | 'free' | 'paid'>('all');
  const [cMaxRedemptions, setCMaxRedemptions] = useState<string>('');
  const [cPerUser, setCPerUser] = useState(1);
  const [cExpiresAt, setCExpiresAt] = useState('');
  const [cActive, setCActive] = useState(true);

  const loadAll = async (refStatus = statusFilter) => {
    setLoading(true);
    try {
      const qs = refStatus ? `?status=${encodeURIComponent(refStatus)}` : '';
      const [cfg, camps, refs] = await Promise.all([
        adminFetch<GrowthConfig>('/growth/config'),
        adminFetch<PromoCampaign[]>('/growth/campaigns'),
        adminFetch<{ summary: ReferralSummary; items: ReferralRow[] }>(`/growth/referrals${qs}`),
      ]);
      setConfig(cfg);
      setCampaigns(camps);
      setSummary(refs.summary);
      setReferrals(refs.items);
    } catch (e: any) {
      setError(e?.message || 'Failed to load growth & referral settings.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadAll();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [statusFilter]);

  const resetCampaignForm = () => {
    setEditingCampId(null);
    setCCode('');
    setCTitle('');
    setCTag('');
    setCType('claim_credits');
    setCCredits(50);
    setCPercent(20);
    setCAudience('all');
    setCMaxRedemptions('');
    setCPerUser(1);
    setCExpiresAt('');
    setCActive(true);
  };

  const startEditCampaign = (c: PromoCampaign) => {
    setEditingCampId(c.id);
    setCCode(c.code);
    setCTitle(c.title);
    setCTag(c.festival_tag || '');
    setCType(c.campaign_type);
    setCCredits(c.bonus_credits);
    setCPercent(c.bonus_percent);
    setCAudience(c.audience);
    setCMaxRedemptions(c.max_redemptions ? String(c.max_redemptions) : '');
    setCPerUser(c.per_user_limit);
    setCExpiresAt(c.expires_at ? c.expires_at.slice(0, 16) : '');
    setCActive(c.is_active);
  };

  const handleSaveCampaign = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError(null);
    setSuccess(null);
    try {
      const payload = {
        code: cCode.trim().toUpperCase(),
        title: cTitle.trim(),
        festival_tag: cTag.trim() || null,
        campaign_type: cType,
        bonus_credits: cType === 'claim_credits' ? cCredits : 0,
        bonus_percent: cType === 'topup_bonus' ? cPercent : 0,
        audience: cAudience,
        max_redemptions: cMaxRedemptions ? Number(cMaxRedemptions) : null,
        per_user_limit: cPerUser,
        expires_at: cExpiresAt ? new Date(cExpiresAt).toISOString() : null,
        is_active: cActive,
      };
      if (editingCampId) {
        await adminFetch(`/growth/campaigns/${editingCampId}`, {
          method: 'PATCH',
          body: JSON.stringify(payload),
        });
        setSuccess(`Campaign '${payload.code}' updated.`);
      } else {
        await adminFetch('/growth/campaigns', {
          method: 'POST',
          body: JSON.stringify(payload),
        });
        setSuccess(`Campaign '${payload.code}' created.`);
      }
      resetCampaignForm();
      await loadAll();
    } catch (e: any) {
      setError(e?.message || 'Failed to save campaign.');
    } finally {
      setSaving(false);
    }
  };

  const handleDeleteCampaign = async (id: string) => {
    if (!window.confirm('Delete this festival campaign?')) return;
    try {
      await adminFetch(`/growth/campaigns/${id}`, { method: 'DELETE' });
      await loadAll();
    } catch (e: any) {
      setError(e?.message || 'Failed to delete campaign.');
    }
  };

  const handleSaveConfig = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError(null);
    setSuccess(null);
    try {
      const updated = await adminFetch<GrowthConfig>('/growth/config', {
        method: 'PUT',
        body: JSON.stringify(config),
      });
      setConfig(updated);
      setSuccess('Referral & streak rewards configuration saved.');
    } catch (e: any) {
      setError(e?.message || 'Failed to save config.');
    } finally {
      setSaving(false);
    }
  };

  const handleReviewReferral = async (id: string, decision: 'approve' | 'reject') => {
    setSaving(true);
    setError(null);
    try {
      await adminFetch(`/growth/referrals/${id}/review`, {
        method: 'POST',
        body: JSON.stringify({ decision }),
      });
      setSuccess(`Referral ${decision === 'approve' ? 'approved' : 'rejected'}.`);
      await loadAll();
    } catch (e: any) {
      setError(e?.message || 'Failed to review referral.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-6">
      <AdminPageHeader
        title="Referrals, Festival Campaigns & Streaks"
        subtitle="Configure double-sided referral rewards, festival offer codes, and review held referrals."
      />

      <AdminAlertBanners
        error={error}
        success={success}
        onClearError={() => setError(null)}
        onClearSuccess={() => setSuccess(null)}
      />

      {summary && (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
          {[
            { label: 'Total Referrals', value: summary.total },
            { label: 'Awaiting 1st Chat', value: summary.verified_awaiting_chat },
            { label: 'Rewarded', value: summary.rewarded },
            { label: 'Held for Review', value: summary.held_for_review },
            { label: 'Credits Paid', value: summary.total_credits_paid },
          ].map((k) => (
            <div key={k.label} className="rounded-2xl bg-[#1d1527] border border-white/10 p-4">
              <div className="text-[11px] text-lavender uppercase tracking-wider">{k.label}</div>
              <div className="text-2xl font-serif font-bold text-ivory mt-1">{k.value}</div>
            </div>
          ))}
        </div>
      )}

      <div className="flex flex-wrap gap-2">
        {([
          ['campaigns', 'Festival & Offer Campaigns', Gift],
          ['referrals', 'Referral Queue & Ledger', Users],
          ['config', 'Rewards & Streak Config', Save],
        ] as const).map(([key, label, Icon]) => (
          <button
            key={key}
            type="button"
            onClick={() => setTab(key)}
            className={`flex items-center gap-1.5 px-4 py-2 rounded-xl text-xs font-medium border transition ${
              tab === key ? 'bg-[#8F3557] text-white border-[#8F3557]' : 'bg-[#1d1527] text-lavender border-white/10'
            }`}
          >
            <Icon size={14} />
            <span>{label}</span>
          </button>
        ))}
      </div>

      {loading ? (
        <div className="p-8 text-center text-xs text-lavender">
          <RefreshCw className="animate-spin inline-block mr-2" size={16} /> Loading growth engine…
        </div>
      ) : tab === 'campaigns' ? (
        <div className="space-y-6">
          <form onSubmit={handleSaveCampaign} className="rounded-2xl bg-[#1d1527] border border-white/10 p-6 grid gap-4 sm:grid-cols-3">
            <div className="sm:col-span-3 flex items-center justify-between">
              <h2 className="font-serif text-base text-ivory">
                {editingCampId ? 'Edit Festival / Promo Campaign' : 'Create Festival / Promo Campaign'}
              </h2>
              {editingCampId && (
                <button type="button" onClick={resetCampaignForm} className="text-xs text-lavender hover:text-ivory flex items-center gap-1">
                  <X size={13} /> Cancel Edit
                </button>
              )}
            </div>
            <input required placeholder="Code (e.g. DIWALI2026)" value={cCode} onChange={(e) => setCCode(e.target.value.toUpperCase())} className="rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-xs text-ivory font-mono" />
            <input required placeholder="Campaign Title" value={cTitle} onChange={(e) => setCTitle(e.target.value)} className="rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-xs text-ivory" />
            <input placeholder="Festival Tag (e.g. Diwali)" value={cTag} onChange={(e) => setCTag(e.target.value)} className="rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-xs text-ivory" />
            <div>
              <label className="block text-[11px] text-lavender mb-1">Campaign Type</label>
              <select value={cType} onChange={(e) => setCType(e.target.value as 'claim_credits' | 'topup_bonus')} className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-xs text-ivory">
                <option value="claim_credits">Claim Free Credits</option>
                <option value="topup_bonus">Top-Up % Bonus</option>
              </select>
            </div>
            {cType === 'claim_credits' ? (
              <div>
                <label className="block text-[11px] text-lavender mb-1">Bonus Credits</label>
                <input type="number" min={1} value={cCredits} onChange={(e) => setCCredits(Number(e.target.value))} className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-xs text-ivory" />
              </div>
            ) : (
              <div>
                <label className="block text-[11px] text-lavender mb-1">Bonus Percent (%)</label>
                <input type="number" min={1} max={500} value={cPercent} onChange={(e) => setCPercent(Number(e.target.value))} className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-xs text-ivory" />
              </div>
            )}
            <div>
              <label className="block text-[11px] text-lavender mb-1">Audience</label>
              <select value={cAudience} onChange={(e) => setCAudience(e.target.value as any)} className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-xs text-ivory">
                <option value="all">All Users</option>
                <option value="new_signups">New Signups (7d)</option>
                <option value="free">Free Tier Only</option>
                <option value="paid">Paid Members Only</option>
              </select>
            </div>
            <div>
              <label className="block text-[11px] text-lavender mb-1">Max Global Redemptions (blank = unlimited)</label>
              <input type="number" min={1} value={cMaxRedemptions} onChange={(e) => setCMaxRedemptions(e.target.value)} className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-xs text-ivory" />
            </div>
            <div>
              <label className="block text-[11px] text-lavender mb-1">Per-User Limit</label>
              <input type="number" min={1} value={cPerUser} onChange={(e) => setCPerUser(Number(e.target.value))} className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-xs text-ivory" />
            </div>
            <div>
              <label className="block text-[11px] text-lavender mb-1">Expires At (optional)</label>
              <input type="datetime-local" value={cExpiresAt} onChange={(e) => setCExpiresAt(e.target.value)} className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-xs text-ivory" />
            </div>
            <label className="flex items-center gap-2 text-xs text-ivory">
              <input type="checkbox" checked={cActive} onChange={(e) => setCActive(e.target.checked)} />
              Active Campaign
            </label>
            <div className="sm:col-span-2 flex justify-end">
              <button type="submit" disabled={saving} className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-blush text-midnight text-xs font-semibold">
                <Plus size={14} /> {saving ? 'Saving…' : editingCampId ? 'Update Campaign' : 'Create Campaign'}
              </button>
            </div>
          </form>

          <div className="grid gap-3 md:grid-cols-2">
            {campaigns.map((c) => (
              <div key={c.id} className="rounded-2xl bg-[#1d1527] border border-white/10 p-4 flex items-center justify-between gap-3">
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-mono font-bold text-champagne text-sm">{c.code}</span>
                    {c.festival_tag && (
                      <span className="px-2 py-0.5 rounded-full bg-white/5 text-[10px] text-lavender">{c.festival_tag}</span>
                    )}
                    <span className={`text-[10px] font-mono ${c.is_active ? 'text-emerald-300' : 'text-lavender'}`}>
                      {c.is_active ? 'Active' : 'Paused'}
                    </span>
                  </div>
                  <p className="text-xs text-ivory mt-1">{c.title}</p>
                  <p className="text-[11px] text-lavender mt-0.5">
                    {c.campaign_type === 'claim_credits' ? `+${c.bonus_credits} credits` : `+${c.bonus_percent}% top-up`} · {c.audience} · {c.redemptions_count}
                    {c.max_redemptions ? `/${c.max_redemptions}` : ''} claimed
                  </p>
                </div>
                <div className="flex items-center gap-2 shrink-0">
                  <button type="button" onClick={() => startEditCampaign(c)} className="px-2.5 py-1 rounded-lg border border-white/10 text-xs text-champagne inline-flex items-center gap-1">
                    <Pencil size={12} /> Edit
                  </button>
                  <button type="button" onClick={() => handleDeleteCampaign(c.id)} className="p-1.5 rounded-lg text-rose">
                    <Trash2 size={13} />
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      ) : tab === 'referrals' ? (
        <div className="space-y-4">
          <div className="flex items-center gap-2">
            <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} className="rounded-xl bg-[#1d1527] border border-white/10 px-3 py-2 text-xs text-ivory">
              <option value="">All Statuses</option>
              <option value="held_for_review">Held for Review</option>
              <option value="pending_verification">Pending Verification</option>
              <option value="verified_awaiting_chat">Verified Awaiting 1st Chat</option>
              <option value="rewarded">Rewarded</option>
              <option value="rejected">Rejected</option>
            </select>
          </div>
          <div className="rounded-2xl bg-[#1d1527] border border-white/10 overflow-hidden">
            <table className="w-full text-left text-xs">
              <thead className="bg-[#171020] text-lavender font-mono border-b border-white/10">
                <tr>
                  <th className="p-4">Referrer</th>
                  <th className="p-4">Friend</th>
                  <th className="p-4">Status</th>
                  <th className="p-4">Credits</th>
                  <th className="p-4 text-right">Review</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/5">
                {referrals.map((r) => (
                  <tr key={r.id}>
                    <td className="p-4 text-ivory font-mono">{r.referrer_email}</td>
                    <td className="p-4 text-lavender font-mono">{r.referred_email}</td>
                    <td className="p-4">
                      <span className="px-2 py-0.5 rounded-full bg-white/5 text-[10px] font-mono text-ivory">{r.status}</span>
                      {r.hold_reason && <div className="text-[11px] text-rose mt-1">{r.hold_reason}</div>}
                    </td>
                    <td className="p-4 text-champagne font-mono">
                      +{r.inviter_credits} / +{r.invitee_credits}
                      {r.milestone_bonus_credits > 0 ? ` (+${r.milestone_bonus_credits} milestone)` : ''}
                    </td>
                    <td className="p-4 text-right space-x-2">
                      {r.status === 'held_for_review' && (
                        <>
                          <button type="button" onClick={() => handleReviewReferral(r.id, 'approve')} className="px-2.5 py-1 rounded-lg bg-emerald-500/20 text-emerald-300 text-xs inline-flex items-center gap-1">
                            <CheckCircle size={12} /> Approve
                          </button>
                          <button type="button" onClick={() => handleReviewReferral(r.id, 'reject')} className="px-2.5 py-1 rounded-lg bg-rose/20 text-rose text-xs inline-flex items-center gap-1">
                            <ShieldAlert size={12} /> Reject
                          </button>
                        </>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      ) : (
        <form onSubmit={handleSaveConfig} className="rounded-2xl bg-[#1d1527] border border-white/10 p-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <label className="flex items-center gap-2 text-xs text-ivory sm:col-span-3">
            <input type="checkbox" checked={config.enabled} onChange={(e) => setConfig({ ...config, enabled: e.target.checked })} />
            Enable Referral Program
          </label>
          <div>
            <label className="block text-[11px] text-lavender mb-1">Referrer Reward (credits)</label>
            <input type="number" min={0} value={config.inviter_credits} onChange={(e) => setConfig({ ...config, inviter_credits: Number(e.target.value) })} className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-xs text-ivory" />
          </div>
          <div>
            <label className="block text-[11px] text-lavender mb-1">Friend Invite Bonus (credits)</label>
            <input type="number" min={0} value={config.invitee_credits} onChange={(e) => setConfig({ ...config, invitee_credits: Number(e.target.value) })} className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-xs text-ivory" />
          </div>
          <div>
            <label className="block text-[11px] text-lavender mb-1">Monthly Referral Cap / User</label>
            <input type="number" min={0} value={config.monthly_cap} onChange={(e) => setConfig({ ...config, monthly_cap: Number(e.target.value) })} className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-xs text-ivory" />
          </div>
          <div>
            <label className="block text-[11px] text-lavender mb-1">Milestone Every N Referrals</label>
            <input type="number" min={1} value={config.milestone_every} onChange={(e) => setConfig({ ...config, milestone_every: Number(e.target.value) })} className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-xs text-ivory" />
          </div>
          <div>
            <label className="block text-[11px] text-lavender mb-1">Milestone Bonus (credits)</label>
            <input type="number" min={0} value={config.milestone_bonus_credits} onChange={(e) => setConfig({ ...config, milestone_bonus_credits: Number(e.target.value) })} className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-xs text-ivory" />
          </div>
          <div>
            <label className="block text-[11px] text-lavender mb-1">Daily Check-In Credits</label>
            <input type="number" min={0} value={config.streak_daily_credits} onChange={(e) => setConfig({ ...config, streak_daily_credits: Number(e.target.value) })} className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-xs text-ivory" />
          </div>
          <div>
            <label className="block text-[11px] text-lavender mb-1">Day 7 Streak Bonus (credits)</label>
            <input type="number" min={0} value={config.streak_day7_bonus} onChange={(e) => setConfig({ ...config, streak_day7_bonus: Number(e.target.value) })} className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-xs text-ivory" />
          </div>
          <div className="sm:col-span-3 flex justify-end">
            <button type="submit" disabled={saving} className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-blush text-midnight text-xs font-semibold">
              <Save size={14} /> {saving ? 'Saving…' : 'Save Growth Config'}
            </button>
          </div>
        </form>
      )}
    </div>
  );
}
