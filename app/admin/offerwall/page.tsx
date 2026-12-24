'use client';

import React, { useCallback, useEffect, useState } from 'react';
import {
  Archive, Copy, Edit3, Eye, Monitor, Pause, Play, Plus, RefreshCw, Smartphone, Sparkles, Trash2, Upload, X,
} from 'lucide-react';
import { adminFetch } from '../../../lib/admin-client';

interface OfferAnalytics {
  impressions: number;
  unique_viewers: number;
  clicks: number;
  dismissals: number;
  ctr_percent: number;
}

interface AdminOffer {
  id: string;
  slug: string;
  title: string;
  description: string;
  badge_text: string | null;
  cta_label: string;
  cta_url: string;
  creative_media_key: string | null;
  creative_url: string | null;
  status: 'draft' | 'scheduled' | 'published' | 'paused' | 'archived';
  effective_status: string;
  audience: 'all' | 'guest' | 'authenticated' | 'free' | 'paid';
  page_targets: string[];
  priority: number;
  display_order: number;
  starts_at: string | null;
  ends_at: string | null;
  created_at: string;
  updated_at: string;
  analytics: OfferAnalytics;
}

interface AuditEntry {
  id: string;
  admin_email: string;
  action: string;
  resource_id: string | null;
  created_at: string;
}

const EMPTY_FORM = {
  title: '',
  description: '',
  badge_text: '',
  cta_label: 'Explore Shanaya',
  cta_url: '/home',
  creative_media_key: '' as string | null,
  creative_url: '' as string | null,
  status: 'draft' as AdminOffer['status'],
  audience: 'all' as AdminOffer['audience'],
  page_targets_text: '*',
  priority: 100,
  display_order: 0,
  starts_at: '',
  ends_at: '',
};

export default function AdminOfferWallPage() {
  const [items, setItems] = useState<AdminOffer[]>([]);
  const [auditLogs, setAuditLogs] = useState<AuditEntry[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [modalOpen, setModalOpen] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [form, setForm] = useState(EMPTY_FORM);
  const [saving, setSaving] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [previewMode, setPreviewMode] = useState<'desktop' | 'mobile'>('desktop');

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await adminFetch<{ items: AdminOffer[]; audit_logs: AuditEntry[] }>('/promotions/offers');
      setItems(res.items || []);
      setAuditLogs(res.audit_logs || []);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Failed to load OfferWall');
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

  const openEdit = (item: AdminOffer) => {
    setEditingId(item.id);
    setForm({
      title: item.title,
      description: item.description,
      badge_text: item.badge_text || '',
      cta_label: item.cta_label,
      cta_url: item.cta_url,
      creative_media_key: item.creative_media_key,
      creative_url: item.creative_url,
      status: item.status,
      audience: item.audience,
      page_targets_text: (item.page_targets || ['*']).join(', '),
      priority: item.priority,
      display_order: item.display_order,
      starts_at: item.starts_at ? item.starts_at.slice(0, 16) : '',
      ends_at: item.ends_at ? item.ends_at.slice(0, 16) : '',
    });
    setModalOpen(true);
  };

  const handleUpload = async (file: File) => {
    setUploading(true);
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
      setForm((prev) => ({ ...prev, creative_media_key: data.media_key, creative_url: data.media_url }));
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Creative upload failed');
    } finally {
      setUploading(false);
    }
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError(null);
    try {
      const payload = {
        title: form.title,
        description: form.description,
        badge_text: form.badge_text || null,
        cta_label: form.cta_label,
        cta_url: form.cta_url,
        creative_media_key: form.creative_media_key || null,
        status: form.status,
        audience: form.audience,
        page_targets: form.page_targets_text.split(',').map((s) => s.trim()).filter(Boolean),
        priority: Number(form.priority),
        display_order: Number(form.display_order),
        starts_at: form.starts_at ? new Date(form.starts_at).toISOString() : null,
        ends_at: form.ends_at ? new Date(form.ends_at).toISOString() : null,
      };
      if (editingId) {
        await adminFetch(`/promotions/offers/${editingId}`, { method: 'PATCH', body: JSON.stringify(payload) });
      } else {
        await adminFetch('/promotions/offers', { method: 'POST', body: JSON.stringify(payload) });
      }
      setModalOpen(false);
      await load();
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Save failed');
    } finally {
      setSaving(false);
    }
  };

  const setStatus = async (id: string, status: AdminOffer['status']) => {
    await adminFetch(`/promotions/offers/${id}`, { method: 'PATCH', body: JSON.stringify({ status }) });
    await load();
  };

  const duplicateOffer = async (id: string) => {
    await adminFetch(`/promotions/offers/${id}/duplicate`, { method: 'POST' });
    await load();
  };

  const deleteOffer = async (id: string) => {
    await adminFetch(`/promotions/offers/${id}`, { method: 'DELETE' });
    await load();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="font-serif text-3xl font-semibold text-[#3D2430] flex items-center gap-2">
            <Sparkles size={24} className="text-[#8F3557]" /> Promotional OfferWall
          </h1>
          <p className="text-xs text-[#5E4F61] mt-1">
            Informational offers &amp; announcements manager (no task-based rewards). Changes take effect without editing code.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button onClick={() => void load()} className="px-3 py-2 rounded-xl border border-[#e5ddd5] bg-white text-xs font-medium text-[#5E4F61] hover:bg-[#faf7f4] flex items-center gap-1.5">
            <RefreshCw size={13} /> Refresh
          </button>
          <button onClick={openCreate} className="px-4 py-2 rounded-xl bg-[#8F3557] text-white text-xs font-semibold hover:bg-[#7A2B49] flex items-center gap-1.5">
            <Plus size={14} /> New Offer
          </button>
        </div>
      </div>

      {error && (
        <div className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-xs text-rose-800 flex items-center justify-between">
          <span>{error}</span>
          <button onClick={() => setError(null)}><X size={14} /></button>
        </div>
      )}

      {loading ? (
        <div className="p-8 text-center text-xs text-[#7A6B7D]">Loading OfferWall campaigns…</div>
      ) : items.length === 0 ? (
        <div className="p-10 rounded-2xl border border-dashed border-[#e5ddd5] bg-white text-center text-xs text-[#7A6B7D]">
          No OfferWall campaigns yet. Click &ldquo;New Offer&rdquo; to create one.
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          {items.map((item) => (
            <div key={item.id} className="rounded-2xl border border-[#e5ddd5] bg-white p-4 flex flex-col justify-between gap-3">
              <div className="flex items-start justify-between gap-3">
                <div className="space-y-1">
                  <div className="flex items-center gap-2 flex-wrap">
                    <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold uppercase bg-[#F3EAE8] text-[#8F3557]">
                      {item.effective_status}
                    </span>
                    <span className="text-[11px] text-[#7A6B7D]">Audience: {item.audience} · Order #{item.display_order} · P{item.priority}</span>
                  </div>
                  <h2 className="font-serif text-lg font-semibold text-[#3D2430]">{item.title}</h2>
                  <p className="text-xs text-[#5E4F61] line-clamp-2">{item.description}</p>
                </div>
                {item.creative_url && (
                  <img src={item.creative_url} alt={item.title} className="w-20 h-16 object-cover rounded-xl border border-[#e5ddd5] shrink-0" />
                )}
              </div>

              <div className="grid grid-cols-4 gap-2 rounded-xl bg-[#FAF7F4] p-2.5 text-center text-[11px]">
                <div><div className="font-semibold text-[#3D2430]">{item.analytics.impressions}</div><div className="text-[#7A6B7D]">Impressions</div></div>
                <div><div className="font-semibold text-[#3D2430]">{item.analytics.unique_viewers}</div><div className="text-[#7A6B7D]">Viewers</div></div>
                <div><div className="font-semibold text-[#3D2430]">{item.analytics.clicks}</div><div className="text-[#7A6B7D]">Clicks</div></div>
                <div><div className="font-semibold text-[#3D2430]">{item.analytics.ctr_percent}%</div><div className="text-[#7A6B7D]">CTR</div></div>
              </div>

              <div className="flex flex-wrap items-center justify-between gap-2 pt-1 border-t border-[#f0e9e4]">
                <div className="text-[11px] text-[#7A6B7D]">CTA: <span className="font-medium text-[#3D2430]">{item.cta_label}</span> → {item.cta_url}</div>
                <div className="flex items-center gap-1.5">
                  {item.status !== 'published' && (
                    <button onClick={() => void setStatus(item.id, 'published')} title="Publish" className="p-1.5 rounded-lg border border-emerald-200 bg-emerald-50 text-emerald-700 hover:bg-emerald-100"><Play size={13} /></button>
                  )}
                  {item.status === 'published' && (
                    <button onClick={() => void setStatus(item.id, 'paused')} title="Pause" className="p-1.5 rounded-lg border border-amber-200 bg-amber-50 text-amber-700 hover:bg-amber-100"><Pause size={13} /></button>
                  )}
                  <button onClick={() => openEdit(item)} title="Edit" className="p-1.5 rounded-lg border border-[#e5ddd5] text-[#5E4F61] hover:bg-[#FAF7F4]"><Edit3 size={13} /></button>
                  <button onClick={() => void duplicateOffer(item.id)} title="Duplicate" className="p-1.5 rounded-lg border border-[#e5ddd5] text-[#5E4F61] hover:bg-[#FAF7F4]"><Copy size={13} /></button>
                  <button onClick={() => void setStatus(item.id, 'archived')} title="Archive" className="p-1.5 rounded-lg border border-[#e5ddd5] text-[#5E4F61] hover:bg-[#FAF7F4]"><Archive size={13} /></button>
                  <button onClick={() => void deleteOffer(item.id)} title="Delete" className="p-1.5 rounded-lg border border-rose-200 text-rose-700 hover:bg-rose-50"><Trash2 size={13} /></button>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}

      {auditLogs.length > 0 && (
        <div className="rounded-2xl border border-[#e5ddd5] bg-white p-4">
          <h3 className="font-serif text-base font-semibold text-[#3D2430] mb-2">Recent OfferWall Audit History</h3>
          <div className="space-y-1.5 max-h-48 overflow-y-auto text-xs text-[#5E4F61]">
            {auditLogs.map((a) => (
              <div key={a.id} className="flex items-center justify-between py-1 border-b border-[#f5efe9] last:border-0">
                <span><strong className="text-[#3D2430]">{a.action}</strong> · {a.admin_email}</span>
                <span className="text-[11px] text-[#7A6B7D]">{new Date(a.created_at).toLocaleString()}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {modalOpen && (
        <div className="fixed inset-0 z-50 bg-black/50 flex items-center justify-center p-4 overflow-y-auto">
          <div className="w-full max-w-4xl rounded-2xl bg-white border border-[#e5ddd5] p-6 grid grid-cols-1 lg:grid-cols-2 gap-6 max-h-[90vh] overflow-y-auto">
            <form onSubmit={handleSave} className="space-y-3">
              <div className="flex items-center justify-between">
                <h2 className="font-serif text-xl font-semibold text-[#3D2430]">{editingId ? 'Edit Offer' : 'Create Offer'}</h2>
                <button type="button" onClick={() => setModalOpen(false)}><X size={16} /></button>
              </div>
              <input required placeholder="Offer Title" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} className="w-full px-3 py-2 rounded-xl border border-[#e5ddd5] text-xs" />
              <textarea required rows={3} placeholder="Description" value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} className="w-full px-3 py-2 rounded-xl border border-[#e5ddd5] text-xs" />
              <div className="grid grid-cols-2 gap-2">
                <input placeholder="Badge (e.g. Limited Time)" value={form.badge_text} onChange={(e) => setForm({ ...form, badge_text: e.target.value })} className="px-3 py-2 rounded-xl border border-[#e5ddd5] text-xs" />
                <select value={form.status} onChange={(e) => setForm({ ...form, status: e.target.value as AdminOffer['status'] })} className="px-3 py-2 rounded-xl border border-[#e5ddd5] text-xs">
                  <option value="draft">Draft</option>
                  <option value="scheduled">Scheduled</option>
                  <option value="published">Published</option>
                  <option value="paused">Paused</option>
                  <option value="archived">Archived</option>
                </select>
              </div>
              <div className="grid grid-cols-2 gap-2">
                <input required placeholder="CTA Label" value={form.cta_label} onChange={(e) => setForm({ ...form, cta_label: e.target.value })} className="px-3 py-2 rounded-xl border border-[#e5ddd5] text-xs" />
                <input required placeholder="CTA Link (/home or https://...)" value={form.cta_url} onChange={(e) => setForm({ ...form, cta_url: e.target.value })} className="px-3 py-2 rounded-xl border border-[#e5ddd5] text-xs" />
              </div>
              <div className="grid grid-cols-3 gap-2">
                <select value={form.audience} onChange={(e) => setForm({ ...form, audience: e.target.value as AdminOffer['audience'] })} className="px-3 py-2 rounded-xl border border-[#e5ddd5] text-xs">
                  <option value="all">All Users</option>
                  <option value="guest">Guests Only</option>
                  <option value="authenticated">Signed In</option>
                  <option value="free">Free Tier</option>
                  <option value="paid">Paid Members</option>
                </select>
                <input type="number" min={1} placeholder="Priority" value={form.priority} onChange={(e) => setForm({ ...form, priority: Number(e.target.value) })} className="px-3 py-2 rounded-xl border border-[#e5ddd5] text-xs" />
                <input type="number" min={0} placeholder="Order" value={form.display_order} onChange={(e) => setForm({ ...form, display_order: Number(e.target.value) })} className="px-3 py-2 rounded-xl border border-[#e5ddd5] text-xs" />
              </div>
              <input placeholder="Page Targets (*, /home, /discover)" value={form.page_targets_text} onChange={(e) => setForm({ ...form, page_targets_text: e.target.value })} className="w-full px-3 py-2 rounded-xl border border-[#e5ddd5] text-xs" />
              <div className="grid grid-cols-2 gap-2">
                <label className="text-[11px] text-[#7A6B7D]">Starts At<input type="datetime-local" value={form.starts_at} onChange={(e) => setForm({ ...form, starts_at: e.target.value })} className="mt-1 w-full px-2 py-1.5 rounded-xl border border-[#e5ddd5] text-xs text-[#3D2430]" /></label>
                <label className="text-[11px] text-[#7A6B7D]">Ends At<input type="datetime-local" value={form.ends_at} onChange={(e) => setForm({ ...form, ends_at: e.target.value })} className="mt-1 w-full px-2 py-1.5 rounded-xl border border-[#e5ddd5] text-xs text-[#3D2430]" /></label>
              </div>
              <div className="space-y-1.5">
                <div className="flex items-center justify-between text-[11px] text-[#7A6B7D]">
                  <span className="font-medium text-[#3D2430]">Banner Image</span>
                  <span>Recommended: 1200×600 or 800×800 px</span>
                </div>
                <label className="flex items-center gap-2 px-3 py-2 rounded-xl border border-dashed border-[#d8cbbd] text-xs text-[#5E4F61] cursor-pointer hover:bg-[#FAF7F4]">
                  <Upload size={14} /> {uploading ? 'Uploading…' : 'Upload Campaign Creative (PNG/JPG/WEBP)'}
                  <input type="file" accept=".png,.jpg,.jpeg,.webp" className="hidden" onChange={(e) => { const f = e.target.files?.[0]; if (f) void handleUpload(f); }} />
                </label>
              </div>
              <button type="submit" disabled={saving} className="w-full py-2.5 rounded-xl bg-[#8F3557] text-white text-xs font-semibold hover:bg-[#7A2B49] disabled:opacity-50">
                {saving ? 'Saving…' : editingId ? 'Save Changes' : 'Create Campaign'}
              </button>
            </form>

            {/* Mobile & Desktop Preview */}
            <div className="rounded-2xl bg-[#FAF7F4] border border-[#e5ddd5] p-4 flex flex-col gap-3">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold text-[#3D2430] flex items-center gap-1.5"><Eye size={13} /> Live Preview</span>
                <div className="flex items-center gap-1">
                  <button type="button" onClick={() => setPreviewMode('desktop')} className={`px-2 py-1 rounded-lg text-[11px] ${previewMode === 'desktop' ? 'bg-[#8F3557] text-white' : 'bg-white text-[#5E4F61]'}`}><Monitor size={12} className="inline mr-1" />Desktop</button>
                  <button type="button" onClick={() => setPreviewMode('mobile')} className={`px-2 py-1 rounded-lg text-[11px] ${previewMode === 'mobile' ? 'bg-[#8F3557] text-white' : 'bg-white text-[#5E4F61]'}`}><Smartphone size={12} className="inline mr-1" />Mobile</button>
                </div>
              </div>
              <div className={`mx-auto rounded-2xl bg-[#17131E] text-[#F2EDE9] border border-[#35253F] overflow-hidden shadow-lg ${previewMode === 'mobile' ? 'w-64' : 'w-full'}`}>
                {form.creative_url && <img src={form.creative_url} alt="Preview" className="w-full h-auto max-h-60 object-contain bg-[#17131E]" />}
                <div className="p-4 space-y-2">
                  {form.badge_text && <span className="inline-block px-2 py-0.5 rounded-full text-[10px] font-semibold bg-[#D5AE78]/20 text-[#D5AE78]">{form.badge_text}</span>}
                  <h3 className="font-serif text-lg font-semibold">{form.title || 'Offer Title'}</h3>
                  <p className="text-xs text-[#F2EDE9]/75">{form.description || 'Offer description preview will appear here.'}</p>
                  <div className="pt-2">
                    <span className="inline-block px-4 py-1.5 rounded-full bg-[#C77D96] text-white text-xs font-semibold">{form.cta_label || 'Explore'}</span>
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
