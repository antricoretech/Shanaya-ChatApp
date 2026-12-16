'use client';

import React, { useEffect, useState } from 'react';
import { KeyRound, RotateCcw, Save, Sliders, Upload, Wifi } from 'lucide-react';
import { adminFetch } from '../../../lib/admin-client';
import { AdminAlertBanners, AdminPageHeader } from '../_components/AdminUI';

interface RuntimeSettingItem {
  key: string;
  category: string;
  label: string;
  value_type: 'str' | 'int' | 'float' | 'bool' | 'secret';
  description: string;
  options: string[];
  value: any;
  has_secret: boolean;
  masked_value: string | null;
  overridden: boolean;
  source?: 'admin' | 'env' | 'cleared' | 'unset';
}

interface CategoryTab {
  id: string;
  label: string;
}

export default function AdminSettingsPage() {
  const [items, setItems] = useState<RuntimeSettingItem[]>([]);
  const [categories, setCategories] = useState<CategoryTab[]>([]);
  const [activeCat, setActiveCat] = useState<string>('llm');
  const [draftValues, setDraftValues] = useState<Record<string, any>>({});
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [testing, setTesting] = useState(false);
  const [uploadingFace, setUploadingFace] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  const syncDrafts = (list: RuntimeSettingItem[]) => {
    const next: Record<string, any> = {};
    for (const it of list) {
      next[it.key] = it.value_type === 'secret' ? '' : (it.value ?? '');
    }
    setDraftValues(next);
  };

  const loadSettings = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await adminFetch<{ items: RuntimeSettingItem[]; categories: CategoryTab[] }>('/settings');
      setItems(res.items || []);
      setCategories(res.categories || []);
      syncDrafts(res.items || []);
    } catch (e: any) {
      setError(e?.message || 'Failed to load runtime settings.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadSettings();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const visibleItems = items.filter((i) => i.category === activeCat);

  const handleSaveCategory = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError(null);
    setSuccess(null);
    try {
      const updates: Record<string, any> = {};
      for (const item of visibleItems) {
        const val = draftValues[item.key];
        if (item.value_type === 'secret') {
          if (typeof val === 'string' && val.trim().length > 0) {
            updates[item.key] = val.trim();
          }
        } else {
          updates[item.key] = val;
        }
      }
      const res = await adminFetch<{ changed_keys: string[]; items: RuntimeSettingItem[] }>('/settings', {
        method: 'PUT',
        body: JSON.stringify({ updates }),
      });
      setItems(res.items || []);
      syncDrafts(res.items || []);
      setSuccess(
        res.changed_keys?.length
          ? `Applied ${res.changed_keys.length} setting update(s) live.`
          : 'No changes detected.'
      );
    } catch (e: any) {
      setError(e?.message || 'Failed to save settings.');
    } finally {
      setSaving(false);
    }
  };

  const handleResetKey = async (key: string) => {
    setSaving(true);
    setError(null);
    setSuccess(null);
    try {
      const res = await adminFetch<{ items: RuntimeSettingItem[] }>(`/settings/${encodeURIComponent(key)}`, {
        method: 'DELETE',
      });
      setItems(res.items || []);
      syncDrafts(res.items || []);
      setSuccess(`Reset '${key}' to environment default.`);
    } catch (e: any) {
      setError(e?.message || 'Failed to reset setting.');
    } finally {
      setSaving(false);
    }
  };

  const handleClearSecret = async (key: string) => {
    setSaving(true);
    setError(null);
    setSuccess(null);
    try {
      const res = await adminFetch<{ items: RuntimeSettingItem[] }>(`/settings/${encodeURIComponent(key)}/clear`, {
        method: 'POST',
      });
      setItems(res.items || []);
      syncDrafts(res.items || []);
      setSuccess(`Cleared secret '${key}' (overrides .env until reset).`);
    } catch (e: any) {
      setError(e?.message || 'Failed to clear secret.');
    } finally {
      setSaving(false);
    }
  };

  const handleTest = async (endpoint: '/settings/test-llm' | '/settings/test-smtp') => {
    setTesting(true);
    setError(null);
    setSuccess(null);
    try {
      const res = await adminFetch<{ ok: boolean; detail: string }>(endpoint, { method: 'POST' });
      if (res.ok) {
        setSuccess(res.detail);
      } else {
        setError(res.detail);
      }
    } catch (e: any) {
      setError(e?.message || 'Connection test failed.');
    } finally {
      setTesting(false);
    }
  };

  const handleFaceRefUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploadingFace(true);
    setError(null);
    setSuccess(null);
    try {
      const form = new FormData();
      form.append('file', file);
      const res = await adminFetch<{ persona_face_ref: string; bytes: number }>('/settings/face-ref', {
        method: 'POST',
        body: form,
      });
      setSuccess(`Uploaded new face reference (${Math.round(res.bytes / 1024)} KB).`);
      await loadSettings();
    } catch (err: any) {
      setError(err?.message || 'Failed to upload face reference.');
    } finally {
      setUploadingFace(false);
      e.target.value = '';
    }
  };

  return (
    <div className="space-y-6">
      <AdminPageHeader
        title="App Settings & API Providers"
        subtitle="Manage Chat LLM, Image Generation, Face Reference, Private Memory, Email SMTP, and Billing controls live."
        action={
          <div className="flex flex-wrap gap-2">
            {activeCat === 'llm' && (
              <button
                type="button"
                onClick={() => handleTest('/settings/test-llm')}
                disabled={testing}
                className="flex items-center gap-2 rounded-xl border border-white/15 bg-white/5 px-3.5 py-2 text-xs text-ivory hover:bg-white/10"
              >
                <Wifi size={14} /> {testing ? 'Testing…' : 'Test LLM API'}
              </button>
            )}
            {activeCat === 'email' && (
              <button
                type="button"
                onClick={() => handleTest('/settings/test-smtp')}
                disabled={testing}
                className="flex items-center gap-2 rounded-xl border border-white/15 bg-white/5 px-3.5 py-2 text-xs text-ivory hover:bg-white/10"
              >
                <Wifi size={14} /> {testing ? 'Testing…' : 'Test SMTP'}
              </button>
            )}
          </div>
        }
      />

      <AdminAlertBanners
        error={error}
        success={success}
        onClearError={() => setError(null)}
        onClearSuccess={() => setSuccess(null)}
      />

      {/* Category Tabs */}
      <div className="flex flex-wrap gap-2">
        {categories.map((cat) => {
          const active = cat.id === activeCat;
          return (
            <button
              key={cat.id}
              type="button"
              onClick={() => setActiveCat(cat.id)}
              className={`flex items-center gap-2 rounded-xl px-3.5 py-2 text-xs font-medium transition ${
                active
                  ? 'bg-rose/20 text-ivory border border-rose/40'
                  : 'bg-[#1a1523] text-lavender border border-white/10 hover:border-white/20'
              }`}
            >
              <Sliders size={13} />
              <span>{cat.label}</span>
            </button>
          );
        })}
      </div>

      {loading ? (
        <div className="rounded-2xl border border-white/10 bg-[#1a1523] p-8 text-center text-sm text-lavender">
          Loading runtime settings…
        </div>
      ) : (
        <form onSubmit={handleSaveCategory} className="space-y-4 rounded-2xl border border-white/10 bg-[#1a1523] p-5">
          {activeCat === 'image' && (
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 rounded-xl border border-white/10 bg-[#130f1a] p-4">
              <div>
                <p className="text-xs font-semibold text-ivory">Upload Shanaya Face Reference Portrait</p>
                <p className="text-[11px] text-lavender mt-0.5">
                  Updates the reference image used for consistent in-chat photo generation.
                </p>
              </div>
              <label className="inline-flex cursor-pointer items-center gap-2 rounded-xl border border-rose/40 bg-rose/15 px-3.5 py-2 text-xs font-medium text-ivory hover:bg-rose/25">
                <Upload size={14} />
                <span>{uploadingFace ? 'Uploading…' : 'Upload Portrait'}</span>
                <input
                  type="file"
                  accept="image/png,image/jpeg,image/webp"
                  onChange={handleFaceRefUpload}
                  disabled={uploadingFace}
                  className="hidden"
                />
              </label>
            </div>
          )}

          <div className="grid gap-4 md:grid-cols-2">
            {visibleItems.map((item) => (
              <div
                key={item.key}
                className="rounded-xl border border-white/10 bg-[#130f1a] p-4 space-y-2"
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <label className="text-xs font-semibold text-ivory flex items-center gap-1.5">
                      {item.value_type === 'secret' && <KeyRound size={12} className="text-champagne" />}
                      <span>{item.label}</span>
                    </label>
                    <p className="text-[11px] text-lavender mt-0.5">{item.description}</p>
                  </div>
                  <div className="flex items-center gap-1.5">
                    {item.value_type === 'secret' && item.has_secret && (
                      <button
                        type="button"
                        onClick={() => handleClearSecret(item.key)}
                        title="Clear secret (even if set in .env)"
                        className="rounded-lg border border-rose/30 px-2 py-1 text-[10px] text-blush hover:bg-rose/10"
                      >
                        Clear
                      </button>
                    )}
                    {item.overridden && (
                      <button
                        type="button"
                        onClick={() => handleResetKey(item.key)}
                        title="Reset to env default"
                        className="flex items-center gap-1 rounded-lg border border-white/10 px-2 py-1 text-[10px] text-lavender hover:text-ivory"
                      >
                        <RotateCcw size={11} /> Reset
                      </button>
                    )}
                  </div>
                </div>

                {item.value_type === 'bool' ? (
                  <label className="flex items-center gap-2 pt-1 text-xs text-ivory cursor-pointer">
                    <input
                      type="checkbox"
                      checked={Boolean(draftValues[item.key])}
                      onChange={(e) => setDraftValues({ ...draftValues, [item.key]: e.target.checked })}
                      className="rounded border-white/20 bg-[#1a1523]"
                    />
                    <span>{draftValues[item.key] ? 'Enabled' : 'Disabled'}</span>
                  </label>
                ) : item.options && item.options.length > 0 ? (
                  <select
                    value={String(draftValues[item.key] ?? '')}
                    onChange={(e) => setDraftValues({ ...draftValues, [item.key]: e.target.value })}
                    className="w-full rounded-xl border border-white/10 bg-[#1a1523] px-3 py-2 text-xs text-ivory focus:border-rose/50 focus:outline-none"
                  >
                    {item.options.map((opt) => (
                      <option key={opt} value={opt}>
                        {opt}
                      </option>
                    ))}
                  </select>
                ) : item.value_type === 'secret' ? (
                  <div className="space-y-1">
                    {item.has_secret ? (
                      <p className="text-[11px] text-emerald-300">
                        Configured ({item.source === 'admin' ? 'Admin Override' : '.env'}):{' '}
                        <code className="font-mono">{item.masked_value}</code>
                      </p>
                    ) : item.source === 'cleared' ? (
                      <p className="text-[11px] text-amber-300">
                        Cleared by Admin (click Reset to restore .env default)
                      </p>
                    ) : null}
                    <input
                      type="password"
                      autoComplete="new-password"
                      placeholder={item.has_secret ? 'Enter new secret to replace…' : 'Enter secret key…'}
                      value={String(draftValues[item.key] ?? '')}
                      onChange={(e) => setDraftValues({ ...draftValues, [item.key]: e.target.value })}
                      className="w-full rounded-xl border border-white/10 bg-[#1a1523] px-3 py-2 text-xs text-ivory focus:border-rose/50 focus:outline-none"
                    />
                  </div>
                ) : (
                  <input
                    type={item.value_type === 'int' || item.value_type === 'float' ? 'number' : 'text'}
                    step={item.value_type === 'float' ? 'any' : undefined}
                    value={String(draftValues[item.key] ?? '')}
                    onChange={(e) => setDraftValues({ ...draftValues, [item.key]: e.target.value })}
                    className="w-full rounded-xl border border-white/10 bg-[#1a1523] px-3 py-2 text-xs text-ivory focus:border-rose/50 focus:outline-none"
                  />
                )}
              </div>
            ))}
          </div>

          <div className="flex justify-end pt-2">
            <button
              type="submit"
              disabled={saving}
              className="flex items-center gap-2 rounded-xl bg-rose px-5 py-2.5 text-xs font-semibold text-white hover:opacity-90 disabled:opacity-50"
            >
              <Save size={14} /> {saving ? 'Saving…' : 'Apply Settings Live'}
            </button>
          </div>
        </form>
      )}
    </div>
  );
}
