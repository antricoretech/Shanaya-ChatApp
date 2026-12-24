'use client';

import React, { useCallback, useEffect, useState } from 'react';
import {
  Activity,
  CheckCircle2,
  Clock,
  Cpu,
  Download,
  Edit3,
  Play,
  Plus,
  RefreshCw,
  RotateCcw,
  ShieldAlert,
  Star,
  Trash2,
  Zap,
} from 'lucide-react';
import { adminFetch } from '../../../lib/admin-client';

interface ProviderPreset {
  id: string;
  label: string;
  base_url: string;
  default_model: string;
  suggested_models: string[];
  notes: string;
}

export default function AdminAiProvidersPage() {
  const [tab, setTab] = useState<'providers' | 'events'>('providers');
  const [range, setRange] = useState<'today' | '24h' | '7d' | '30d'>('24h');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  const [presets, setPresets] = useState<ProviderPreset[]>([]);
  const [dashboard, setDashboard] = useState<any>(null);
  const [events, setEvents] = useState<any[]>([]);
  const [filterProvider, setFilterProvider] = useState('');
  const [filterOutcome, setFilterOutcome] = useState('');
  const [failoverOnly, setFailoverOnly] = useState(false);

  const [modalOpen, setModalOpen] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [testingId, setTestingId] = useState<string | null>(null);
  const [testingProvider, setTestingProvider] = useState<string | null>(null);
  const [collapsedProviders, setCollapsedProviders] = useState<Record<string, boolean>>({});
  const [fetchedModels, setFetchedModels] = useState<string[]>([]);
  const [fetchingModels, setFetchingModels] = useState(false);
  const [fetchModelsMsg, setFetchModelsMsg] = useState('');
  const [autoRefreshSec, setAutoRefreshSec] = useState<number>(0);
  const [elapsedSec, setElapsedSec] = useState<number>(0);
  const [oaModalOpen, setOaModalOpen] = useState(false);
  const [oaAdminKey, setOaAdminKey] = useState('');
  const [oaBudgetUsd, setOaBudgetUsd] = useState('');
  const [oaCurrentBalanceUsd, setOaCurrentBalanceUsd] = useState('');
  const [oaSyncing, setOaSyncing] = useState(false);

  const [form, setForm] = useState({
    provider: 'Groq',
    label: '',
    account_email: '',
    base_url: 'https://api.groq.com/openai/v1',
    model: 'qwen/qwen3.8-27b',
    api_key: '',
    sequence: '1',
    is_default: false,
    enabled: true,
  });

  const loadData = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const [presetList, dash] = await Promise.all([
        presets.length ? Promise.resolve(presets) : adminFetch<ProviderPreset[]>('/ai-providers/presets'),
        adminFetch<any>(`/ai-providers/dashboard?range=${range}`),
      ]);
      setPresets(presetList);
      setDashboard(dash);
      setElapsedSec(0);

      if (tab === 'events') {
        const params = new URLSearchParams({ limit: '150' });
        if (filterProvider) params.set('provider', filterProvider);
        if (filterOutcome) params.set('outcome', filterOutcome);
        if (failoverOnly) params.set('failover_only', 'true');
        setEvents(await adminFetch<any[]>(`/ai-providers/events?${params.toString()}`));
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load AI providers dashboard');
    } finally {
      setLoading(false);
    }
  }, [range, tab, filterProvider, filterOutcome, failoverOnly, presets.length]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  useEffect(() => {
    const t = window.setInterval(() => setElapsedSec((s) => s + 1), 1000);
    return () => window.clearInterval(t);
  }, []);

  useEffect(() => {
    if (!autoRefreshSec) return;
    const t = window.setInterval(() => {
      void loadData();
    }, autoRefreshSec * 1000);
    return () => window.clearInterval(t);
  }, [autoRefreshSec, loadData]);

  const openCreateModal = (presetId = 'Groq') => {
    const p = presets.find((x) => x.id === presetId) ?? presets[0];
    setEditingId(null);
    setFetchedModels([]);
    setFetchModelsMsg('');
    setForm({
      provider: p?.id || 'Groq',
      label: '',
      account_email: '',
      base_url: p?.base_url || '',
      model: p?.default_model || '',
      api_key: '',
      sequence: String((dashboard?.accounts?.length || 0) + 1),
      is_default: (dashboard?.accounts?.length || 0) === 0,
      enabled: true,
    });
    setModalOpen(true);
  };

  const openEditModal = (acc: any) => {
    setEditingId(acc.id);
    setFetchedModels([]);
    setFetchModelsMsg('');
    setForm({
      provider: acc.provider || 'Groq',
      label: acc.label || '',
      account_email: acc.account_email || '',
      base_url: acc.base_url || '',
      model: acc.model || '',
      api_key: '',
      sequence: String(acc.sequence ?? 1),
      is_default: Boolean(acc.is_default),
      enabled: Boolean(acc.enabled),
    });
    setModalOpen(true);
  };

  const handleProviderPresetChange = (providerId: string) => {
    const p = presets.find((x) => x.id === providerId);
    setFetchedModels([]);
    setFetchModelsMsg('');
    setForm((prev) => ({
      ...prev,
      provider: providerId,
      base_url: p?.base_url ?? prev.base_url,
      model: p?.default_model ?? prev.model,
    }));
  };

  const handleFetchModels = async () => {
    setFetchingModels(true);
    setFetchModelsMsg('');
    try {
      const res = await adminFetch<{ ok: boolean; count: number; models: string[] }>('/ai-providers/fetch-models', {
        method: 'POST',
        body: JSON.stringify({
          provider: form.provider,
          base_url: form.base_url.trim(),
          api_key: form.api_key.trim(),
          account_id: editingId,
        }),
      });
      setFetchedModels(res.models || []);
      if (res.models?.length && !res.models.includes(form.model)) {
        setForm((prev) => ({ ...prev, model: res.models[0] }));
      }
      setFetchModelsMsg(`Loaded ${res.count} live model(s) from ${form.provider}.`);
    } catch (err) {
      setFetchModelsMsg(err instanceof Error ? err.message : 'Failed to fetch models');
    } finally {
      setFetchingModels(false);
    }
  };

  const handleSaveAccount = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError('');
    setNotice('');
    try {
      if (editingId) {
        const payload: Record<string, unknown> = {
          provider: form.provider,
          label: form.label.trim(),
          account_email: form.account_email.trim(),
          base_url: form.base_url.trim(),
          model: form.model.trim(),
          sequence: Number(form.sequence) || 1,
          is_default: form.is_default,
          enabled: form.enabled,
        };
        if (form.api_key.trim()) payload.api_key = form.api_key.trim();
        await adminFetch(`/ai-providers/accounts/${editingId}`, {
          method: 'PATCH',
          body: JSON.stringify(payload),
        });
        setNotice(`Updated ${form.label}.`);
      } else {
        await adminFetch('/ai-providers/accounts', {
          method: 'POST',
          body: JSON.stringify({
            provider: form.provider,
            label: form.label.trim(),
            account_email: form.account_email.trim(),
            base_url: form.base_url.trim(),
            model: form.model.trim(),
            api_key: form.api_key.trim(),
            sequence: Number(form.sequence) || 1,
            is_default: form.is_default,
            enabled: form.enabled,
          }),
        });
        setNotice(`Added ${form.provider} key (${form.label}).`);
      }
      setModalOpen(false);
      void loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to save provider key');
    } finally {
      setSaving(false);
    }
  };

  const handleTestAccount = async (acc: any) => {
    setTestingId(acc.id);
    setError('');
    setNotice('');
    try {
      const res = await adminFetch<any>(`/ai-providers/accounts/${acc.id}/test`, { method: 'POST' });
      if (res.ok) {
        setNotice(`${acc.provider} · ${acc.label} OK (${res.latency_ms}ms, model ${res.model}).`);
      } else {
        setError(`${acc.provider} · ${acc.label} failed (${res.status_code ?? 'network'}): ${res.error}`);
      }
      void loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Test failed');
    } finally {
      setTestingId(null);
    }
  };

  const handleTestAllInProvider = async (grp: any) => {
    const enabled = (grp.accounts || []).filter((a: any) => a.enabled);
    if (!enabled.length) return;
    setTestingProvider(grp.provider);
    setError('');
    setNotice('');
    let okCount = 0;
    let failCount = 0;
    try {
      for (const acc of enabled) {
        const res = await adminFetch<any>(`/ai-providers/accounts/${acc.id}/test`, { method: 'POST' });
        if (res.ok) okCount += 1;
        else failCount += 1;
      }
      setNotice(`Tested ${enabled.length} ${grp.provider} key(s): ${okCount} healthy, ${failCount} failed.`);
      void loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Batch test failed');
    } finally {
      setTestingProvider(null);
    }
  };

  const handlePatchQuick = async (acc: any, patch: Record<string, unknown>, msg: string) => {
    setError('');
    setNotice('');
    try {
      await adminFetch(`/ai-providers/accounts/${acc.id}`, {
        method: 'PATCH',
        body: JSON.stringify(patch),
      });
      setNotice(msg);
      void loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Action failed');
    }
  };

  const handleClearCooldown = async (acc: any) => {
    setError('');
    setNotice('');
    try {
      await adminFetch(`/ai-providers/accounts/${acc.id}/clear-cooldown`, { method: 'POST' });
      setNotice(`Cleared cooldown for ${acc.label}.`);
      void loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to clear cooldown');
    }
  };

  const handleDeleteAccount = async (acc: any) => {
    if (!window.confirm(`Remove ${acc.provider} key "${acc.label}"?`)) return;
    try {
      await adminFetch(`/ai-providers/accounts/${acc.id}`, { method: 'DELETE' });
      setNotice(`Removed ${acc.label}.`);
      void loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to delete account');
    }
  };

  const activePreset = presets.find((p) => p.id === form.provider);
  const summary = dashboard?.summary;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="font-serif text-2xl font-semibold text-neutral-900 dark:text-neutral-100">
            AI Providers &amp; Usage Monitor
          </h1>
          <p className="mt-1 text-sm text-neutral-500">
            Manage multi-provider keys (Groq, OpenRouter, OpenAI, Gemini, Free Models), live rate limits, tokens &amp; automatic failover.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <select
            value={summary?.routing_mode ?? 'smart_round_robin'}
            onChange={async (e) => {
              const mode = e.target.value;
              setError('');
              setNotice('');
              try {
                await adminFetch('/ai-providers/routing-mode', {
                  method: 'PATCH',
                  body: JSON.stringify({ routing_mode: mode }),
                });
                setNotice(
                  mode === 'smart_round_robin'
                    ? 'Routing mode set to Smart Tiered Round-Robin (rotates healthy keys within Tier 1 + skips low-quota keys).'
                    : 'Routing mode set to Strict Sequence Priority.'
                );
                void loadData();
              } catch (err) {
                setError(err instanceof Error ? err.message : 'Failed to update routing mode');
              }
            }}
            title="Routing Strategy"
            className="rounded-lg border border-neutral-200 bg-white px-3 py-2 text-xs font-medium dark:border-neutral-700 dark:bg-neutral-900"
          >
            <option value="smart_round_robin">Smart Tiered Round-Robin</option>
            <option value="strict_sequence">Strict Sequence Priority</option>
          </select>
          <select
            value={range}
            onChange={(e) => setRange(e.target.value as any)}
            className="rounded-lg border border-neutral-200 bg-white px-3 py-2 text-xs font-medium dark:border-neutral-700 dark:bg-neutral-900"
          >
            <option value="today">Today</option>
            <option value="24h">Last 24 hours</option>
            <option value="7d">Last 7 days</option>
            <option value="30d">Last 30 days</option>
          </select>
          <select
            value={autoRefreshSec}
            onChange={(e) => setAutoRefreshSec(Number(e.target.value))}
            title="Auto-Refresh Interval"
            className="rounded-lg border border-neutral-200 bg-white px-3 py-2 text-xs font-medium dark:border-neutral-700 dark:bg-neutral-900"
          >
            <option value={0}>Auto: Off</option>
            <option value={10}>Auto: 10s</option>
            <option value={30}>Auto: 30s</option>
          </select>
          <button
            onClick={() => void loadData()}
            className="inline-flex items-center gap-1.5 rounded-lg border border-neutral-200 bg-white px-3 py-2 text-xs font-medium hover:bg-neutral-50 dark:border-neutral-700 dark:bg-neutral-900"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </button>
          <button
            onClick={() => openCreateModal('Groq')}
            className="inline-flex items-center gap-1.5 rounded-lg bg-[#8f3f5c] px-3.5 py-2 text-xs font-semibold text-white hover:brightness-110"
          >
            <Plus className="h-3.5 w-3.5" />
            Add Provider Key
          </button>
        </div>
      </div>

      {summary && (
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
          {[
            { label: 'Active Default', value: summary.active_default, sub: `${summary.total_providers} provider(s)` },
            { label: 'Healthy / Cooldown', value: `${summary.healthy_keys} / ${summary.cooldown_keys}`, sub: `${summary.total_keys} total keys` },
            {
              label: 'Total Calls',
              value: summary.calls_window,
              sub: summary.requests_limit_total ? `Rem: ${summary.requests_remaining_total}/${summary.requests_limit_total}` : undefined,
            },
            {
              label: 'Total Tokens Used',
              value: summary.tokens_window.toLocaleString(),
              sub: summary.tokens_limit_total ? `Rem: ${Number(summary.tokens_remaining_total).toLocaleString()}` : undefined,
            },
            { label: 'Auto-Failovers', value: summary.failovers_window, sub: 'Seamless switches' },
            {
              label: 'Success / Latency',
              value: `${summary.success_rate}%`,
              sub: summary.avg_latency_ms
                ? `Avg ${summary.avg_latency_ms}ms${summary.p95_latency_ms ? ` · P95 ${summary.p95_latency_ms}ms` : ''}`
                : 'No probes yet',
            },
          ].map((card) => (
            <div
              key={card.label}
              className="rounded-xl border border-neutral-200 bg-white p-4 dark:border-neutral-800 dark:bg-neutral-900"
            >
              <p className="text-[11px] font-medium text-neutral-500">{card.label}</p>
              <p className="mt-1 truncate font-serif text-lg font-semibold text-neutral-900 dark:text-neutral-100" title={String(card.value)}>
                {card.value}
              </p>
              {card.sub && <p className="mt-0.5 truncate text-[11px] text-neutral-500">{card.sub}</p>}
            </div>
          ))}
        </div>
      )}

      {/* Control Tower Alerts + Live Next-Up Route Preview + Hourly & Error Breakdown */}
      {dashboard?.control_tower && (
        <div className="space-y-4">
          {(dashboard.control_tower.alerts ?? []).map((al: any, idx: number) => (
            <div
              key={idx}
              className={`flex flex-wrap items-center justify-between gap-2 rounded-xl border px-4 py-3 text-xs ${
                al.level === 'error'
                  ? 'border-rose-300 bg-rose-50 text-rose-800 dark:border-rose-900/50 dark:bg-rose-950/30 dark:text-rose-200'
                  : 'border-amber-300 bg-amber-50 text-amber-800 dark:border-amber-900/50 dark:bg-amber-950/30 dark:text-amber-200'
              }`}
            >
              <div className="flex items-center gap-2">
                <ShieldAlert className="h-4 w-4 shrink-0" />
                <span className="font-semibold">{al.title}</span>
                <span className="opacity-85">— {al.detail}</span>
              </div>
            </div>
          ))}

          {(dashboard.control_tower.next_up ?? []).length > 0 && (
            <div className="rounded-xl border border-neutral-200 bg-white p-4 dark:border-neutral-800 dark:bg-neutral-900">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-xs font-semibold">Live Smart Routing Queue (Next-Up Order)</span>
                <span className="text-[11px] text-neutral-500">
                  Mode: {summary?.routing_mode === 'strict_sequence' ? 'Strict Sequence' : 'Smart Tiered Round-Robin'}
                </span>
              </div>
              <div className="mt-2.5 flex flex-wrap items-center gap-2 text-xs">
                {dashboard.control_tower.next_up.map((item: any, idx: number) => {
                  const cdLeft = item.cooldown_seconds_left ? Math.max(0, item.cooldown_seconds_left - elapsedSec) : 0;
                  return (
                    <React.Fragment key={item.id}>
                      <span
                        className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1 text-[11px] font-medium ${
                          item.state === 'ready'
                            ? idx === 0
                              ? 'border-emerald-400 bg-emerald-50 text-emerald-800 dark:border-emerald-700 dark:bg-emerald-950/40 dark:text-emerald-200'
                              : 'border-neutral-200 bg-neutral-50 text-neutral-800 dark:border-neutral-700 dark:bg-neutral-800 dark:text-neutral-200'
                            : item.state === 'low_quota'
                            ? 'border-amber-300 bg-amber-50 text-amber-800 dark:border-amber-800 dark:bg-amber-950/30 dark:text-amber-200'
                            : 'border-rose-300 bg-rose-50 text-rose-700 dark:border-rose-800 dark:bg-rose-950/30 dark:text-rose-200'
                        }`}
                      >
                        <span className="font-mono text-[10px] opacity-70">#{idx + 1}</span>
                        <span>{item.provider} · {item.label}</span>
                        {item.state === 'low_quota' && <span className="text-[10px]">(Low Quota)</span>}
                        {item.state === 'cooldown' && <span className="text-[10px]">({cdLeft}s)</span>}
                      </span>
                      {idx < dashboard.control_tower.next_up.length - 1 && (
                        <span className="text-neutral-400">→</span>
                      )}
                    </React.Fragment>
                  );
                })}
              </div>
            </div>
          )}

          <div className="grid gap-3 lg:grid-cols-3">
            <div className="rounded-xl border border-neutral-200 bg-white p-4 dark:border-neutral-800 dark:bg-neutral-900 lg:col-span-2">
              <div className="flex items-center justify-between text-xs">
                <span className="font-semibold">Hourly Calls &amp; Token Activity</span>
                <span className="text-[11px] text-neutral-500">
                  Free-tier tokens: {(dashboard.control_tower.free_vs_paid_tokens?.free_tokens ?? 0).toLocaleString()} · Paid tokens:{' '}
                  {(dashboard.control_tower.free_vs_paid_tokens?.paid_tokens ?? 0).toLocaleString()}
                </span>
              </div>
              <div className="mt-3 flex h-20 items-end gap-1.5">
                {(dashboard.control_tower.hourly_trend ?? []).length === 0 ? (
                  <p className="my-auto w-full text-center text-[11px] text-neutral-400">No hourly activity in selected window yet.</p>
                ) : (
                  (() => {
                    const maxCalls = Math.max(1, ...(dashboard.control_tower.hourly_trend as any[]).map((b) => b.calls || 0));
                    return (dashboard.control_tower.hourly_trend as any[]).map((b) => (
                      <div key={b.hour} className="flex flex-1 flex-col items-center gap-1" title={`${b.hour}: ${b.calls} calls, ${b.tokens} tokens, ${b.failovers} failovers`}>
                        <div className="flex w-full items-end justify-center h-14">
                          <div
                            className={`w-full max-w-[26px] rounded-t ${b.failovers > 0 ? 'bg-amber-500' : 'bg-[#8f3f5c]'}`}
                            style={{ height: `${Math.max(8, Math.round((b.calls / maxCalls) * 100))}%` }}
                          />
                        </div>
                        <span className="font-mono text-[9px] text-neutral-500">{b.hour.slice(0, 2)}h</span>
                      </div>
                    ));
                  })()
                )}
              </div>
            </div>

            <div className="rounded-xl border border-neutral-200 bg-white p-4 dark:border-neutral-800 dark:bg-neutral-900">
              <p className="text-xs font-semibold">Error Breakdown ({range})</p>
              <div className="mt-3 grid grid-cols-2 gap-2 text-xs">
                {[
                  { label: '429 Rate Limit', val: dashboard.control_tower.error_breakdown?.rate_limited ?? 0 },
                  { label: '401/402/403 Auth', val: dashboard.control_tower.error_breakdown?.auth_error ?? 0 },
                  { label: '5xx Server', val: dashboard.control_tower.error_breakdown?.server_error ?? 0 },
                  { label: 'Timeouts', val: dashboard.control_tower.error_breakdown?.timeout ?? 0 },
                ].map((e) => (
                  <div key={e.label} className="rounded-lg bg-neutral-50 px-2.5 py-2 dark:bg-neutral-800/50">
                    <p className="text-[10px] text-neutral-500">{e.label}</p>
                    <p className={`mt-0.5 font-mono text-sm font-semibold ${e.val > 0 ? 'text-rose-600' : ''}`}>{e.val}</p>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Level 2: Provider-Wise Rollup Summary Cards */}
      {tab === 'providers' && (dashboard?.providers ?? []).length > 0 && (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {(dashboard?.providers ?? []).map((grp: any) => (
            <div
              key={`card-${grp.provider}`}
              className="rounded-xl border border-neutral-200 bg-white p-4 shadow-sm dark:border-neutral-800 dark:bg-neutral-900"
            >
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <Zap className="h-4 w-4 text-[#8f3f5c]" />
                  <h3 className="text-sm font-semibold">{grp.provider}</h3>
                </div>
                <span className="rounded-full bg-emerald-500/10 px-2 py-0.5 text-[11px] font-medium text-emerald-700 dark:text-emerald-300">
                  {grp.healthy_keys}/{grp.enabled_keys} healthy
                </span>
              </div>
              <div className="mt-3 grid grid-cols-2 gap-2.5 text-xs">
                <div className="rounded-lg bg-neutral-50 p-2.5 dark:bg-neutral-800/50">
                  <p className="text-[10px] text-neutral-500">Calls (Used / Rem)</p>
                  <p className="mt-0.5 font-semibold">
                    {grp.calls}
                    {grp.has_requests_quota ? ` · ${grp.requests_remaining_total}/${grp.requests_limit_total} rem` : ''}
                  </p>
                </div>
                <div className="rounded-lg bg-neutral-50 p-2.5 dark:bg-neutral-800/50">
                  <p className="text-[10px] text-neutral-500">Tokens (Used / Rem)</p>
                  <p className="mt-0.5 font-semibold">
                    {grp.tokens.toLocaleString()}
                    {grp.has_tokens_quota ? ` · ${Number(grp.tokens_remaining_total).toLocaleString()} rem` : ''}
                  </p>
                </div>
                <div className="rounded-lg bg-neutral-50 p-2.5 dark:bg-neutral-800/50">
                  <p className="text-[10px] text-neutral-500">Success / Latency</p>
                  <p className="mt-0.5 font-semibold">
                    {grp.success_rate}%{grp.avg_latency_ms ? ` · ${grp.avg_latency_ms}ms` : ''}
                  </p>
                </div>
                <div className="rounded-lg bg-neutral-50 p-2.5 dark:bg-neutral-800/50">
                  <p className="text-[10px] text-neutral-500">Failovers / Keys</p>
                  <p className="mt-0.5 font-semibold">
                    {grp.failovers} failovers · {grp.total_keys} keys
                  </p>
                </div>
              </div>
              {grp.has_openrouter_credits && (
                <p className="mt-2 text-[11px] font-medium text-emerald-600">
                  Combined OpenRouter Credits Remaining: ${Number(grp.openrouter_credits_remaining).toFixed(4)}
                </p>
              )}
              {grp.provider === 'OpenAI' && (
                <div className="mt-2 rounded-lg border border-neutral-200/80 bg-neutral-50 px-2.5 py-2 text-[11px] dark:border-neutral-700 dark:bg-neutral-800/40">
                  {dashboard?.control_tower?.openai_billing?.admin_key_configured ? (
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div>
                        <span className="font-semibold text-neutral-800 dark:text-neutral-200">
                          Month Spend: ${Number(dashboard.control_tower.openai_billing.spend_month_usd ?? 0).toFixed(4)}
                        </span>
                        {dashboard.control_tower.openai_billing.remaining_usd != null && (
                          <span className="ml-2 font-semibold text-emerald-600">
                            · Rem: ${Number(dashboard.control_tower.openai_billing.remaining_usd).toFixed(2)}
                          </span>
                        )}
                      </div>
                      <div className="flex items-center gap-2">
                        <button
                          disabled={oaSyncing}
                          onClick={async () => {
                            setOaSyncing(true);
                            try {
                              await adminFetch('/ai-providers/openai-billing/sync', { method: 'POST' });
                              setNotice('Synced OpenAI organization spend.');
                              void loadData();
                            } catch (err) {
                              setError(err instanceof Error ? err.message : 'Sync failed');
                            } finally {
                              setOaSyncing(false);
                            }
                          }}
                          className="font-medium text-[#8f3f5c] hover:underline"
                        >
                          {oaSyncing ? 'Syncing...' : 'Sync $'}
                        </button>
                        <button
                          onClick={() => {
                            setOaBudgetUsd(String(dashboard?.control_tower?.openai_billing?.budget_usd ?? ''));
                            setOaModalOpen(true);
                          }}
                          className="text-neutral-500 hover:underline"
                        >
                          Edit
                        </button>
                      </div>
                    </div>
                  ) : (
                    <button
                      onClick={() => setOaModalOpen(true)}
                      className="font-medium text-[#8f3f5c] hover:underline"
                    >
                      + Add OpenAI Org Admin Key for $ Spend &amp; Balance
                    </button>
                  )}
                </div>
              )}
              <div className="mt-3 flex items-center justify-between gap-2 border-t border-neutral-100 pt-2.5 text-[11px] dark:border-neutral-800">
                <button
                  disabled={testingProvider === grp.provider}
                  onClick={() => void handleTestAllInProvider(grp)}
                  className="inline-flex items-center gap-1 rounded border border-neutral-300 px-2.5 py-1 font-medium hover:bg-neutral-50 dark:border-neutral-700"
                >
                  <Play className="h-3 w-3" />
                  {testingProvider === grp.provider ? 'Testing...' : 'Test All Keys'}
                </button>
                <button
                  onClick={() =>
                    setCollapsedProviders((prev) => ({ ...prev, [grp.provider]: !prev[grp.provider] }))
                  }
                  className="font-medium text-[#8f3f5c] hover:underline"
                >
                  {collapsedProviders[grp.provider] ? 'Expand Keys' : 'Collapse Keys'}
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      <div className="flex flex-wrap gap-1.5 border-b border-neutral-200 pb-2 dark:border-neutral-800">
        <button
          onClick={() => setTab('providers')}
          className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition ${
            tab === 'providers'
              ? 'bg-[#8f3f5c] text-white'
              : 'text-neutral-600 hover:bg-neutral-100 dark:text-neutral-300 dark:hover:bg-neutral-800'
          }`}
        >
          <Cpu className="h-3.5 w-3.5" />
          Providers &amp; Keys ({dashboard?.accounts?.length ?? 0})
        </button>
        <button
          onClick={() => setTab('events')}
          className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition ${
            tab === 'events'
              ? 'bg-[#8f3f5c] text-white'
              : 'text-neutral-600 hover:bg-neutral-100 dark:text-neutral-300 dark:hover:bg-neutral-800'
          }`}
        >
          <Activity className="h-3.5 w-3.5" />
          Activity &amp; Failover Log
        </button>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-700 dark:border-rose-900/50 dark:bg-rose-950/30 dark:text-rose-300">
          {error}
        </div>
      )}
      {notice && (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs text-emerald-700 dark:border-emerald-900/50 dark:bg-emerald-950/30 dark:text-emerald-300">
          {notice}
        </div>
      )}

      {loading && !dashboard ? (
        <div className="rounded-xl border border-neutral-200 bg-white p-8 text-center text-xs text-neutral-500 dark:border-neutral-800 dark:bg-neutral-900">
          Loading AI provider telemetry...
        </div>
      ) : tab === 'providers' ? (
        <div className="space-y-5">
          {(dashboard?.providers ?? []).length === 0 ? (
            <div className="rounded-xl border border-neutral-200 bg-white p-8 text-center text-xs text-neutral-500 dark:border-neutral-800 dark:bg-neutral-900">
              No provider keys configured yet. Click <strong>Add Provider Key</strong> to add Groq, OpenRouter, OpenAI, Gemini, or Free Model accounts.
            </div>
          ) : (
            (dashboard?.providers ?? []).map((grp: any) => (
              <section
                key={grp.provider}
                className="overflow-hidden rounded-xl border border-neutral-200 bg-white dark:border-neutral-800 dark:bg-neutral-900"
              >
                <div className="flex flex-wrap items-center justify-between gap-3 border-b border-neutral-200 bg-neutral-50 px-4 py-3 dark:border-neutral-800 dark:bg-neutral-800/50">
                  <div className="flex flex-wrap items-center gap-2.5">
                    <Zap className="h-4 w-4 text-[#8f3f5c]" />
                    <h2 className="text-sm font-semibold">{grp.provider}</h2>
                    <span className="rounded-full bg-neutral-200/70 px-2 py-0.5 text-[11px] font-medium dark:bg-neutral-700">
                      {grp.healthy_keys} healthy · {grp.cooldown_keys} cooldown · {grp.total_keys} keys
                    </span>
                    {grp.has_requests_quota && (
                      <span className="rounded-full bg-emerald-500/10 px-2 py-0.5 text-[11px] font-medium text-emerald-700 dark:text-emerald-300">
                        Rem Calls: {grp.requests_remaining_total}/{grp.requests_limit_total}
                      </span>
                    )}
                    {grp.has_tokens_quota && (
                      <span className="rounded-full bg-amber-500/10 px-2 py-0.5 text-[11px] font-medium text-amber-700 dark:text-amber-300">
                        Rem Tokens: {Number(grp.tokens_remaining_total).toLocaleString()}
                      </span>
                    )}
                  </div>
                  <div className="flex flex-wrap items-center gap-3 text-xs text-neutral-500">
                    <span>Calls: <strong className="text-neutral-900 dark:text-neutral-100">{grp.calls}</strong></span>
                    <span>Tokens: <strong className="text-neutral-900 dark:text-neutral-100">{grp.tokens.toLocaleString()}</strong></span>
                    <span>Success: <strong className="text-neutral-900 dark:text-neutral-100">{grp.success_rate}%</strong></span>
                    <button
                      disabled={testingProvider === grp.provider}
                      onClick={() => void handleTestAllInProvider(grp)}
                      className="rounded border border-neutral-300 px-2 py-0.5 text-[11px] font-medium text-neutral-700 hover:bg-neutral-100 dark:border-neutral-700 dark:text-neutral-200"
                    >
                      {testingProvider === grp.provider ? 'Testing...' : 'Test All'}
                    </button>
                    <button
                      onClick={() => openCreateModal(grp.provider)}
                      className="font-medium text-[#8f3f5c] hover:underline"
                    >
                      + Add {grp.provider} Key
                    </button>
                  </div>
                </div>

                {!collapsedProviders[grp.provider] && (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead className="border-b border-neutral-200 text-[11px] text-neutral-500 dark:border-neutral-800">
                      <tr>
                        <th className="px-4 py-2.5">Account / Key</th>
                        <th className="px-4 py-2.5">Model &amp; Order</th>
                        <th className="px-4 py-2.5">Status</th>
                        <th className="px-4 py-2.5">Calls / Quota</th>
                        <th className="px-4 py-2.5">Tokens / Reset</th>
                        <th className="px-4 py-2.5">Actions</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-neutral-200 dark:divide-neutral-800">
                      {grp.accounts.map((acc: any) => {
                        const tel = acc.telemetry || {};
                        const st = acc.stats || {};
                        return (
                          <tr key={acc.id}>
                            <td className="px-4 py-3">
                              <div className="font-semibold text-neutral-900 dark:text-neutral-100">
                                {acc.label}
                                {acc.is_default && (
                                  <span className="ml-2 rounded-full bg-amber-500/15 px-2 py-0.5 text-[10px] font-semibold text-amber-600">
                                    Default
                                  </span>
                                )}
                              </div>
                              <div className="font-mono text-[11px] text-neutral-500">
                                {acc.masked_key}{acc.account_email ? ` · ${acc.account_email}` : ''}
                              </div>
                            </td>
                            <td className="px-4 py-3">
                              <div className="font-mono text-[11px]">{acc.model}</div>
                              <div className="text-[11px] text-neutral-500">Priority #{acc.sequence}</div>
                            </td>
                            <td className="px-4 py-3">
                              {!acc.enabled ? (
                                <span className="text-neutral-400">Disabled</span>
                              ) : acc.in_cooldown ? (
                                <div className="space-y-0.5">
                                  <span className="inline-flex items-center gap-1 text-amber-600 font-medium">
                                    <Clock className="h-3.5 w-3.5" />
                                    Cooldown ({Math.max(0, (acc.cooldown_seconds_left ?? 0) - elapsedSec)}s)
                                  </span>
                                  {acc.last_error && (
                                    <div className="max-w-[180px] truncate text-[10px] text-rose-500" title={acc.last_error}>
                                      {acc.last_error}
                                    </div>
                                  )}
                                </div>
                              ) : acc.low_quota ? (
                                <span className="inline-flex items-center gap-1 text-amber-600 font-medium">
                                  <ShieldAlert className="h-3.5 w-3.5" />
                                  Skipped: Low Quota
                                </span>
                              ) : (
                                <span className="inline-flex items-center gap-1 text-emerald-600 font-medium">
                                  <CheckCircle2 className="h-3.5 w-3.5" />
                                  Healthy{tel.last_latency_ms ? ` · ${tel.last_latency_ms}ms` : ''}
                                </span>
                              )}
                            </td>
                            <td className="px-4 py-3">
                              <div>Used: <strong>{st.calls ?? 0}</strong></div>
                              {tel.requests_remaining != null && (
                                <div className="text-[11px] text-neutral-500">
                                  Rem: {tel.requests_remaining}/{tel.requests_limit ?? '?'}
                                </div>
                              )}
                            </td>
                            <td className="px-4 py-3">
                              <div>Used: <strong>{(st.tokens ?? 0).toLocaleString()}</strong></div>
                              {tel.tokens_remaining != null && (
                                <div className="text-[11px] text-neutral-500">
                                  Rem: {Number(tel.tokens_remaining).toLocaleString()}
                                  {tel.tokens_reset_raw ? ` · resets ${tel.tokens_reset_raw}` : ''}
                                </div>
                              )}
                              {tel.openrouter_limit_remaining != null && (
                                <div className="text-[11px] text-emerald-600">
                                  Credits left: ${Number(tel.openrouter_limit_remaining).toFixed(4)}
                                </div>
                              )}
                            </td>
                            <td className="px-4 py-3">
                              <div className="flex flex-wrap items-center gap-1.5">
                                <button
                                  disabled={testingId === acc.id}
                                  onClick={() => void handleTestAccount(acc)}
                                  title="Test connection & refresh headers"
                                  className="inline-flex items-center gap-1 rounded border border-neutral-300 px-2 py-1 text-[11px] hover:bg-neutral-50 dark:border-neutral-700"
                                >
                                  <Play className="h-3 w-3" />
                                  {testingId === acc.id ? '...' : 'Test'}
                                </button>
                                {acc.in_cooldown && (
                                  <button
                                    onClick={() => void handleClearCooldown(acc)}
                                    title="Clear cooldown"
                                    className="inline-flex items-center gap-1 rounded border border-amber-400 px-2 py-1 text-[11px] text-amber-600 hover:bg-amber-50"
                                  >
                                    <RotateCcw className="h-3 w-3" />
                                  </button>
                                )}
                                {!acc.is_default && acc.enabled && (
                                  <button
                                    onClick={() => void handlePatchQuick(acc, { is_default: true }, `${acc.label} set as default.`)}
                                    title="Set as Default"
                                    className="rounded border border-neutral-300 p-1 hover:bg-neutral-50 dark:border-neutral-700"
                                  >
                                    <Star className="h-3 w-3" />
                                  </button>
                                )}
                                <button
                                  onClick={() =>
                                    void handlePatchQuick(
                                      acc,
                                      { enabled: !acc.enabled },
                                      `${acc.label} ${acc.enabled ? 'disabled' : 'enabled'}.`
                                    )
                                  }
                                  className="rounded border border-neutral-300 px-2 py-1 text-[11px] hover:bg-neutral-50 dark:border-neutral-700"
                                >
                                  {acc.enabled ? 'Disable' : 'Enable'}
                                </button>
                                <button
                                  onClick={() => openEditModal(acc)}
                                  title="Edit"
                                  className="rounded border border-neutral-300 p-1 hover:bg-neutral-50 dark:border-neutral-700"
                                >
                                  <Edit3 className="h-3 w-3" />
                                </button>
                                <button
                                  onClick={() => void handleDeleteAccount(acc)}
                                  title="Delete"
                                  className="rounded border border-rose-300 p-1 text-rose-600 hover:bg-rose-50"
                                >
                                  <Trash2 className="h-3 w-3" />
                                </button>
                              </div>
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
                )}
              </section>
            ))
          )}
        </div>
      ) : (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap items-center gap-2">
              <select
                value={filterProvider}
                onChange={(e) => setFilterProvider(e.target.value)}
                className="rounded-lg border border-neutral-200 bg-white px-3 py-2 text-xs dark:border-neutral-700 dark:bg-neutral-900"
              >
                <option value="">All Providers</option>
                {presets.map((p) => (
                  <option key={p.id} value={p.id}>{p.label}</option>
                ))}
              </select>
              <select
                value={filterOutcome}
                onChange={(e) => setFilterOutcome(e.target.value)}
                className="rounded-lg border border-neutral-200 bg-white px-3 py-2 text-xs dark:border-neutral-700 dark:bg-neutral-900"
              >
                <option value="">All Outcomes</option>
                <option value="success">Success</option>
                <option value="rate_limited">Rate Limited (429)</option>
                <option value="auth_error">Auth / Credits Error</option>
                <option value="server_error">Server Error</option>
                <option value="timeout">Timeout</option>
              </select>
              <label className="flex items-center gap-1.5 text-xs">
                <input
                  type="checkbox"
                  checked={failoverOnly}
                  onChange={(e) => setFailoverOnly(e.target.checked)}
                />
                <span>Failover Events Only</span>
              </label>
            </div>
            <a
              href="/api/v1/admin/ai-providers/events/export"
              className="inline-flex items-center gap-1.5 rounded-lg border border-neutral-200 bg-white px-3 py-2 text-xs font-medium hover:bg-neutral-50 dark:border-neutral-700 dark:bg-neutral-900"
            >
              <Download className="h-3.5 w-3.5" />
              Export CSV
            </a>
          </div>

          <div className="overflow-x-auto rounded-xl border border-neutral-200 bg-white dark:border-neutral-800 dark:bg-neutral-900">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-neutral-200 bg-neutral-50 text-neutral-500 dark:border-neutral-800 dark:bg-neutral-800/50">
                <tr>
                  <th className="px-4 py-3">Time</th>
                  <th className="px-4 py-3">Provider · Key</th>
                  <th className="px-4 py-3">Model</th>
                  <th className="px-4 py-3">Outcome</th>
                  <th className="px-4 py-3">Tokens</th>
                  <th className="px-4 py-3">Latency</th>
                  <th className="px-4 py-3">Details</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-neutral-200 dark:divide-neutral-800">
                {events.map((ev) => (
                  <tr key={ev.id}>
                    <td className="px-4 py-2.5 font-mono text-[11px]">{new Date(ev.created_at).toLocaleString()}</td>
                    <td className="px-4 py-2.5">
                      <span className="font-semibold">{ev.provider}</span> · {ev.account_label}
                      {ev.is_failover && (
                        <span className="ml-1.5 rounded bg-amber-500/15 px-1.5 py-0.5 text-[10px] font-medium text-amber-600">
                          Failover
                        </span>
                      )}
                    </td>
                    <td className="px-4 py-2.5 font-mono text-[11px]">{ev.model}</td>
                    <td className="px-4 py-2.5">
                      {ev.outcome === 'success' ? (
                        <span className="text-emerald-600 font-medium">200 OK</span>
                      ) : (
                        <span className="inline-flex items-center gap-1 text-rose-600 font-medium">
                          <ShieldAlert className="h-3.5 w-3.5" />
                          {ev.outcome} ({ev.status_code ?? 'err'})
                        </span>
                      )}
                    </td>
                    <td className="px-4 py-2.5 font-mono text-[11px]">{ev.total_tokens || 0}</td>
                    <td className="px-4 py-2.5 font-mono text-[11px]">{ev.latency_ms ? `${ev.latency_ms}ms` : '—'}</td>
                    <td className="max-w-[260px] truncate px-4 py-2.5 text-[11px] text-neutral-500" title={ev.error_message || ''}>
                      {ev.error_message || (ev.requests_remaining != null ? `Rem req: ${ev.requests_remaining}` : '—')}
                    </td>
                  </tr>
                ))}
                {events.length === 0 && (
                  <tr>
                    <td colSpan={7} className="px-4 py-6 text-center text-neutral-500">
                      No provider activity events recorded yet.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {oaModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4">
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              setOaSyncing(true);
              setError('');
              setNotice('');
              try {
                const payload: Record<string, unknown> = {};
                if (oaAdminKey.trim()) payload.admin_key = oaAdminKey.trim();
                if (oaBudgetUsd.trim()) payload.budget_usd = Number(oaBudgetUsd);
                if (oaCurrentBalanceUsd.trim()) payload.current_balance_usd = Number(oaCurrentBalanceUsd);
                const res = await adminFetch<any>('/ai-providers/openai-billing', {
                  method: 'PATCH',
                  body: JSON.stringify(payload),
                });
                setOaModalOpen(false);
                setOaAdminKey('');
                if (res.ok) {
                  setNotice(`OpenAI billing synced: $${Number(res.spend_month_usd ?? 0).toFixed(4)} spent this month.`);
                } else {
                  setError(`OpenAI Admin Key saved, but sync returned: ${res.error}`);
                }
                void loadData();
              } catch (err) {
                setError(err instanceof Error ? err.message : 'Failed to save OpenAI Org Admin Key');
              } finally {
                setOaSyncing(false);
              }
            }}
            className="w-full max-w-md space-y-4 rounded-2xl border border-neutral-200 bg-white p-6 shadow-2xl dark:border-neutral-800 dark:bg-neutral-900"
          >
            <h3 className="font-serif text-xl font-semibold">OpenAI Organization Billing</h3>
            <p className="text-xs text-neutral-500">
              Add your OpenAI Organization Admin Key (<code>sk-admin-...</code>) to sync live month-to-date USD spend and remaining credit balance.
            </p>
            <label className="block text-xs">
              <span className="font-medium">Organization Admin Key</span>
              <input
                type="password"
                value={oaAdminKey}
                onChange={(e) => setOaAdminKey(e.target.value)}
                placeholder={dashboard?.control_tower?.openai_billing?.admin_key_configured ? '•••••••• (unchanged)' : 'sk-admin-...'}
                className="mt-1 w-full rounded-lg border border-neutral-200 bg-white px-3 py-2 font-mono text-xs dark:border-neutral-700 dark:bg-neutral-950"
              />
            </label>
            <label className="block text-xs">
              <span className="font-medium">Current Credit Balance ($) — from OpenAI Billing</span>
              <input
                type="number"
                step="0.01"
                min={0}
                value={oaCurrentBalanceUsd}
                onChange={(e) => setOaCurrentBalanceUsd(e.target.value)}
                placeholder="e.g. 9.67 (auto-decrements with new spend)"
                className="mt-1 w-full rounded-lg border border-neutral-200 bg-white px-3 py-2 font-mono text-xs dark:border-neutral-700 dark:bg-neutral-950"
              />
            </label>
            <label className="block text-xs">
              <span className="font-medium">Monthly Spend Limit ($) (optional)</span>
              <input
                type="number"
                step="0.01"
                min={0}
                value={oaBudgetUsd}
                onChange={(e) => setOaBudgetUsd(e.target.value)}
                placeholder="e.g. 100.00"
                className="mt-1 w-full rounded-lg border border-neutral-200 bg-white px-3 py-2 font-mono text-xs dark:border-neutral-700 dark:bg-neutral-950"
              />
            </label>
            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setOaModalOpen(false)}
                className="rounded-lg border border-neutral-300 px-4 py-2 text-xs font-medium dark:border-neutral-700"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={oaSyncing}
                className="rounded-lg bg-[#8f3f5c] px-4 py-2 text-xs font-semibold text-white hover:brightness-110 disabled:opacity-50"
              >
                {oaSyncing ? 'Syncing...' : 'Save & Sync $'}
              </button>
            </div>
          </form>
        </div>
      )}

      {modalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4">
          <form
            onSubmit={handleSaveAccount}
            className="w-full max-w-lg space-y-4 rounded-2xl border border-neutral-200 bg-white p-6 shadow-2xl dark:border-neutral-800 dark:bg-neutral-900"
          >
            <h3 className="font-serif text-xl font-semibold">
              {editingId ? 'Edit Provider Key' : 'Add AI Provider Key'}
            </h3>
            <div className="grid gap-3 sm:grid-cols-2">
              <label className="block text-xs">
                <span className="font-medium">Provider</span>
                <select
                  value={form.provider}
                  onChange={(e) => handleProviderPresetChange(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-neutral-200 bg-white px-3 py-2 text-xs dark:border-neutral-700 dark:bg-neutral-950"
                >
                  {presets.map((p) => (
                    <option key={p.id} value={p.id}>{p.label}</option>
                  ))}
                </select>
              </label>
              <label className="block text-xs">
                <span className="font-medium">Account Label *</span>
                <input
                  required
                  value={form.label}
                  onChange={(e) => setForm({ ...form, label: e.target.value })}
                  placeholder="e.g. Groq Key 2 / OpenRouter Free"
                  className="mt-1 w-full rounded-lg border border-neutral-200 bg-white px-3 py-2 text-xs dark:border-neutral-700 dark:bg-neutral-950"
                />
              </label>
              <label className="block text-xs">
                <span className="font-medium">Account Email / Note</span>
                <input
                  value={form.account_email}
                  onChange={(e) => setForm({ ...form, account_email: e.target.value })}
                  placeholder="owner@example.com"
                  className="mt-1 w-full rounded-lg border border-neutral-200 bg-white px-3 py-2 text-xs dark:border-neutral-700 dark:bg-neutral-950"
                />
              </label>
              <label className="block text-xs">
                <span className="font-medium">Priority Sequence</span>
                <input
                  type="number"
                  min={1}
                  max={999}
                  value={form.sequence}
                  onChange={(e) => setForm({ ...form, sequence: e.target.value })}
                  className="mt-1 w-full rounded-lg border border-neutral-200 bg-white px-3 py-2 text-xs dark:border-neutral-700 dark:bg-neutral-950"
                />
              </label>
              <label className="block text-xs sm:col-span-2">
                <span className="font-medium">Base URL *</span>
                <input
                  required
                  value={form.base_url}
                  onChange={(e) => setForm({ ...form, base_url: e.target.value })}
                  placeholder="https://api.groq.com/openai/v1"
                  className="mt-1 w-full rounded-lg border border-neutral-200 bg-white px-3 py-2 font-mono text-xs dark:border-neutral-700 dark:bg-neutral-950"
                />
              </label>
              <label className="block text-xs sm:col-span-2">
                <span className="font-medium">API Key {editingId ? '(leave blank to keep existing)' : '*'}</span>
                <div className="mt-1 flex gap-2">
                  <input
                    required={!editingId}
                    type="password"
                    value={form.api_key}
                    onChange={(e) => setForm({ ...form, api_key: e.target.value })}
                    placeholder={editingId ? '•••••••• (unchanged)' : 'Paste API key'}
                    className="flex-1 rounded-lg border border-neutral-200 bg-white px-3 py-2 font-mono text-xs dark:border-neutral-700 dark:bg-neutral-950"
                  />
                  <button
                    type="button"
                    disabled={fetchingModels || (!form.api_key.trim() && !editingId)}
                    onClick={() => void handleFetchModels()}
                    className="shrink-0 rounded-lg border border-[#8f3f5c] px-3 py-2 text-xs font-medium text-[#8f3f5c] hover:bg-[#8f3f5c]/10 disabled:opacity-50"
                  >
                    {fetchingModels ? 'Fetching...' : 'Fetch Models'}
                  </button>
                </div>
                {fetchModelsMsg && (
                  <p className="mt-1 text-[11px] text-neutral-500">{fetchModelsMsg}</p>
                )}
              </label>
              <div className="sm:col-span-2">
                <label className="block text-xs">
                  <span className="font-medium">Model ID *</span>
                  {fetchedModels.length > 0 ? (
                    <select
                      value={form.model}
                      onChange={(e) => setForm({ ...form, model: e.target.value })}
                      className="mt-1 w-full rounded-lg border border-neutral-200 bg-white px-3 py-2 font-mono text-xs dark:border-neutral-700 dark:bg-neutral-950"
                    >
                      {fetchedModels.map((m) => (
                        <option key={m} value={m}>{m}</option>
                      ))}
                    </select>
                  ) : (
                    <input
                      required
                      value={form.model}
                      onChange={(e) => setForm({ ...form, model: e.target.value })}
                      placeholder="e.g. qwen/qwen3.8-27b"
                      className="mt-1 w-full rounded-lg border border-neutral-200 bg-white px-3 py-2 font-mono text-xs dark:border-neutral-700 dark:bg-neutral-950"
                    />
                  )}
                </label>
                {activePreset?.suggested_models?.length && fetchedModels.length === 0 ? (
                  <div className="mt-1.5 flex flex-wrap gap-1">
                    {activePreset.suggested_models.map((m) => (
                      <button
                        type="button"
                        key={m}
                        onClick={() => setForm({ ...form, model: m })}
                        className="rounded border border-neutral-200 px-2 py-0.5 font-mono text-[10px] hover:border-[#8f3f5c] dark:border-neutral-700"
                      >
                        {m}
                      </button>
                    ))}
                  </div>
                ) : null}
              </div>
            </div>
            <div className="flex items-center gap-5 text-xs">
              <label className="flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={form.is_default}
                  onChange={(e) => setForm({ ...form, is_default: e.target.checked })}
                />
                <span>Set as Default Provider Key</span>
              </label>
              <label className="flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={form.enabled}
                  onChange={(e) => setForm({ ...form, enabled: e.target.checked })}
                />
                <span>Enabled in Failover Pool</span>
              </label>
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setModalOpen(false)}
                className="rounded-lg border border-neutral-300 px-4 py-2 text-xs font-medium dark:border-neutral-700"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={saving}
                className="rounded-lg bg-[#8f3f5c] px-4 py-2 text-xs font-semibold text-white hover:brightness-110 disabled:opacity-50"
              >
                {saving ? 'Saving...' : editingId ? 'Save Changes' : 'Add Key'}
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
