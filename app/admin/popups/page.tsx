'use client';

import React, { useCallback, useEffect, useState } from 'react';
import {
  Copy, Edit3, Eye, Layers, Monitor, Pause, Play, Plus, RefreshCw, Smartphone, Trash2, Upload, X,
} from 'lucide-react';
import { adminFetch } from '../../../lib/admin-client';

interface PopupAnalytics {
  impressions: number;
  unique_viewers: number;
  clicks: number;
  dismissals: number;
  ctr_percent: number;
}

interface AdminPopup {
  id: string;
  offer_id: string | null;
  name: string;
  title: string;
  description: string;
  cta_label: string;
  cta_url: string;
  secondary_cta_label: string | null;
  secondary_cta_url: string | null;
  close_label: string;
  desktop_media_key: string | null;
  desktop_media_url: string | null;
  mobile_media_key: string | null;
  mobile_media_url: string | null;
  page_targets: string[];
  audience: 'all' | 'guest' | 'authenticated' | 'free' | 'paid';
  device_target: 'all' | 'desktop' | 'mobile' | 'tablet';
  display_trigger: 'on_open' | 'after_delay' | 'on_navigation';
  delay_seconds: number;
  frequency: 'once_per_campaign' | 'once_per_session' | 'daily' | 'every_visit';
  status: 'draft' | 'active' | 'paused' | 'expired';
  effective_status: string;
  priority: number;
  starts_at: string | null;
  ends_at: string | null;
  analytics: PopupAnalytics;
}

const EMPTY_FORM = {
  name: '',
  title: '',
  description: '',
  cta_label: 'Explore Shanaya',
  cta_url: '/offers',
  secondary_cta_label: '',
  secondary_cta_url: '',
  close_label: 'Close',
  desktop_media_key: '' as string | null,
  desktop_media_url: '' as string | null,
  mobile_media_key: '' as string | null,
  mobile_media_url: '' as string | null,
  page_targets_text: '*',
  audience: 'all' as AdminPopup['audience'],
  device_target: 'all' as AdminPopup['device_target'],
  display_trigger: 'on_open' as AdminPopup['display_trigger'],
  delay_seconds: 0,
  frequency: 'once_per_campaign' as AdminPopup['frequency'],
  status: 'draft' as AdminPopup['status'],
  priority: 100,
  starts_at: '',
  ends_at: '',
};

export default function AdminPopupsPage() {
  const [items, setItems] = useState<AdminPopup[]>([]);
  const [summary, setSummary] = useState<{ totals: PopupAnalytics; device_breakdown: Record<string, number> } | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [modalOpen, setModalOpen] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [form, setForm] = useState(EMPTY_FORM);
  const [saving, setSaving] = useState(false);
  const [previewMode, setPreviewMode] = useState<'desktop' | 'mobile'>('desktop');

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [listRes, analyticsRes] = await Promise.all([
        adminFetch<{ items: AdminPopup[] }>('/promotions/popups'),
        adminFetch<{ totals: PopupAnalytics; device_breakdown: Record<string, number> }>('/promotions/analytics'),
      ]);
      setItems(listRes.items || []);
      setSummary(analyticsRes);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Failed to load popups');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  const openCreate = () => {
    setEditingId(null);
    setForm(EMPTY_FORM);
    setModalOpen(true);
  };

  const openEdit = (p: AdminPopup) => {
    setEditingId(p.id);
    setForm({
      name: p.name,
      title: p.title,
      description: p.description,
      cta_label: p.cta_label,
      cta_url: p.cta_url,
      secondary_cta_label: p.secondary_cta_label || '',
      secondary_cta_url: p.secondary_cta_url || '',
      close_label: p.close_label || 'Close',
      desktop_media_key: p.desktop_media_key,
      desktop_media_url: p.desktop_media_url,
      mobile_media_key: p.mobile_media_key,
      mobile_media_url: p.mobile_media_url,
      page_targets_text: (p.page_targets || ['*']).join(', '),
      audience: p.audience,
      device_target: p.device_target,
      display_trigger: p.display_trigger,
      delay_seconds: p.delay_seconds,
      frequency: p.frequency,
      status: p.status,
      priority: p.priority,
      starts_at: p.starts_at ? p.starts_at.slice(0, 16) : '',
      ends_at: p.ends_at ? p.ends_at.slice(0, 16) : '',
    });
    setModalOpen(true);
  };

  const uploadSlot = async (slot: 'desktop' | 'mobile', file: File) => {
    setError(null);
    try {
      const fd = new FormData();
      fd.append('file', file);
      const csrf = typeof window !== 'undefined' ? sessionStorage.getItem('shanaya_admin_csrf') : null;
      const res = await fetch('/api/v1/admin/promotions/media/upload', {
        method: 'POST',
        credentials: 'include',
        headers: csrf ? { 'X-CSRF-Token': csrf } : {},
        body: fd,
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data?.error?.message || 'Upload failed');
      setForm((prev) =>
        slot === 'desktop'
          ? { ...prev, desktop_media_key: data.media_key, desktop_media_url: data.media_url }
          : { ...prev, mobile_media_key: data.media_key, mobile_media_url: data.media_url },
      );
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Image upload failed');
    }
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError(null);
    try {
      const payload = {
        name: form.name,
        title: form.title,
        description: form.description,
        cta_label: form.cta_label,
        cta_url: form.cta_url,
        secondary_cta_label: form.secondary_cta_label || null,
        secondary_cta_url: form.secondary_cta_url || null,
        close_label: form.close_label || 'Close',
        desktop_media_key: form.desktop_media_key || null,
        mobile_media_key: form.mobile_media_key || null,
        page_targets: form.page_targets_text.split(',').map((s) => s.trim()).filter(Boolean),
        audience: form.audience,
        device_target: form.device_target,
        display_trigger: form.display_trigger,
        delay_seconds: Number(form.delay_seconds),
        frequency: form.frequency,
        status: form.status,
        priority: Number(form.priority),
        starts_at: form.starts_at ? new Date(form.starts_at).toISOString() : null,
        ends_at: form.ends_at ? new Date(form.ends_at).toISOString() : null,
      };
      if (editingId) {
        await adminFetch(`/promotions/popups/${editingId}`, { method: 'PATCH', body: JSON.stringify(payload) });
      } else {
        await adminFetch('/promotions/popups', { method: 'POST', body: JSON.stringify(payload) });
      }
      setModalOpen(false);
      await load();
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Failed to save popup');
    } finally {
      setSaving(false);
    }
  };

  const setStatus = async (id: string, status: AdminPopup['status']) => {
    await adminFetch(`/promotions/popups/${id}`, { method: 'PATCH', body: JSON.stringify({ status }) });
    await load();
  };

  const duplicatePopup = async (id: string) => {
    await adminFetch(`/promotions/popups/${id}/duplicate`, { method: 'POST' });
    await load();
  };

  const deletePopup = async (id: string) => {
    await adminFetch(`/promotions/popups/${id}`, { method: 'DELETE' });
    await load();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="font-serif text-3xl font-semibold text-[#3D2430] flex items-center gap-2">
            <Layers size={24} className="text-[#8F3557]" /> Popup Management
          </h1>
          <p className="text-xs text-[#5E4F61] mt-1">
            Configure responsive promotional popups, targeting, frequency rules, scheduling, and analytics.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button onClick={() => void load()} className="px-3 py-2 rounded-xl border border-[#e5ddd5] bg-white text-xs font-medium text-[#5E4F61] hover:bg-[#faf7f4] flex items-center gap-1.5">
            <RefreshCw size={13} /> Refresh
          </button>
          <button onClick={openCreate} className="px-4 py-2 rounded-xl bg-[#8F3557] text-white text-xs font-semibold hover:bg-[#7A2B49] flex items-center gap-1.5">
            <Plus size={14} /> New Popup
          </button>
        </div>
      </div>

      {summary && (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
          <div className="rounded-2xl border border-[#e5ddd5] bg-white p-4"><div className="text-[11px] uppercase text-[#7A6B7D]">Total Impressions</div><div className="text-2xl font-serif font-semibold text-[#3D2430]">{summary.totals.impressions}</div></div>
          <div className="rounded-2xl border border-[#e5ddd5] bg-white p-4"><div className="text-[11px] uppercase text-[#7A6B7D]">Unique Viewers</div><div className="text-2xl font-serif font-semibold text-[#3D2430]">{summary.totals.unique_viewers}</div></div>
          <div className="rounded-2xl border border-[#e5ddd5] bg-white p-4"><div className="text-[11px] uppercase text-[#7A6B7D]">CTA Clicks</div><div className="text-2xl font-serif font-semibold text-[#3D2430]">{summary.totals.clicks}</div></div>
          <div className="rounded-2xl border border-[#e5ddd5] bg-white p-4"><div className="text-[11px] uppercase text-[#7A6B7D]">Dismissals</div><div className="text-2xl font-serif font-semibold text-[#3D2430]">{summary.totals.dismissals}</div></div>
        </div>
      )}

      {error && (
        <div className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-xs text-rose-800 flex items-center justify-between">
          <span>{error}</span>
          <button onClick={() => setError(null)}><X size={14} /></button>
        </div>
      )}

      {loading ? (
        <div className="p-8 text-center text-xs text-[#7A6B7D]">Loading popups…</div>
      ) : items.length === 0 ? (
        <div className="p-10 rounded-2xl border border-dashed border-[#e5ddd5] bg-white text-center text-xs text-[#7A6B7D]">
          No popups configured yet. Click &ldquo;New Popup&rdquo; to create one.
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          {items.map((p) => (
            <div key={p.id} className="rounded-2xl border border-[#e5ddd5] bg-white p-4 space-y-3">
              <div className="flex items-start justify-between gap-3">
                <div className="space-y-1">
                  <div className="flex items-center gap-2 flex-wrap">
                    <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold uppercase bg-[#F3EAE8] text-[#8F3557]">
                      {p.effective_status}
                    </span>
                    <span className="text-[11px] text-[#7A6B7D]">{p.frequency} · {p.device_target} · {p.audience} · P{p.priority}</span>
                  </div>
                  <h2 className="font-serif text-lg font-semibold text-[#3D2430]">{p.name}</h2>
                  <p className="text-xs text-[#5E4F61]">{p.title} — {p.description}</p>
                </div>
                {(p.desktop_media_url || p.mobile_media_url) && (
                  <img src={p.desktop_media_url || p.mobile_media_url || ''} alt={p.title} className="w-20 h-16 object-cover rounded-xl border border-[#e5ddd5] shrink-0" />
                )}
              </div>

              <div className="grid grid-cols-4 gap-2 rounded-xl bg-[#FAF7F4] p-2.5 text-center text-[11px]">
                <div><div className="font-semibold text-[#3D2430]">{p.analytics.impressions}</div><div className="text-[#7A6B7D]">Impressions</div></div>
                <div><div className="font-semibold text-[#3D2430]">{p.analytics.clicks}</div><div className="text-[#7A6B7D]">Clicks</div></div>
                <div><div className="font-semibold text-[#3D2430]">{p.analytics.dismissals}</div><div className="text-[#7A6B7D]">Dismissed</div></div>
                <div><div className="font-semibold text-[#3D2430]">{p.analytics.ctr_percent}%</div><div className="text-[#7A6B7D]">CTR</div></div>
              </div>

              <div className="flex items-center justify-between pt-1 border-t border-[#f0e9e4]">
                <span className="text-[11px] text-[#7A6B7D]">Pages: {(p.page_targets || ['*']).join(', ')}</span>
                <div className="flex items-center gap-1.5">
                  {p.status !== 'active' && (
                    <button onClick={() => void setStatus(p.id, 'active')} title="Activate" className="p-1.5 rounded-lg border border-emerald-200 bg-emerald-50 text-emerald-700 hover:bg-emerald-100"><Play size={13} /></button>
                  )}
                  {p.status === 'active' && (
                    <button onClick={() => void setStatus(p.id, 'paused')} title="Pause" className="p-1.5 rounded-lg border border-amber-200 bg-amber-50 text-amber-700 hover:bg-amber-100"><Pause size={13} /></button>
                  )}
                  <button onClick={() => openEdit(p)} title="Edit" className="p-1.5 rounded-lg border border-[#e5ddd5] text-[#5E4F61] hover:bg-[#FAF7F4]"><Edit3 size={13} /></button>
                  <button onClick={() => void duplicatePopup(p.id)} title="Duplicate" className="p-1.5 rounded-lg border border-[#e5ddd5] text-[#5E4F61] hover:bg-[#FAF7F4]"><Copy size={13} /></button>
                  <button onClick={() => void deletePopup(p.id)} title="Delete" className="p-1.5 rounded-lg border border-rose-200 text-rose-700 hover:bg-rose-50"><Trash2 size={13} /></button>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}

      {modalOpen && (
        <div className="fixed inset-0 z-50 bg-black/50 flex items-center justify-center p-4 overflow-y-auto">
          <div className="w-full max-w-4xl rounded-2xl bg-white border border-[#e5ddd5] p-6 grid grid-cols-1 lg:grid-cols-2 gap-6 max-h-[90vh] overflow-y-auto">
            <form onSubmit={handleSave} className="space-y-3">
              <div className="flex items-center justify-between">
                <h2 className="font-serif text-xl font-semibold text-[#3D2430]">{editingId ? 'Edit Popup' : 'Create Popup'}</h2>
                <button type="button" onClick={() => setModalOpen(false)}><X size={16} /></button>
              </div>
              <input required placeholder="Campaign Name" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} className="w-full px-3 py-2 rounded-xl border border-[#e5ddd5] text-xs" />
              <input required placeholder="Popup Headline" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} className="w-full px-3 py-2 rounded-xl border border-[#e5ddd5] text-xs" />
              <textarea required rows={3} placeholder="Popup Description" value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} className="w-full px-3 py-2 rounded-xl border border-[#e5ddd5] text-xs" />
              <div className="grid grid-cols-2 gap-2">
                <input required placeholder="Primary CTA Label" value={form.cta_label} onChange={(e) => setForm({ ...form, cta_label: e.target.value })} className="px-3 py-2 rounded-xl border border-[#e5ddd5] text-xs" />
                <input required placeholder="Primary CTA Destination" value={form.cta_url} onChange={(e) => setForm({ ...form, cta_url: e.target.value })} className="px-3 py-2 rounded-xl border border-[#e5ddd5] text-xs" />
              </div>
              <div className="grid grid-cols-2 gap-2">
                <input placeholder="Secondary CTA Label (opt)" value={form.secondary_cta_label} onChange={(e) => setForm({ ...form, secondary_cta_label: e.target.value })} className="px-3 py-2 rounded-xl border border-[#e5ddd5] text-xs" />
                <input placeholder="Secondary CTA Link (opt)" value={form.secondary_cta_url} onChange={(e) => setForm({ ...form, secondary_cta_url: e.target.value })} className="px-3 py-2 rounded-xl border border-[#e5ddd5] text-xs" />
              </div>
              <div className="grid grid-cols-3 gap-2">
                <select value={form.status} onChange={(e) => setForm({ ...form, status: e.target.value as AdminPopup['status'] })} className="px-2 py-2 rounded-xl border border-[#e5ddd5] text-xs">
                  <option value="draft">Draft</option>
                  <option value="active">Active</option>
                  <option value="paused">Paused</option>
                  <option value="expired">Expired</option>
                </select>
                <select value={form.audience} onChange={(e) => setForm({ ...form, audience: e.target.value as AdminPopup['audience'] })} className="px-2 py-2 rounded-xl border border-[#e5ddd5] text-xs">
                  <option value="all">All Users</option>
                  <option value="guest">Guests</option>
                  <option value="authenticated">Authenticated</option>
                  <option value="free">Free</option>
                  <option value="paid">Paid</option>
                </select>
                <select value={form.device_target} onChange={(e) => setForm({ ...form, device_target: e.target.value as AdminPopup['device_target'] })} className="px-2 py-2 rounded-xl border border-[#e5ddd5] text-xs">
                  <option value="all">All Devices</option>
                  <option value="desktop">Desktop</option>
                  <option value="mobile">Mobile</option>
                  <option value="tablet">Tablet</option>
                </select>
              </div>
              <div className="grid grid-cols-3 gap-2">
                <select value={form.frequency} onChange={(e) => setForm({ ...form, frequency: e.target.value as AdminPopup['frequency'] })} className="px-2 py-2 rounded-xl border border-[#e5ddd5] text-xs">
                  <option value="once_per_campaign">Once / Campaign</option>
                  <option value="once_per_session">Once / Session</option>
                  <option value="daily">Daily</option>
                  <option value="every_visit">Every Visit</option>
                </select>
                <select value={form.display_trigger} onChange={(e) => setForm({ ...form, display_trigger: e.target.value as AdminPopup['display_trigger'] })} className="px-2 py-2 rounded-xl border border-[#e5ddd5] text-xs">
                  <option value="on_open">On Open</option>
                  <option value="after_delay">After Delay</option>
                  <option value="on_navigation">On Navigation</option>
                </select>
                <input type="number" min={1} placeholder="Priority" value={form.priority} onChange={(e) => setForm({ ...form, priority: Number(e.target.value) })} className="px-2 py-2 rounded-xl border border-[#e5ddd5] text-xs" />
              </div>
              <input placeholder="Page Targets (*, /home, /discover)" value={form.page_targets_text} onChange={(e) => setForm({ ...form, page_targets_text: e.target.value })} className="w-full px-3 py-2 rounded-xl border border-[#e5ddd5] text-xs" />
              <div className="grid grid-cols-2 gap-2">
                <label className="text-[11px] text-[#7A6B7D]">Starts At<input type="datetime-local" value={form.starts_at} onChange={(e) => setForm({ ...form, starts_at: e.target.value })} className="mt-1 w-full px-2 py-1.5 rounded-xl border border-[#e5ddd5] text-xs text-[#3D2430]" /></label>
                <label className="text-[11px] text-[#7A6B7D]">Ends At<input type="datetime-local" value={form.ends_at} onChange={(e) => setForm({ ...form, ends_at: e.target.value })} className="mt-1 w-full px-2 py-1.5 rounded-xl border border-[#e5ddd5] text-xs text-[#3D2430]" /></label>
              </div>
              <div className="space-y-1.5">
                <div className="flex items-center justify-between text-[11px] text-[#7A6B7D]">
                  <span className="font-medium text-[#3D2430]">Creative Images</span>
                  <span>Recommended: 1200×600 (Desktop) · 800×800 or 1200×600 (Mobile)</span>
                </div>
                <div className="grid grid-cols-2 gap-2">
                  <label className="flex items-center justify-center gap-1.5 px-2 py-2 rounded-xl border border-dashed border-[#d8cbbd] text-[11px] text-[#5E4F61] cursor-pointer">
                    <Upload size={13} /> Desktop Image
                    <input type="file" accept=".png,.jpg,.jpeg,.webp" className="hidden" onChange={(e) => { const f = e.target.files?.[0]; if (f) void uploadSlot('desktop', f); }} />
                  </label>
                  <label className="flex items-center justify-center gap-1.5 px-2 py-2 rounded-xl border border-dashed border-[#d8cbbd] text-[11px] text-[#5E4F61] cursor-pointer">
                    <Upload size={13} /> Mobile Image
                    <input type="file" accept=".png,.jpg,.jpeg,.webp" className="hidden" onChange={(e) => { const f = e.target.files?.[0]; if (f) void uploadSlot('mobile', f); }} />
                  </label>
                </div>
              </div>
              <button type="submit" disabled={saving} className="w-full py-2.5 rounded-xl bg-[#8F3557] text-white text-xs font-semibold hover:bg-[#7A2B49] disabled:opacity-50">
                {saving ? 'Saving…' : editingId ? 'Save Popup' : 'Create Popup'}
              </button>
            </form>

            {/* Preview */}
            <div className="rounded-2xl bg-[#FAF7F4] border border-[#e5ddd5] p-4 flex flex-col gap-3">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold text-[#3D2430] flex items-center gap-1.5"><Eye size={13} /> Popup Preview</span>
                <div className="flex items-center gap-1">
                  <button type="button" onClick={() => setPreviewMode('desktop')} className={`px-2 py-1 rounded-lg text-[11px] ${previewMode === 'desktop' ? 'bg-[#8F3557] text-white' : 'bg-white text-[#5E4F61]'}`}><Monitor size={12} className="inline mr-1" />Desktop</button>
                  <button type="button" onClick={() => setPreviewMode('mobile')} className={`px-2 py-1 rounded-lg text-[11px] ${previewMode === 'mobile' ? 'bg-[#8F3557] text-white' : 'bg-white text-[#5E4F61]'}`}><Smartphone size={12} className="inline mr-1" />Mobile</button>
                </div>
              </div>
              <div className={`mx-auto rounded-2xl bg-[#17131E] text-[#F2EDE9] border border-[#35253F] overflow-hidden shadow-xl ${previewMode === 'mobile' ? 'w-64' : 'w-full'}`}>
                {(previewMode === 'mobile' ? (form.mobile_media_url || form.desktop_media_url) : (form.desktop_media_url || form.mobile_media_url)) && (
                  <img
                    src={(previewMode === 'mobile' ? (form.mobile_media_url || form.desktop_media_url) : (form.desktop_media_url || form.mobile_media_url)) || ''}
                    alt="Popup Preview"
                    className="w-full h-auto max-h-60 object-contain bg-[#17131E]"
                  />
                )}
                <div className="p-5 space-y-2.5">
                  <h3 className="font-serif text-xl font-semibold">{form.title || 'Popup Headline'}</h3>
                  <p className="text-xs text-[#F2EDE9]/80">{form.description || 'Popup description preview.'}</p>
                  <div className="flex flex-wrap gap-2 pt-2">
                    <span className="px-4 py-1.5 rounded-full bg-[#C77D96] text-white text-xs font-semibold">{form.cta_label || 'Explore'}</span>
                    {form.secondary_cta_label && <span className="px-4 py-1.5 rounded-full border border-[#35253F] text-xs">{form.secondary_cta_label}</span>}
                    <span className="px-3 py-1.5 text-xs text-[#F2EDE9]/60">{form.close_label || 'Close'}</span>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
