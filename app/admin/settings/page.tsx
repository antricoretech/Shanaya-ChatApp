'use client';

import React, { useEffect, useState } from 'react';
import { KeyRound, Pencil, Plus, RotateCcw, Save, ShieldCheck, Sliders, Star, Trash2, Upload, Wifi, X } from 'lucide-react';
import { adminFetch } from '../../../lib/admin-client';
import { AdminAlertBanners, AdminPageHeader, AdminSelect } from '../_components/AdminUI';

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

interface FeatureFlagConfig {
  label: string;
  description: string;
  enabled: boolean;
  audience: 'admin_only' | 'paid_members' | 'all_users';
}

interface LLMAccountItem {
  id: string;
  label: string;
  account_email: string;
  provider: string;
  base_url: string;
  model: string;
  masked_key: string;
  sequence: number;
  is_default: boolean;
  enabled: boolean;
  in_cooldown: boolean;
  cooldown_seconds_left: number;
  last_error: string | null;
}

interface ImageMasterPromptsConfig {
  reference_lock_prefix: string;
  persona_visual_json: Record<string, string>;
  chat_master_prompt: string;
  discover_master_prompt: string;
  moments_master_prompt: string;
  quality_guardrails: string;
}

export default function AdminSettingsPage() {
  const [items, setItems] = useState<RuntimeSettingItem[]>([]);
  const [categories, setCategories] = useState<CategoryTab[]>([]);
  const [featureFlags, setFeatureFlags] = useState<Record<string, FeatureFlagConfig>>({});
  const [imagePrompts, setImagePrompts] = useState<ImageMasterPromptsConfig | null>(null);
  const [personaJsonText, setPersonaJsonText] = useState('');
  const [promptPreviews, setPromptPreviews] = useState<Record<string, string>>({});
  const [savingPrompts, setSavingPrompts] = useState(false);
  const [llmAccounts, setLlmAccounts] = useState<LLMAccountItem[]>([]);
  const [editingAccId, setEditingAccId] = useState<string | null>(null);
  const [accLabel, setAccLabel] = useState('');
  const [accEmail, setAccEmail] = useState('');
  const [accProvider, setAccProvider] = useState('Groq');
  const [accBaseUrl, setAccBaseUrl] = useState('');
  const [accModel, setAccModel] = useState('');
  const [accApiKey, setAccApiKey] = useState('');
  const [accSequence, setAccSequence] = useState(1);
  const [accIsDefault, setAccIsDefault] = useState(false);
  const [accEnabled, setAccEnabled] = useState(true);
  const [savingAcc, setSavingAcc] = useState(false);
  const [savingFlags, setSavingFlags] = useState(false);
  const [activeCat, setActiveCat] = useState<string>('llm');
  const [draftValues, setDraftValues] = useState<Record<string, any>>({});
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [testing, setTesting] = useState(false);
  const [uploadingFace, setUploadingFace] = useState(false);
  const [faceRefVersion, setFaceRefVersion] = useState<number>(1);
  const [showFaceModal, setShowFaceModal] = useState(false);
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
      const [res, flagsRes, poolRes, promptsRes] = await Promise.all([
        adminFetch<{ items: RuntimeSettingItem[]; categories: CategoryTab[] }>('/settings'),
        adminFetch<{ flags: Record<string, FeatureFlagConfig> }>('/settings/feature-flags').catch(() => ({
          flags: {} as Record<string, FeatureFlagConfig>,
        })),
        adminFetch<{ accounts: LLMAccountItem[] }>('/settings/llm-accounts').catch(() => ({
          accounts: [] as LLMAccountItem[],
        })),
        adminFetch<{ config: ImageMasterPromptsConfig; compiled_preview: Record<string, string> }>('/settings/image-prompts').catch(() => null),
      ]);
      setItems(res.items || []);
      setCategories(res.categories || []);
      setFeatureFlags(flagsRes.flags || {});
      setLlmAccounts(poolRes.accounts || []);
      if (promptsRes?.config) {
        setImagePrompts(promptsRes.config);
        setPersonaJsonText(JSON.stringify(promptsRes.config.persona_visual_json || {}, null, 2));
        setPromptPreviews(promptsRes.compiled_preview || {});
      }
      syncDrafts(res.items || []);
    } catch (e: any) {
      setError(e?.message || 'Failed to load runtime settings.');
    } finally {
      setLoading(false);
    }
  };

  const resetLLMAccountForm = () => {
    setEditingAccId(null);
    setAccLabel('');
    setAccEmail('');
    setAccProvider('Groq');
    setAccBaseUrl('');
    setAccModel('');
    setAccApiKey('');
    setAccSequence((llmAccounts?.length || 0) + 1);
    setAccIsDefault(false);
    setAccEnabled(true);
  };

  const startEditLLMAccount = (acc: LLMAccountItem) => {
    setEditingAccId(acc.id);
    setAccLabel(acc.label);
    setAccEmail(acc.account_email || '');
    setAccProvider(acc.provider || 'Groq');
    setAccBaseUrl(acc.base_url || '');
    setAccModel(acc.model || '');
    setAccApiKey('');
    setAccSequence(acc.sequence);
    setAccIsDefault(acc.is_default);
    setAccEnabled(acc.enabled);
  };

  const handleSaveLLMAccount = async (e: React.FormEvent) => {
    e.preventDefault();
    setSavingAcc(true);
    setError(null);
    setSuccess(null);
    try {
      const payload = {
        label: accLabel.trim(),
        account_email: accEmail.trim(),
        provider: accProvider.trim() || 'Groq',
        base_url: accBaseUrl.trim(),
        model: accModel.trim(),
        ...(accApiKey.trim() ? { api_key: accApiKey.trim() } : {}),
        sequence: Number(accSequence) || 1,
        is_default: accIsDefault,
        enabled: accEnabled,
      };
      if (editingAccId) {
        const res = await adminFetch<{ accounts: LLMAccountItem[] }>(`/settings/llm-accounts/${editingAccId}`, {
          method: 'PATCH',
          body: JSON.stringify(payload),
        });
        setLlmAccounts(res.accounts || []);
        setSuccess(`LLM account '${payload.label}' updated.`);
      } else {
        if (!accApiKey.trim()) {
          throw new Error('API Key is required when adding a new account.');
        }
        const res = await adminFetch<{ accounts: LLMAccountItem[] }>('/settings/llm-accounts', {
          method: 'POST',
          body: JSON.stringify({ ...payload, api_key: accApiKey.trim() }),
        });
        setLlmAccounts(res.accounts || []);
        setSuccess(`LLM account '${payload.label}' added to failover pool.`);
      }
      resetLLMAccountForm();
    } catch (e: any) {
      setError(e?.message || 'Failed to save LLM account.');
    } finally {
      setSavingAcc(false);
    }
  };

  const handleSetDefaultLLMAccount = async (id: string) => {
    setError(null);
    setSuccess(null);
    try {
      const res = await adminFetch<{ accounts: LLMAccountItem[] }>(`/settings/llm-accounts/${id}/set-default`, {
        method: 'POST',
      });
      setLlmAccounts(res.accounts || []);
      setSuccess('Default LLM account updated.');
    } catch (e: any) {
      setError(e?.message || 'Failed to set default account.');
    }
  };

  const handleTestLLMAccount = async (acc: LLMAccountItem) => {
    setError(null);
    setSuccess(null);
    try {
      const res = await adminFetch<{ ok: boolean; detail: string }>(`/settings/llm-accounts/${acc.id}/test`, {
        method: 'POST',
      });
      if (res.ok) {
        setSuccess(`${acc.label}: ${res.detail}`);
      } else {
        setError(`${acc.label}: ${res.detail}`);
      }
      const refreshed = await adminFetch<{ accounts: LLMAccountItem[] }>('/settings/llm-accounts');
      setLlmAccounts(refreshed.accounts || []);
    } catch (e: any) {
      setError(e?.message || 'Failed to test account.');
    }
  };

  const handleDeleteLLMAccount = async (id: string) => {
    if (!window.confirm('Remove this LLM account from the failover pool?')) return;
    try {
      const res = await adminFetch<{ accounts: LLMAccountItem[] }>(`/settings/llm-accounts/${id}`, {
        method: 'DELETE',
      });
      setLlmAccounts(res.accounts || []);
      setSuccess('LLM account removed.');
    } catch (e: any) {
      setError(e?.message || 'Failed to remove LLM account.');
    }
  };

  const handleSaveFeatureFlags = async () => {
    setSavingFlags(true);
    setError(null);
    setSuccess(null);
    try {
      const payload: Record<string, { enabled: boolean; audience: string }> = {};
      for (const [key, cfg] of Object.entries(featureFlags || {})) {
        payload[key] = { enabled: cfg.enabled, audience: cfg.audience };
      }
      const res = await adminFetch<{ flags: Record<string, FeatureFlagConfig> }>('/settings/feature-flags', {
        method: 'PUT',
        body: JSON.stringify({ flags: payload }),
      });
      setFeatureFlags(res.flags || {});
      setSuccess('Feature rollout flags updated.');
    } catch (e: any) {
      setError(e?.message || 'Failed to save feature flags.');
    } finally {
      setSavingFlags(false);
    }
  };

  const handleSaveImagePrompts = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!imagePrompts) return;
    setSavingPrompts(true);
    setError(null);
    setSuccess(null);
    try {
      let parsedPersonaJson: Record<string, string>;
      try {
        parsedPersonaJson = JSON.parse(personaJsonText);
      } catch {
        throw new Error('Master Persona Visual JSON is not valid JSON.');
      }
      const res = await adminFetch<{ config: ImageMasterPromptsConfig; compiled_preview: Record<string, string> }>(
        '/settings/image-prompts',
        {
          method: 'PUT',
          body: JSON.stringify({
            ...imagePrompts,
            persona_visual_json: parsedPersonaJson,
          }),
        }
      );
      setImagePrompts(res.config);
      setPersonaJsonText(JSON.stringify(res.config.persona_visual_json || {}, null, 2));
      setPromptPreviews(res.compiled_preview || {});
      setSuccess('Image Master Prompts & Persona Visual JSON saved live.');
    } catch (e: any) {
      setError(e?.message || 'Failed to save image master prompts.');
    } finally {
      setSavingPrompts(false);
    }
  };

  const handleResetImagePrompts = async () => {
    if (!window.confirm('Reset all Image Master Prompts and Persona Visual JSON to verified defaults?')) return;
    setSavingPrompts(true);
    setError(null);
    setSuccess(null);
    try {
      const res = await adminFetch<{ config: ImageMasterPromptsConfig; compiled_preview: Record<string, string> }>(
        '/settings/image-prompts/reset',
        { method: 'POST' }
      );
      setImagePrompts(res.config);
      setPersonaJsonText(JSON.stringify(res.config.persona_visual_json || {}, null, 2));
      setPromptPreviews(res.compiled_preview || {});
      setSuccess('Image Master Prompts reset to verified defaults.');
    } catch (e: any) {
      setError(e?.message || 'Failed to reset image prompts.');
    } finally {
      setSavingPrompts(false);
    }
  };

  useEffect(() => {
    if (typeof window !== 'undefined' && window.location.hash === '#feature-flags') {
      setActiveCat('feature-flags');
    }
    loadSettings();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const visibleItems = items.filter((i) => i.category === activeCat && i.key !== 'llm_api_key');
  const defaultLlmAccount = llmAccounts.find((a) => a.is_default && a.enabled) || llmAccounts.find((a) => a.enabled);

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
      setFaceRefVersion((v) => v + 1);
      await loadSettings();
    } catch (err: any) {
      setError(err?.message || 'Failed to upload face reference.');
    } finally {
      setUploadingFace(false);
      e.target.value = '';
    }
  };

  const handleResetFaceRef = async () => {
    if (!window.confirm('Reset face reference portrait back to the built-in default?')) return;
    setUploadingFace(true);
    setError(null);
    setSuccess(null);
    try {
      await adminFetch('/settings/face-ref', { method: 'DELETE' });
      setFaceRefVersion((v) => v + 1);
      setSuccess('Face reference reset to built-in default portrait.');
      await loadSettings();
    } catch (err: any) {
      setError(err?.message || 'Failed to reset face reference.');
    } finally {
      setUploadingFace(false);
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
                  ? 'bg-[#8F3557] text-white border border-[#8F3557] shadow-sm'
                  : 'bg-[#1a1523] text-lavender border border-white/10 hover:border-white/20'
              }`}
            >
              <Sliders size={13} />
              <span>{cat.label}</span>
            </button>
          );
        })}
        <button
          type="button"
          onClick={() => setActiveCat('llm-accounts')}
          className={`flex items-center gap-2 rounded-xl px-3.5 py-2 text-xs font-medium transition ${
            activeCat === 'llm-accounts'
              ? 'bg-[#8F3557] text-white border border-[#8F3557] shadow-sm'
              : 'bg-[#1a1523] text-lavender border border-white/10 hover:border-white/20'
          }`}
        >
          <ShieldCheck size={13} />
          <span>LLM Accounts &amp; Failover ({llmAccounts.length})</span>
        </button>
        <button
          type="button"
          onClick={() => setActiveCat('image-prompts')}
          className={`flex items-center gap-2 rounded-xl px-3.5 py-2 text-xs font-medium transition ${
            activeCat === 'image-prompts'
              ? 'bg-[#8F3557] text-white border border-[#8F3557] shadow-sm'
              : 'bg-[#1a1523] text-lavender border border-white/10 hover:border-white/20'
          }`}
        >
          <Sliders size={13} />
          <span>Image Master Prompts</span>
        </button>
        <button
          type="button"
          onClick={() => setActiveCat('feature-flags')}
          className={`flex items-center gap-2 rounded-xl px-3.5 py-2 text-xs font-medium transition ${
            activeCat === 'feature-flags'
              ? 'bg-[#8F3557] text-white border border-[#8F3557] shadow-sm'
              : 'bg-[#1a1523] text-lavender border border-white/10 hover:border-white/20'
          }`}
        >
          <Sliders size={13} />
          <span>Feature Flags &amp; Rollout</span>
        </button>
      </div>

      {loading ? (
        <div className="rounded-2xl border border-white/10 bg-[#1a1523] p-8 text-center text-sm text-lavender">
          Loading runtime settings…
        </div>
      ) : activeCat === 'llm-accounts' ? (
        <div className="space-y-6">
          <div className="rounded-2xl border border-[#D5AE78]/30 bg-[#1d1527] p-4 text-xs text-lavender">
            <strong className="text-ivory">Automatic Failover Routing:</strong> Chat requests always try your{' '}
            <span className="text-champagne font-semibold">Default</span> account first. If it returns a rate-limit (429), auth (401/403), or server error (503), the system puts it on cooldown and automatically switches to the next enabled account by{' '}
            <span className="text-champagne font-semibold">Sequence Number (1 → 2 → 3)</span> so users continue chatting uninterrupted.
          </div>

          <form onSubmit={handleSaveLLMAccount} className="rounded-2xl border border-white/10 bg-[#1d1527] p-6 grid gap-4 sm:grid-cols-3">
            <div className="sm:col-span-3 flex items-center justify-between">
              <h2 className="font-serif text-base text-ivory">
                {editingAccId ? 'Edit LLM Account' : 'Add Groq / LLM Account'}
              </h2>
              {editingAccId && (
                <button type="button" onClick={resetLLMAccountForm} className="text-xs text-lavender hover:text-ivory flex items-center gap-1">
                  <X size={13} /> Cancel Edit
                </button>
              )}
            </div>
            <div>
              <label className="block text-[11px] text-lavender mb-1">Account Label *</label>
              <input required placeholder="e.g. Groq Primary - Niraj" value={accLabel} onChange={(e) => setAccLabel(e.target.value)} className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-xs text-ivory" />
            </div>
            <div>
              <label className="block text-[11px] text-lavender mb-1">Account Email / Owner Note</label>
              <input placeholder="e.g. niraj@gmail.com (Tier: Free/Dev)" value={accEmail} onChange={(e) => setAccEmail(e.target.value)} className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-xs text-ivory" />
            </div>
            <div>
              <label className="block text-[11px] text-lavender mb-1">Provider</label>
              <input value={accProvider} onChange={(e) => setAccProvider(e.target.value)} className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-xs text-ivory" />
            </div>
            <div>
              <label className="block text-[11px] text-lavender mb-1">
                API Key {editingAccId ? '(leave blank to keep existing)' : '*'}
              </label>
              <input
                type="password"
                autoComplete="new-password"
                required={!editingAccId}
                placeholder="gsk_..."
                value={accApiKey}
                onChange={(e) => setAccApiKey(e.target.value)}
                className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-xs text-ivory font-mono"
              />
            </div>
            <div>
              <label className="block text-[11px] text-lavender mb-1">Sequence / Fallback Order</label>
              <input type="number" min={1} max={999} value={accSequence} onChange={(e) => setAccSequence(Number(e.target.value))} className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-xs text-ivory" />
            </div>
            <div>
              <label className="block text-[11px] text-lavender mb-1">Base URL Override (optional)</label>
              <input placeholder="Defaults to global LLM Base URL" value={accBaseUrl} onChange={(e) => setAccBaseUrl(e.target.value)} className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-3 py-2 text-xs text-ivory" />
            </div>
            <label className="flex items-center gap-2 text-xs text-ivory">
              <input type="checkbox" checked={accIsDefault} onChange={(e) => setAccIsDefault(e.target.checked)} />
              Set as Default Account
            </label>
            <label className="flex items-center gap-2 text-xs text-ivory">
              <input type="checkbox" checked={accEnabled} onChange={(e) => setAccEnabled(e.target.checked)} />
              Enabled in Failover Pool
            </label>
            <div className="flex justify-end">
              <button type="submit" disabled={savingAcc} className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-[#C77D96] text-[#17131E] text-xs font-semibold">
                <Plus size={14} /> {savingAcc ? 'Saving…' : editingAccId ? 'Update Account' : 'Add Account'}
              </button>
            </div>
          </form>

          <div className="space-y-3">
            {llmAccounts.length === 0 ? (
              <div className="rounded-2xl border border-white/10 bg-[#1d1527] p-6 text-center text-xs text-lavender">
                No extra LLM accounts configured yet. Currently using the single primary key from Chat LLM &amp; RAG. Add your Groq accounts above to enable automatic failover.
              </div>
            ) : (
              llmAccounts.map((acc) => (
                <div key={acc.id} className="rounded-2xl border border-white/10 bg-[#1d1527] p-4 flex flex-wrap items-center justify-between gap-4">
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="px-2 py-0.5 rounded bg-white/5 text-[10px] font-mono text-lavender">
                        #{acc.sequence}
                      </span>
                      <span className="font-semibold text-ivory text-sm">{acc.label}</span>
                      {acc.is_default && (
                        <span className="px-2 py-0.5 rounded-full bg-[#D5AE78]/20 text-[#D5AE78] text-[10px] font-mono font-semibold inline-flex items-center gap-1">
                          <Star size={10} /> DEFAULT
                        </span>
                      )}
                      {!acc.enabled ? (
                        <span className="px-2 py-0.5 rounded-full bg-white/5 text-lavender text-[10px] font-mono">DISABLED</span>
                      ) : acc.in_cooldown ? (
                        <span className="px-2 py-0.5 rounded-full bg-amber-500/20 text-amber-300 text-[10px] font-mono">
                          COOLDOWN ({acc.cooldown_seconds_left}s · {acc.last_error})
                        </span>
                      ) : (
                        <span className="px-2 py-0.5 rounded-full bg-emerald-500/20 text-emerald-300 text-[10px] font-mono">
                          HEALTHY
                        </span>
                      )}
                    </div>
                    <div className="text-xs text-lavender flex flex-wrap items-center gap-3">
                      <span>{acc.provider}</span>
                      {acc.account_email && <span className="text-ivory/80">Account: {acc.account_email}</span>}
                      <span className="font-mono text-[11px] text-lavender/70">Key: {acc.masked_key}</span>
                    </div>
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    {!acc.is_default && (
                      <button type="button" onClick={() => handleSetDefaultLLMAccount(acc.id)} className="px-2.5 py-1 rounded-lg border border-[#D5AE78]/40 text-xs text-[#D5AE78] hover:bg-[#D5AE78]/10">
                        Set Default
                      </button>
                    )}
                    <button type="button" onClick={() => handleTestLLMAccount(acc)} className="px-2.5 py-1 rounded-lg border border-white/10 text-xs text-ivory hover:bg-white/5 inline-flex items-center gap-1">
                      <Wifi size={12} /> Test
                    </button>
                    <button type="button" onClick={() => startEditLLMAccount(acc)} className="px-2.5 py-1 rounded-lg border border-white/10 text-xs text-champagne inline-flex items-center gap-1">
                      <Pencil size={12} /> Edit
                    </button>
                    <button type="button" onClick={() => handleDeleteLLMAccount(acc.id)} className="p-1.5 rounded-lg text-rose hover:bg-rose/10">
                      <Trash2 size={13} />
                    </button>
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      ) : activeCat === 'image-prompts' && imagePrompts ? (
        <form onSubmit={handleSaveImagePrompts} className="space-y-5 rounded-2xl border border-white/10 bg-[#1a1523] p-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="font-serif text-lg font-semibold text-ivory">
                Master Persona Visual JSON &amp; PixVerse Channel Prompts
              </h2>
              <p className="text-xs text-lavender">
                Configure Shanaya&apos;s permanent visual anchor (36-26-36 figure, dry matte skin, eyes, hair) and separate master prompts for Chat, Discover, and Moments.
              </p>
            </div>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={handleResetImagePrompts}
                disabled={savingPrompts}
                className="flex items-center gap-1.5 rounded-xl border border-white/15 bg-white/5 px-3 py-2 text-xs text-lavender hover:text-ivory"
              >
                <RotateCcw size={13} /> Reset Defaults
              </button>
              <button
                type="submit"
                disabled={savingPrompts}
                className="flex items-center gap-1.5 rounded-xl bg-[#C77D96] px-4 py-2 text-xs font-semibold text-[#17131E] hover:brightness-110 disabled:opacity-50"
              >
                <Save size={14} /> {savingPrompts ? 'Saving…' : 'Save Master Prompts'}
              </button>
            </div>
          </div>

          <div className="space-y-4">
            <div className="rounded-xl border border-white/10 bg-[#130f1a] p-4 space-y-2">
              <label className="block text-xs font-semibold text-ivory">
                Reference-Lock Prefix (Discards reference expression, posture, background &amp; clothing)
              </label>
              <textarea
                rows={3}
                value={imagePrompts.reference_lock_prefix}
                onChange={(e) => setImagePrompts({ ...imagePrompts, reference_lock_prefix: e.target.value })}
                className="w-full rounded-xl border border-white/10 bg-[#1a1523] p-3 text-xs text-ivory focus:border-rose/50 focus:outline-none"
              />
            </div>

            <div className="rounded-xl border border-white/10 bg-[#130f1a] p-4 space-y-2">
              <label className="block text-xs font-semibold text-ivory">
                Master Persona Visual JSON (Shared across Chat, Discover &amp; Moments)
              </label>
              <textarea
                rows={11}
                value={personaJsonText}
                onChange={(e) => setPersonaJsonText(e.target.value)}
                className="w-full rounded-xl border border-white/10 bg-[#1a1523] p-3 text-xs text-champagne font-mono focus:border-rose/50 focus:outline-none"
              />
            </div>

            <div className="grid gap-4 lg:grid-cols-3">
              <div className="rounded-xl border border-white/10 bg-[#130f1a] p-4 space-y-2">
                <label className="block text-xs font-semibold text-ivory">User Chat Master Prompt</label>
                <textarea
                  rows={5}
                  value={imagePrompts.chat_master_prompt}
                  onChange={(e) => setImagePrompts({ ...imagePrompts, chat_master_prompt: e.target.value })}
                  className="w-full rounded-xl border border-white/10 bg-[#1a1523] p-3 text-xs text-ivory focus:border-rose/50 focus:outline-none"
                />
              </div>
              <div className="rounded-xl border border-white/10 bg-[#130f1a] p-4 space-y-2">
                <label className="block text-xs font-semibold text-ivory">Discover Schedule Master Prompt (9:16)</label>
                <textarea
                  rows={5}
                  value={imagePrompts.discover_master_prompt}
                  onChange={(e) => setImagePrompts({ ...imagePrompts, discover_master_prompt: e.target.value })}
                  className="w-full rounded-xl border border-white/10 bg-[#1a1523] p-3 text-xs text-ivory focus:border-rose/50 focus:outline-none"
                />
              </div>
              <div className="rounded-xl border border-white/10 bg-[#130f1a] p-4 space-y-2">
                <label className="block text-xs font-semibold text-ivory">Moments Schedule Master Prompt (3:4)</label>
                <textarea
                  rows={5}
                  value={imagePrompts.moments_master_prompt}
                  onChange={(e) => setImagePrompts({ ...imagePrompts, moments_master_prompt: e.target.value })}
                  className="w-full rounded-xl border border-white/10 bg-[#1a1523] p-3 text-xs text-ivory focus:border-rose/50 focus:outline-none"
                />
              </div>
            </div>

            <div className="rounded-xl border border-white/10 bg-[#130f1a] p-4 space-y-2">
              <label className="block text-xs font-semibold text-ivory">Shared Quality &amp; Anti-Distortion Guardrails</label>
              <textarea
                rows={2}
                value={imagePrompts.quality_guardrails}
                onChange={(e) => setImagePrompts({ ...imagePrompts, quality_guardrails: e.target.value })}
                className="w-full rounded-xl border border-white/10 bg-[#1a1523] p-3 text-xs text-ivory focus:border-rose/50 focus:outline-none"
              />
            </div>

            {Object.keys(promptPreviews || {}).length > 0 && (
              <div className="rounded-xl border border-[#D5AE78]/30 bg-[#130f1a] p-4 space-y-3">
                <h3 className="text-xs font-semibold text-[#D5AE78] uppercase tracking-wider">
                  Live Compiled PixVerse Prompt Previews
                </h3>
                {(['chat', 'discover', 'moments'] as const).map((ch) => (
                  <div key={ch} className="space-y-1">
                    <span className="text-[11px] font-mono uppercase text-champagne">{ch}:</span>
                    <p className="rounded-lg bg-[#1a1523] p-2.5 text-[11px] text-lavender/90 leading-relaxed">
                      {promptPreviews[ch]}
                    </p>
                  </div>
                ))}
              </div>
            )}
          </div>
        </form>
      ) : activeCat === 'feature-flags' ? (
        <div id="feature-flags" className="rounded-2xl border border-white/10 bg-[#1a1523] p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="font-serif text-lg font-semibold text-ivory">Feature Flags &amp; Rollout Center</h2>
              <p className="text-xs text-lavender">
                Control upcoming features with ON/OFF switches and target rollout audiences.
              </p>
            </div>
            <button
              type="button"
              onClick={handleSaveFeatureFlags}
              disabled={savingFlags}
              className="flex items-center gap-2 rounded-xl bg-[#C77D96] px-4 py-2 text-xs font-semibold text-[#17131E] hover:brightness-110 disabled:opacity-50"
            >
              <Save size={14} /> {savingFlags ? 'Saving…' : 'Save Rollout Flags'}
            </button>
          </div>

          <div className="grid gap-3 md:grid-cols-2">
            {Object.entries(featureFlags || {}).map(([key, cfg]) => (
              <div
                key={key}
                className="rounded-xl border border-white/10 bg-[#130f1a] p-4 flex flex-col justify-between gap-3"
              >
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <div className="text-xs font-semibold text-ivory">{cfg.label}</div>
                    <p className="text-[11px] text-lavender/80 mt-0.5">{cfg.description}</p>
                  </div>
                  <button
                    type="button"
                    onClick={() =>
                      setFeatureFlags({
                        ...featureFlags,
                        [key]: { ...cfg, enabled: !cfg.enabled },
                      })
                    }
                    className={`px-2.5 py-1 rounded-full text-[11px] font-mono font-semibold shrink-0 transition ${
                      cfg.enabled
                        ? 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/30'
                        : 'bg-white/5 text-lavender border border-white/10'
                    }`}
                  >
                    {cfg.enabled ? 'ON' : 'OFF'}
                  </button>
                </div>

                <div className="flex items-center justify-between gap-2 pt-2 border-t border-white/5 text-xs">
                  <span className="text-[11px] text-lavender">Rollout Audience</span>
                  <AdminSelect
                    ariaLabel={`Rollout audience for ${cfg.label}`}
                    value={cfg.audience}
                    onChange={(val) =>
                      setFeatureFlags({
                        ...featureFlags,
                        [key]: {
                          ...cfg,
                          audience: val as FeatureFlagConfig['audience'],
                        },
                      })
                    }
                    className="min-w-[150px]"
                    options={[
                      { value: 'admin_only', label: 'Admin Only' },
                      { value: 'paid_members', label: 'Paid Members' },
                      { value: 'all_users', label: 'All Users' },
                    ]}
                  />
                </div>
              </div>
            ))}
          </div>
        </div>
      ) : (
        <form onSubmit={handleSaveCategory} className="space-y-4 rounded-2xl border border-white/10 bg-[#1a1523] p-5">
          {activeCat === 'llm' && (
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 rounded-xl border border-[#D5AE78]/30 bg-[#130f1a] p-4">
              <div>
                <p className="text-xs font-semibold text-ivory">
                  API Keys &amp; Automatic Failover are managed in LLM Accounts &amp; Failover
                </p>
                <p className="text-[11px] text-lavender mt-0.5">
                  {defaultLlmAccount
                    ? `Active Default: ${defaultLlmAccount.label}${defaultLlmAccount.account_email ? ` (${defaultLlmAccount.account_email})` : ''} · ${llmAccounts.filter((a) => a.enabled).length} enabled account(s)`
                    : 'No pool accounts added yet — currently using server .env fallback key.'}
                </p>
              </div>
              <button
                type="button"
                onClick={() => setActiveCat('llm-accounts')}
                className="shrink-0 rounded-xl border border-[#D5AE78]/40 bg-[#D5AE78]/15 px-3.5 py-2 text-xs font-medium text-[#D5AE78] hover:bg-[#D5AE78]/25"
              >
                Manage LLM Accounts →
              </button>
            </div>
          )}
          {activeCat === 'image' && (
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 rounded-xl border border-white/10 bg-[#130f1a] p-4">
              <div className="flex items-center gap-4">
                <button
                  type="button"
                  onClick={() => setShowFaceModal(true)}
                  title="Click to enlarge active reference portrait"
                  className="relative h-24 w-18 shrink-0 overflow-hidden rounded-xl border border-white/15 bg-[#1a1523] hover:border-[#D5AE78] transition"
                >
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img
                    src={`/api/v1/admin/settings/face-ref/preview?v=${faceRefVersion}`}
                    alt="Active Shanaya Reference Portrait"
                    className="h-24 w-18 object-cover"
                  />
                </button>
                <div>
                  <p className="text-xs font-semibold text-ivory">Shanaya Face Reference Portrait</p>
                  <p className="text-[11px] text-lavender mt-0.5">
                    Used by PixVerse across Chat, Discover, and Moments. Click thumbnail to inspect full image.
                  </p>
                  <p className="text-[11px] font-mono text-champagne mt-1">
                    {items.find((i) => i.key === 'persona_face_ref')?.overridden
                      ? 'Active: Custom Uploaded Portrait'
                      : 'Active: Built-in Default Portrait'}
                  </p>
                </div>
              </div>
              <div className="flex flex-wrap items-center gap-2 shrink-0">
                <label className="inline-flex cursor-pointer items-center gap-2 rounded-xl border border-rose/40 bg-rose/15 px-3.5 py-2 text-xs font-medium text-ivory hover:bg-rose/25">
                  <Upload size={14} />
                  <span>{uploadingFace ? 'Uploading…' : 'Replace / Update'}</span>
                  <input
                    type="file"
                    accept="image/png,image/jpeg,image/webp"
                    onChange={handleFaceRefUpload}
                    disabled={uploadingFace}
                    className="hidden"
                  />
                </label>
                {items.find((i) => i.key === 'persona_face_ref')?.overridden && (
                  <button
                    type="button"
                    disabled={uploadingFace}
                    onClick={handleResetFaceRef}
                    className="inline-flex items-center gap-1.5 rounded-xl border border-white/15 bg-white/5 px-3 py-2 text-xs text-lavender hover:text-ivory"
                  >
                    <RotateCcw size={13} /> Reset Default
                  </button>
                )}
              </div>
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
                  <AdminSelect
                    ariaLabel={item.label}
                    value={String(draftValues[item.key] ?? '')}
                    onChange={(val) => setDraftValues({ ...draftValues, [item.key]: val })}
                    options={item.options.map((opt) => ({ value: opt, label: opt }))}
                  />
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

      {showFaceModal && (
        <div
          role="dialog"
          aria-modal="true"
          onClick={() => setShowFaceModal(false)}
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 p-4 backdrop-blur-sm"
        >
          <div
            onClick={(e) => e.stopPropagation()}
            className="relative max-w-md rounded-2xl border border-white/15 bg-[#1d1527] p-4 shadow-2xl space-y-3"
          >
            <div className="flex items-center justify-between">
              <h3 className="font-serif text-base text-ivory">Active Reference Portrait</h3>
              <button type="button" onClick={() => setShowFaceModal(false)} className="text-lavender hover:text-ivory">
                <X size={18} />
              </button>
            </div>
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img
              src={`/api/v1/admin/settings/face-ref/preview?v=${faceRefVersion}`}
              alt="Active Shanaya Reference Portrait"
              className="max-h-[70vh] w-auto rounded-xl object-contain mx-auto"
            />
          </div>
        </div>
      )}
    </div>
  );
}
