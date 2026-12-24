'use client';

import React, { useEffect, useState } from 'react';
import { Plus, Pencil, Trash2, CheckCircle2, XCircle, Eye, EyeOff, RefreshCw, X } from 'lucide-react';
import { adminFetch } from '../../../lib/admin-client';
import { AdminAlertBanners, AdminPageHeader } from '../_components/AdminUI';

interface PolicySection {
  heading: string;
  paragraphs: string[];
}

interface LegalPolicyRecord {
  slug: string;
  title: string;
  short_label: string;
  subtitle: string;
  version: string;
  effective_date: string;
  operator: string;
  is_active: boolean;
  show_in_footer: boolean;
  sort_order: number;
  sections: PolicySection[];
}

const EMPTY_POLICY: LegalPolicyRecord = {
  slug: '',
  title: '',
  short_label: '',
  subtitle: '',
  version: 'v1.0',
  effective_date: new Date().toISOString().slice(0, 10),
  operator: 'Antricore Tech Ventures',
  is_active: true,
  show_in_footer: true,
  sort_order: 10,
  sections: [{ heading: '1. Overview', paragraphs: [''] }],
};

export default function AdminLegalPoliciesPage() {
  const [items, setItems] = useState<LegalPolicyRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [editing, setEditing] = useState<LegalPolicyRecord | null>(null);
  const [isNew, setIsNew] = useState(false);

  const loadPolicies = () => {
    setLoading(true);
    adminFetch<{ items: LegalPolicyRecord[] }>('/legal-policies')
      .then((res) => {
        setItems(res.items || []);
        setLoading(false);
      })
      .catch((err) => {
        setError(err.message || 'Could not load legal policies.');
        setLoading(false);
      });
  };

  useEffect(() => {
    loadPolicies();
  }, []);

  const handleToggleActive = async (policy: LegalPolicyRecord) => {
    setBusy(true);
    setError(null);
    setSuccess(null);
    try {
      await adminFetch(`/legal-policies/${encodeURIComponent(policy.slug)}`, {
        method: 'PUT',
        body: JSON.stringify({ ...policy, is_active: !policy.is_active }),
      });
      setSuccess(`"${policy.title}" marked ${!policy.is_active ? 'Active' : 'Inactive'}.`);
      loadPolicies();
    } catch (err: any) {
      setError(err.message || 'Could not update policy status.');
    } finally {
      setBusy(false);
    }
  };

  const handleToggleFooter = async (policy: LegalPolicyRecord) => {
    setBusy(true);
    setError(null);
    setSuccess(null);
    try {
      await adminFetch(`/legal-policies/${encodeURIComponent(policy.slug)}`, {
        method: 'PUT',
        body: JSON.stringify({ ...policy, show_in_footer: !policy.show_in_footer }),
      });
      setSuccess(`"${policy.title}" ${!policy.show_in_footer ? 'shown in' : 'hidden from'} footer.`);
      loadPolicies();
    } catch (err: any) {
      setError(err.message || 'Could not update footer visibility.');
    } finally {
      setBusy(false);
    }
  };

  const handleDelete = async (policy: LegalPolicyRecord) => {
    if (!window.confirm(`Delete "${policy.title}" (/legal/${policy.slug})?`)) return;
    setBusy(true);
    setError(null);
    setSuccess(null);
    try {
      await adminFetch(`/legal-policies/${encodeURIComponent(policy.slug)}`, { method: 'DELETE' });
      setSuccess(`Deleted "${policy.title}".`);
      loadPolicies();
    } catch (err: any) {
      setError(err.message || 'Could not delete policy.');
    } finally {
      setBusy(false);
    }
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editing) return;
    setBusy(true);
    setError(null);
    setSuccess(null);
    const cleanedSections = editing.sections
      .map((s) => ({
        heading: s.heading.trim(),
        paragraphs: s.paragraphs.map((p) => p.trim()).filter(Boolean),
      }))
      .filter((s) => s.heading && s.paragraphs.length > 0);
    const payload = {
      ...editing,
      slug: editing.slug.trim().toLowerCase(),
      title: editing.title.trim(),
      short_label: editing.short_label.trim() || editing.title.trim().slice(0, 16),
      sections: cleanedSections,
    };
    try {
      if (isNew) {
        await adminFetch('/legal-policies', { method: 'POST', body: JSON.stringify(payload) });
        setSuccess(`Created policy "${payload.title}".`);
      } else {
        await adminFetch(`/legal-policies/${encodeURIComponent(payload.slug)}`, {
          method: 'PUT',
          body: JSON.stringify(payload),
        });
        setSuccess(`Updated policy "${payload.title}".`);
      }
      setEditing(null);
      loadPolicies();
    } catch (err: any) {
      setError(err.message || 'Failed to save policy.');
    } finally {
      setBusy(false);
    }
  };

  const handleSyncDefaults = async () => {
    if (!confirm('Sync all 9 legal policies to the latest production templates? Any custom edits to default slugs will be overwritten.')) return;
    setBusy(true);
    setError(null);
    setSuccess(null);
    try {
      await adminFetch('/legal-policies/sync-defaults', { method: 'POST' });
      setSuccess('All 9 legal policies synced to production templates.');
      loadPolicies();
    } catch (err: any) {
      setError(err.message || 'Failed to sync default templates.');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6">
      <AdminPageHeader
        title="Legal & Policies"
        subtitle="Add, edit, delete, and toggle active status or footer visibility for all legal and support pages"
        action={
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={handleSyncDefaults}
              disabled={busy || loading}
              className="inline-flex items-center gap-1.5 rounded-xl border border-[#E4DBD1] bg-white px-3 py-2 text-xs font-medium text-[#5E4F61] hover:text-[#221A24] disabled:opacity-50"
            >
              <span>Sync Templates</span>
            </button>
            <button
              type="button"
              onClick={loadPolicies}
              disabled={loading}
              className="inline-flex items-center gap-1.5 rounded-xl border border-[#E4DBD1] bg-white px-3 py-2 text-xs font-medium text-[#5E4F61] hover:text-[#221A24]"
            >
              <RefreshCw size={14} className={loading ? 'animate-spin' : ''} />
              <span>Refresh</span>
            </button>
            <button
              type="button"
              onClick={() => {
                setIsNew(true);
                setEditing({ ...EMPTY_POLICY, sort_order: items.length + 1 });
              }}
              className="inline-flex items-center gap-1.5 rounded-xl bg-[#8F3557] px-3.5 py-2 text-xs font-semibold text-white hover:opacity-90"
            >
              <Plus size={14} />
              <span>Add Policy</span>
            </button>
          </div>
        }
      />

      <AdminAlertBanners
        error={error}
        success={success}
        onClearError={() => setError(null)}
        onClearSuccess={() => setSuccess(null)}
      />

      <div className="overflow-hidden rounded-2xl border border-[#E4DBD1] bg-white shadow-sm">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-[#E4DBD1] bg-[#F4EFE9] font-mono text-[11px] uppercase text-[#5E4F61]">
              <tr>
                <th className="p-4">Policy Title</th>
                <th className="p-4">Footer Label</th>
                <th className="p-4">Slug</th>
                <th className="p-4">Version</th>
                <th className="p-4">Status</th>
                <th className="p-4">Footer</th>
                <th className="p-4 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#EFE8DF]">
              {items.map((p) => (
                <tr key={p.slug} className="hover:bg-[#FBF9F6]">
                  <td className="p-4">
                    <p className="font-semibold text-[#221A24]">{p.title}</p>
                    <p className="mt-0.5 line-clamp-1 text-[11px] text-[#5E4F61]">{p.subtitle}</p>
                  </td>
                  <td className="p-4 text-[#221A24]">{p.short_label}</td>
                  <td className="p-4 font-mono text-[11px] text-[#5E4F61]">/legal/{p.slug}</td>
                  <td className="p-4 font-mono text-[11px] text-[#5E4F61]">
                    {p.version} · {p.effective_date}
                  </td>
                  <td className="p-4">
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => void handleToggleActive(p)}
                      className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-1 text-[11px] font-medium ${
                        p.is_active
                          ? 'border-emerald-200 bg-emerald-50 text-emerald-700'
                          : 'border-rose-200 bg-rose-50 text-rose-700'
                      }`}
                    >
                      {p.is_active ? <CheckCircle2 size={12} /> : <XCircle size={12} />}
                      <span>{p.is_active ? 'Active' : 'Inactive'}</span>
                    </button>
                  </td>
                  <td className="p-4">
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => void handleToggleFooter(p)}
                      className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-1 text-[11px] font-medium ${
                        p.show_in_footer
                          ? 'border-[#D5AE78]/60 bg-[#D5AE78]/15 text-[#7A541C]'
                          : 'border-[#E4DBD1] bg-[#F4EFE9] text-[#5E4F61]'
                      }`}
                    >
                      {p.show_in_footer ? <Eye size={12} /> : <EyeOff size={12} />}
                      <span>{p.show_in_footer ? 'Shown' : 'Hidden'}</span>
                    </button>
                  </td>
                  <td className="p-4 text-right">
                    <div className="inline-flex items-center gap-1.5">
                      <button
                        type="button"
                        onClick={() => {
                          setIsNew(false);
                          setEditing(JSON.parse(JSON.stringify(p)));
                        }}
                        className="rounded-lg border border-[#E4DBD1] bg-white p-1.5 text-[#5E4F61] hover:border-[#8F3557] hover:text-[#8F3557]"
                        aria-label={`Edit ${p.title}`}
                      >
                        <Pencil size={13} />
                      </button>
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => void handleDelete(p)}
                        className="rounded-lg border border-[#E4DBD1] bg-white p-1.5 text-[#5E4F61] hover:border-rose-400 hover:text-rose-700"
                        aria-label={`Delete ${p.title}`}
                      >
                        <Trash2 size={13} />
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
              {!loading && items.length === 0 && (
                <tr>
                  <td colSpan={7} className="p-8 text-center text-[#5E4F61]">
                    No policies found. Click &ldquo;Add Policy&rdquo; to create one.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Add / Edit Policy Modal */}
      {editing && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4 backdrop-blur-sm">
          <form
            onSubmit={handleSave}
            className="max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-2xl border border-[#E4DBD1] bg-white p-6 shadow-xl space-y-4"
          >
            <div className="flex items-center justify-between border-b border-[#E4DBD1] pb-3">
              <h2 className="font-serif text-xl font-semibold text-[#221A24]">
                {isNew ? 'Add New Policy' : `Edit ${editing.title}`}
              </h2>
              <button
                type="button"
                onClick={() => setEditing(null)}
                className="rounded-lg p-1.5 text-[#5E4F61] hover:bg-[#F4EFE9]"
              >
                <X size={16} />
              </button>
            </div>

            <div className="grid gap-3 sm:grid-cols-2">
              <div>
                <label className="mb-1 block text-[11px] font-medium text-[#5E4F61]">Title *</label>
                <input
                  required
                  value={editing.title}
                  onChange={(e) => setEditing({ ...editing, title: e.target.value })}
                  className="w-full rounded-xl border border-[#E4DBD1] bg-[#FBF9F6] px-3 py-2 text-xs text-[#221A24]"
                />
              </div>
              <div>
                <label className="mb-1 block text-[11px] font-medium text-[#5E4F61]">Slug (URL path) *</label>
                <input
                  required
                  disabled={!isNew}
                  value={editing.slug}
                  onChange={(e) => setEditing({ ...editing, slug: e.target.value })}
                  placeholder="e.g. cookie-policy"
                  className="w-full rounded-xl border border-[#E4DBD1] bg-[#FBF9F6] px-3 py-2 font-mono text-xs text-[#221A24] disabled:opacity-60"
                />
              </div>
              <div>
                <label className="mb-1 block text-[11px] font-medium text-[#5E4F61]">Footer Label *</label>
                <input
                  required
                  value={editing.short_label}
                  onChange={(e) => setEditing({ ...editing, short_label: e.target.value })}
                  placeholder="e.g. Cookies"
                  className="w-full rounded-xl border border-[#E4DBD1] bg-[#FBF9F6] px-3 py-2 text-xs text-[#221A24]"
                />
              </div>
              <div>
                <label className="mb-1 block text-[11px] font-medium text-[#5E4F61]">Sort Order</label>
                <input
                  type="number"
                  value={editing.sort_order}
                  onChange={(e) => setEditing({ ...editing, sort_order: Number(e.target.value) || 0 })}
                  className="w-full rounded-xl border border-[#E4DBD1] bg-[#FBF9F6] px-3 py-2 text-xs text-[#221A24]"
                />
              </div>
              <div>
                <label className="mb-1 block text-[11px] font-medium text-[#5E4F61]">Version</label>
                <input
                  value={editing.version}
                  onChange={(e) => setEditing({ ...editing, version: e.target.value })}
                  className="w-full rounded-xl border border-[#E4DBD1] bg-[#FBF9F6] px-3 py-2 font-mono text-xs text-[#221A24]"
                />
              </div>
              <div>
                <label className="mb-1 block text-[11px] font-medium text-[#5E4F61]">Effective Date</label>
                <input
                  type="date"
                  value={editing.effective_date}
                  onChange={(e) => setEditing({ ...editing, effective_date: e.target.value })}
                  className="w-full rounded-xl border border-[#E4DBD1] bg-[#FBF9F6] px-3 py-2 text-xs text-[#221A24]"
                />
              </div>
            </div>

            <div>
              <label className="mb-1 block text-[11px] font-medium text-[#5E4F61]">Subtitle / Summary</label>
              <input
                value={editing.subtitle}
                onChange={(e) => setEditing({ ...editing, subtitle: e.target.value })}
                className="w-full rounded-xl border border-[#E4DBD1] bg-[#FBF9F6] px-3 py-2 text-xs text-[#221A24]"
              />
            </div>

            <div>
              <label className="mb-1 block text-[11px] font-medium text-[#5E4F61]">Operator</label>
              <input
                value={editing.operator}
                onChange={(e) => setEditing({ ...editing, operator: e.target.value })}
                className="w-full rounded-xl border border-[#E4DBD1] bg-[#FBF9F6] px-3 py-2 text-xs text-[#221A24]"
              />
            </div>

            <div className="flex flex-wrap gap-5 pt-1 text-xs text-[#221A24]">
              <label className="inline-flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={editing.is_active}
                  onChange={(e) => setEditing({ ...editing, is_active: e.target.checked })}
                />
                <span>Active (publicly visible)</span>
              </label>
              <label className="inline-flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={editing.show_in_footer}
                  onChange={(e) => setEditing({ ...editing, show_in_footer: e.target.checked })}
                />
                <span>Show link in Footer</span>
              </label>
            </div>

            {/* Sections Editor */}
            <div className="space-y-3 border-t border-[#E4DBD1] pt-3">
              <div className="flex items-center justify-between">
                <h3 className="text-xs font-semibold uppercase tracking-wider text-[#5E4F61]">
                  Policy Sections
                </h3>
                <button
                  type="button"
                  onClick={() =>
                    setEditing({
                      ...editing,
                      sections: [
                        ...editing.sections,
                        { heading: `${editing.sections.length + 1}. Section`, paragraphs: [''] },
                      ],
                    })
                  }
                  className="text-xs font-medium text-[#8F3557] hover:underline"
                >
                  + Add Section
                </button>
              </div>
              {editing.sections.map((section, idx) => (
                <div key={idx} className="space-y-2 rounded-xl border border-[#E4DBD1] bg-[#FBF9F6] p-3">
                  <div className="flex items-center gap-2">
                    <input
                      value={section.heading}
                      onChange={(e) => {
                        const next = [...editing.sections];
                        next[idx] = { ...section, heading: e.target.value };
                        setEditing({ ...editing, sections: next });
                      }}
                      placeholder="Section heading"
                      className="flex-1 rounded-lg border border-[#E4DBD1] bg-white px-2.5 py-1.5 text-xs font-medium text-[#221A24]"
                    />
                    {editing.sections.length > 1 && (
                      <button
                        type="button"
                        onClick={() => {
                          setEditing({
                            ...editing,
                            sections: editing.sections.filter((_, i) => i !== idx),
                          });
                        }}
                        className="rounded-lg p-1.5 text-rose-600 hover:bg-rose-50"
                      >
                        <Trash2 size={13} />
                      </button>
                    )}
                  </div>
                  <textarea
                    rows={3}
                    value={Array.isArray(section.paragraphs) ? section.paragraphs.join('\n\n') : ''}
                    onChange={(e) => {
                      const next = [...editing.sections];
                      next[idx] = { ...section, paragraphs: e.target.value.split(/\n{2,}/) };
                      setEditing({ ...editing, sections: next });
                    }}
                    placeholder="Paragraph text (separate paragraphs with a blank line)"
                    className="w-full rounded-lg border border-[#E4DBD1] bg-white px-2.5 py-1.5 text-xs text-[#221A24]"
                  />
                </div>
              ))}
            </div>

            <div className="flex justify-end gap-2 border-t border-[#E4DBD1] pt-4">
              <button
                type="button"
                onClick={() => setEditing(null)}
                className="rounded-xl border border-[#E4DBD1] bg-white px-4 py-2 text-xs font-medium text-[#5E4F61]"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={busy}
                className="rounded-xl bg-[#8F3557] px-5 py-2 text-xs font-semibold text-white hover:opacity-90 disabled:opacity-60"
              >
                {busy ? 'Saving…' : 'Save Policy'}
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
