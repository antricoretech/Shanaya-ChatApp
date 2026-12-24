'use client';

import React, { useCallback, useEffect, useState } from 'react';
import Link from 'next/link';
import {
  Camera,
  CheckCircle2,
  XCircle,
  Clock,
  RefreshCw,
  Coins,
  Layers,
  ShieldAlert,
  Gauge,
  ArrowLeft,
} from 'lucide-react';
import { adminFetch } from '../../../lib/admin-client';

type TimeWindow = '24h' | '7d' | '30d';

interface ImageMonitorData {
  window: TimeWindow;
  pixverse: {
    mode: string;
    model: string;
    relax_mode: boolean;
    cli_available: boolean;
    cli_path: string;
    queue: {
      max_slots: number;
      in_flight_total: number;
      in_flight_chat: number;
      in_flight_cron: number;
      waiting_chat: number;
      waiting_cron: number;
      active_users_count: number;
    };
  };
  summary: {
    total_requested: number;
    completed: number;
    failed: number;
    moderated: number;
    timeout: number;
    queue_timeout: number;
    rate_limited: number;
    success_rate: number;
    avg_latency_ms: number | null;
    avg_queue_wait_ms: number;
    credits_consumed_window: number;
    credits_refunded_window: number;
    credits_consumed_total: number;
  };
  by_source: Record<string, { requested: number; completed: number; failed: number }>;
  by_model: Record<string, { requested: number; completed: number; failed: number }>;
  by_ratio: Record<string, number>;
  trend: Array<{ key: string; label: string; completed: number; failed: number }>;
  top_users: Array<{ email: string; requests: number; credits_consumed: number }>;
  recent_events: Array<{
    id: string;
    user_email: string;
    source: string;
    provider: string;
    model_requested: string;
    model_used: string | null;
    aspect_ratio: string;
    relax_mode: boolean;
    status: string;
    credits_charged: number;
    latency_ms: number | null;
    queue_wait_ms: number;
    error_message: string | null;
    created_at: string;
  }>;
}

export default function AdminImageMonitorPage() {
  const [data, setData] = useState<ImageMonitorData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [windowVal, setWindowVal] = useState<TimeWindow>('7d');
  const [autoRefresh, setAutoRefresh] = useState(15);

  const loadData = useCallback(
    (win: TimeWindow = windowVal) => {
      setLoading(true);
      setError(null);
      adminFetch<ImageMonitorData>(`/image-monitor?window=${win}`)
        .then((res) => {
          setData(res);
          setLoading(false);
        })
        .catch((err) => {
          setError(err.message || 'Failed to load image monitor.');
          setLoading(false);
        });
    },
    [windowVal]
  );

  useEffect(() => {
    loadData(windowVal);
  }, [loadData, windowVal]);

  useEffect(() => {
    if (!autoRefresh) return;
    const id = setInterval(() => loadData(windowVal), autoRefresh * 1000);
    return () => clearInterval(id);
  }, [autoRefresh, loadData, windowVal]);

  if (loading && !data) {
    return (
      <div className="flex flex-col items-center justify-center min-h-[45vh] text-[#5E4F61]">
        <RefreshCw className="animate-spin mb-3 text-[#8F3557]" size={26} />
        <p className="text-sm">Loading PixVerse &amp; Image Generation telemetry…</p>
      </div>
    );
  }

  if (error) {
    return (
      <div className="p-6 rounded-2xl bg-rose-50 border border-rose-200 text-rose-800">
        <p className="font-semibold mb-2">Failed to load Image Monitor</p>
        <p className="text-xs mb-3">{error}</p>
        <button onClick={() => loadData(windowVal)} className="px-3 py-1.5 rounded-xl bg-[#8F3557] text-white text-xs">
          Retry
        </button>
      </div>
    );
  }

  if (!data) return null;

  const { pixverse, summary, trend } = data;
  const q = pixverse.queue;
  const maxBar = Math.max(1, ...trend.map((t) => t.completed + t.failed));

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 text-xs text-[#7A6B7D] mb-1">
            <Link href="/admin" className="hover:text-[#8F3557] inline-flex items-center gap-1">
              <ArrowLeft size={12} /> Command Center
            </Link>
          </div>
          <h1 className="font-serif text-3xl font-semibold text-[#3D2430]">Image &amp; PixVerse Monitor</h1>
          <p className="text-xs text-[#5E4F61] mt-1">
            Track user image requests, credit burn/refunds, PixVerse CLI health, and priority queue slots
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="inline-flex rounded-xl bg-white border border-[#e5ddd5] p-0.5">
            {(['24h', '7d', '30d'] as TimeWindow[]).map((w) => (
              <button
                key={w}
                onClick={() => setWindowVal(w)}
                className={`px-2.5 py-1 rounded-lg text-xs font-medium ${
                  windowVal === w ? 'bg-[#8F3557] text-white' : 'text-[#5E4F61] hover:text-[#3D2430]'
                }`}
              >
                {w}
              </button>
            ))}
          </div>

          <select
            aria-label="Auto refresh"
            value={autoRefresh}
            onChange={(e) => setAutoRefresh(Number(e.target.value))}
            className="px-2.5 py-1.5 rounded-xl bg-white border border-[#e5ddd5] text-xs text-[#5E4F61]"
          >
            <option value={0}>Auto: Off</option>
            <option value={15}>Auto: 15s</option>
            <option value={30}>Auto: 30s</option>
          </select>

          <button
            onClick={() => loadData(windowVal)}
            disabled={loading}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-white border border-[#e5ddd5] text-xs font-medium text-[#3D2430]"
          >
            <RefreshCw size={13} className={loading ? 'animate-spin text-[#8F3557]' : 'text-[#8F3557]'} />
            <span>Refresh</span>
          </button>
        </div>
      </div>

      {/* PixVerse Engine & Priority Queue Banner */}
      <div className="p-5 rounded-2xl bg-white border border-[#e5ddd5] grid grid-cols-1 lg:grid-cols-4 gap-4 items-center">
        <div>
          <span className="text-[11px] font-semibold uppercase tracking-wider text-[#7A6B7D]">PixVerse Engine</span>
          <div className="flex items-center gap-2 mt-1">
            <span className="text-lg font-serif font-bold text-[#3D2430] uppercase">{pixverse.mode}</span>
            <span
              className={`px-2 py-0.5 rounded-full text-[10px] font-semibold border ${
                pixverse.cli_available
                  ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                  : 'bg-amber-50 text-amber-800 border-amber-200'
              }`}
            >
              {pixverse.cli_available ? 'CLI Ready' : 'CLI Not Found'}
            </span>
          </div>
          <p className="text-[11px] font-mono text-[#5E4F61] mt-1">
            Model: {pixverse.model} · {pixverse.relax_mode ? 'Relax Mode' : 'Fast Mode'}
          </p>
        </div>

        <div>
          <span className="text-[11px] font-semibold uppercase tracking-wider text-[#7A6B7D]">Priority Queue Slots</span>
          <div className="text-2xl font-serif font-bold text-[#3D2430] mt-1">
            {q.in_flight_total} / {q.max_slots} <span className="text-xs font-normal text-[#5E4F61]">in flight</span>
          </div>
          <p className="text-[11px] text-[#5E4F61] mt-1">
            Chat: {q.in_flight_chat} active ({q.waiting_chat} queued) · Cron: {q.in_flight_cron} active ({q.waiting_cron} queued)
          </p>
        </div>

        <div>
          <span className="text-[11px] font-semibold uppercase tracking-wider text-[#7A6B7D]">Latency &amp; Queue Wait</span>
          <div className="text-2xl font-serif font-bold text-[#3D2430] mt-1">
            {summary.avg_latency_ms != null ? `${(summary.avg_latency_ms / 1000).toFixed(1)}s` : '—'}
          </div>
          <p className="text-[11px] text-[#5E4F61] mt-1">
            Avg queue wait: {(summary.avg_queue_wait_ms / 1000).toFixed(1)}s · 1 slot reserved for live chat
          </p>
        </div>

        <div className="flex flex-col gap-1.5 text-xs">
          <span className="text-[11px] font-semibold uppercase tracking-wider text-[#7A6B7D]">Protection Rules</span>
          <span className="text-[11px] text-[#5E4F61]">• 1 active photo request per user</span>
          <span className="text-[11px] text-[#5E4F61]">• 45s user queue timeout (auto-refunds)</span>
          <span className="text-[11px] text-[#5E4F61]">• Crons yield when chat users wait</span>
        </div>
      </div>

      {/* KPI Strip */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <div className="p-5 rounded-2xl bg-white border border-[#e5ddd5]">
          <div className="flex items-center justify-between text-xs text-[#7A6B7D] font-semibold uppercase">
            <span>Total Requested ({windowVal})</span>
            <Camera size={16} className="text-[#8F3557]" />
          </div>
          <div className="text-3xl font-serif font-bold text-[#3D2430] mt-2">{summary.total_requested}</div>
          <p className="text-xs text-[#5E4F61] mt-1">
            <span className="text-emerald-700 font-semibold">{summary.completed} generated</span> ·{' '}
            <span className={summary.failed > 0 ? 'text-rose-600 font-semibold' : ''}>{summary.failed} failed</span>
          </p>
        </div>

        <div className="p-5 rounded-2xl bg-white border border-[#e5ddd5]">
          <div className="flex items-center justify-between text-xs text-[#7A6B7D] font-semibold uppercase">
            <span>Success Rate</span>
            <Gauge size={16} className="text-emerald-700" />
          </div>
          <div className="text-3xl font-serif font-bold text-[#3D2430] mt-2">{summary.success_rate}%</div>
          <p className="text-xs text-[#5E4F61] mt-1">
            {summary.moderated} moderated · {summary.timeout} timeout · {summary.queue_timeout} queue full
          </p>
        </div>

        <div className="p-5 rounded-2xl bg-white border border-[#e5ddd5]">
          <div className="flex items-center justify-between text-xs text-[#7A6B7D] font-semibold uppercase">
            <span>Credits Consumed ({windowVal})</span>
            <Coins size={16} className="text-[#7A541C]" />
          </div>
          <div className="text-3xl font-serif font-bold text-[#3D2430] mt-2">{summary.credits_consumed_window}</div>
          <p className="text-xs text-[#5E4F61] mt-1">
            {summary.credits_refunded_window} refunded · {summary.credits_consumed_total} all-time
          </p>
        </div>

        <div className="p-5 rounded-2xl bg-white border border-[#e5ddd5]">
          <div className="flex items-center justify-between text-xs text-[#7A6B7D] font-semibold uppercase">
            <span>Per-User Guard Blocks</span>
            <ShieldAlert size={16} className="text-amber-600" />
          </div>
          <div className="text-3xl font-serif font-bold text-[#3D2430] mt-2">{summary.rate_limited}</div>
          <p className="text-xs text-[#5E4F61] mt-1">
            Duplicate concurrent photo requests blocked
          </p>
        </div>
      </div>

      {/* Trend & Breakdowns */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 p-5 rounded-2xl bg-white border border-[#e5ddd5]">
          <div className="flex items-center justify-between mb-3">
            <h2 className="font-serif text-lg font-semibold text-[#3D2430]">Completed vs Failed ({windowVal})</h2>
            <span className="text-xs text-[#5E4F61]">Green: Completed · Rose: Failed</span>
          </div>
          <div className="h-32 flex items-end gap-1.5">
            {trend.map((pt) => {
              const total = pt.completed + pt.failed;
              const hPct = total === 0 ? 4 : Math.max(8, Math.round((total / maxBar) * 100));
              const failPct = total === 0 ? 0 : Math.round((pt.failed / total) * 100);
              return (
                <div
                  key={pt.key}
                  title={`${pt.label}: ${pt.completed} ok, ${pt.failed} failed`}
                  className="flex-1 h-full flex flex-col justify-end"
                >
                  <div style={{ height: `${hPct}%` }} className="w-full rounded-t-sm overflow-hidden flex flex-col">
                    {pt.failed > 0 && <div style={{ height: `${failPct}%` }} className="bg-rose-500 w-full" />}
                    <div className={`flex-1 w-full ${total === 0 ? 'bg-[#EFE9E2]' : 'bg-emerald-600'}`} />
                  </div>
                </div>
              );
            })}
          </div>
          <div className="flex justify-between mt-2 text-[10px] font-mono text-[#8B7D8E]">
            <span>{trend[0]?.label ?? ''}</span>
            <span>{trend[trend.length - 1]?.label ?? ''}</span>
          </div>
        </div>

        <div className="p-5 rounded-2xl bg-white border border-[#e5ddd5] space-y-4">
          <div className="flex items-center gap-2">
            <Layers size={16} className="text-[#8F3557]" />
            <h2 className="font-serif text-lg font-semibold text-[#3D2430]">By Source &amp; Model</h2>
          </div>
          <div className="space-y-2 text-xs">
            {Object.entries(data.by_source).length === 0 ? (
              <p className="text-[#7A6B7D]">No image requests in this window.</p>
            ) : (
              Object.entries(data.by_source).map(([src, stats]) => (
                <div key={src} className="flex items-center justify-between p-2 rounded-xl bg-[#FAF7F4] border border-[#e5ddd5]">
                  <span className="font-medium text-[#3D2430] uppercase text-[11px]">{src}</span>
                  <span className="font-mono text-[#5E4F61]">
                    {stats.completed}/{stats.requested} ok
                  </span>
                </div>
              ))
            )}
          </div>
          <div className="pt-2 border-t border-[#EFE9E2] space-y-1.5 text-xs">
            {Object.entries(data.by_model).map(([mdl, stats]) => (
              <div key={mdl} className="flex items-center justify-between">
                <span className="font-mono text-[11px] text-[#5E4F61] truncate">{mdl}</span>
                <span className="font-mono text-[11px] text-[#3D2430]">{stats.completed}/{stats.requested}</span>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Top Credit Consumers & Recent Events */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="p-5 rounded-2xl bg-white border border-[#e5ddd5]">
          <h2 className="font-serif text-lg font-semibold text-[#3D2430] mb-3">Top Image Credit Consumers</h2>
          {data.top_users.length === 0 ? (
            <p className="text-xs text-[#7A6B7D] py-6 text-center">No image credit charges in this window.</p>
          ) : (
            <div className="space-y-2">
              {data.top_users.map((u) => (
                <div key={u.email} className="flex items-center justify-between p-2.5 rounded-xl bg-[#FAF7F4] border border-[#e5ddd5] text-xs">
                  <span className="text-[#3D2430] font-medium truncate">{u.email}</span>
                  <span className="font-mono text-[#8F3557] shrink-0">
                    {u.credits_consumed} cr ({u.requests} req)
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="lg:col-span-2 p-5 rounded-2xl bg-white border border-[#e5ddd5]">
          <h2 className="font-serif text-lg font-semibold text-[#3D2430] mb-3">Recent Image Generation Requests</h2>
          {data.recent_events.length === 0 ? (
            <p className="text-xs text-[#7A6B7D] py-8 text-center">No image generation events logged yet.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-[#e5ddd5] text-[#7A6B7D] font-mono text-[11px]">
                    <th className="pb-2">User / Source</th>
                    <th className="pb-2">Model</th>
                    <th className="pb-2">Status</th>
                    <th className="pb-2">Latency</th>
                    <th className="pb-2">Time</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#EFE9E2]">
                  {data.recent_events.map((ev) => (
                    <tr key={ev.id} className="hover:bg-[#FAF7F4]">
                      <td className="py-2.5">
                        <div className="font-medium text-[#3D2430]">{ev.user_email}</div>
                        <div className="text-[10px] font-mono text-[#7A6B7D]">
                          {ev.source} · {ev.aspect_ratio} · {ev.credits_charged} cr
                        </div>
                      </td>
                      <td className="py-2.5 font-mono text-[#5E4F61]">{ev.model_used || ev.model_requested}</td>
                      <td className="py-2.5">
                        {ev.status === 'completed' ? (
                          <span className="inline-flex items-center gap-1 text-emerald-700 font-medium">
                            <CheckCircle2 size={12} /> completed
                          </span>
                        ) : (
                          <span className="inline-flex items-center gap-1 text-rose-600 font-medium" title={ev.error_message || ''}>
                            <XCircle size={12} /> {ev.status}
                          </span>
                        )}
                      </td>
                      <td className="py-2.5 font-mono text-[#5E4F61]">
                        {ev.latency_ms != null ? `${(ev.latency_ms / 1000).toFixed(1)}s` : '—'}
                      </td>
                      <td className="py-2.5 font-mono text-[#8B7D8E]">
                        {new Date(ev.created_at).toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit' })}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
