'use client';

import React, { useCallback, useEffect, useMemo, useState } from 'react';
import Link from 'next/link';
import {
  Users,
  Image as ImageIcon,
  Sparkles,
  BookOpen,
  Activity,
  Server,
  CheckCircle2,
  AlertTriangle,
  XCircle,
  Clock,
  ArrowUpRight,
  ShieldCheck,
  RefreshCw,
  Cpu,
  Mail,
  Wallet,
  MessageSquare,
  Plus,
  Send,
  ShieldAlert,
  CalendarClock,
  TrendingUp,
  HardDrive,
  Gauge,
  Radio,
  Crown,
  Coins,
} from 'lucide-react';
import { adminFetch } from '../../lib/admin-client';

type TimeWindow = '24h' | '7d' | '30d';

interface DashboardAlert {
  id: string;
  severity: 'critical' | 'warning' | 'info';
  title: string;
  detail: string;
  href: string;
  action_label: string;
}

interface TrendPoint {
  key: string;
  label: string;
  signups: number;
  messages: number;
  revenue_minor: number;
  ai_failovers: number;
}

interface DashboardData {
  users_total: number;
  users_active: number;
  users_pending: number;
  users_deactivated: number;
  memberships: Record<string, number>;
  moments_total: number;
  moments_published: number;
  moments_archived: number;
  releases_total: number;
  releases_scheduled: number;
  releases_published: number;
  knowledge_total_sources: number;
  knowledge_variants: number;
  knowledge_drafts: number;
  knowledge_published: number;
  jobs_pending_reminders: number;
  jobs_failed_reminders: number;
  services: Array<{
    name: string;
    status: 'healthy' | 'degraded' | 'unavailable' | 'disabled' | 'not_configured';
    details: string;
    latency_ms?: number;
  }>;
  recent_activity: Array<{
    id: string;
    admin_email: string;
    role: string;
    action: string;
    resource_type: string;
    created_at: string;
  }>;
  signups_today?: number;
  signups_7d?: number;
  active_users_24h?: number;
  messages_today?: number;
  user_messages_today?: number;
  generations_today?: number;
  revenue_total_minor?: number;
  revenue_today_minor?: number;
  revenue_7d_minor?: number;
  revenue_30d_minor?: number;
  payments_succeeded?: number;
  payments_failed?: number;
  high_risk_users?: number;
  frozen_bonus_users?: number;
  discover_posts_published?: number;
  wau_7d?: number;
  mau_30d?: number;
  email_verification_rate?: number;
  credits_in_circulation?: number;
  credits_burned_7d?: number;
  moments_unlocks_total?: number;
  moments_favorites_total?: number;
  generations_completed_24h?: number;
  generations_failed_24h?: number;
  emails_pending?: number;
  failed_admin_logins_24h?: number;
  rate_limit_events_24h?: number;
  window?: TimeWindow;
  payment_mode?: string;
  alerts?: DashboardAlert[];
  ai_summary?: {
    next_up?: {
      provider?: string;
      label?: string;
      model?: string;
    } | null;
    routing_mode?: string;
    healthy_keys?: number;
    total_keys?: number;
    cooldown_keys?: number;
    low_quota_keys?: number;
    calls_window?: number;
    failovers_window?: number;
    p95_latency_ms?: number | null;
    openai_balance_usd?: number | null;
  };
  email_auth_summary?: {
    verified_users?: number;
    unverified_users?: number;
    emails_sent_24h?: number;
    emails_failed_24h?: number;
    otp_verified_24h?: number;
    otp_failed_24h?: number;
    smtp_configured?: boolean;
    smtp_host?: string;
  };
  trends?: TrendPoint[];
  live_feeds?: {
    ai_events?: Array<{
      id: string;
      provider: string;
      account_label: string;
      model: string;
      outcome: string;
      is_failover: boolean;
      status_code?: number | null;
      error_message?: string;
      created_at: string;
    }>;
    security_events?: Array<{
      id: string;
      event_type: string;
      severity: string;
      user_id?: string | null;
      created_at: string;
    }>;
    recent_payments?: Array<{
      id: string;
      user_email: string;
      provider: string;
      order_kind: string;
      amount_minor: number;
      currency: string;
      status: string;
      created_at: string;
    }>;
  };
  online_now?: number;
  active_streams?: number;
  vip_subscribers?: number;
  credits_sold_total?: number;
  infra_health?: {
    hostname?: string;
    os?: string;
    cpu_cores?: number;
    load_1m?: number;
    cpu_percent?: number;
    ram_used_gb?: number;
    ram_total_gb?: number;
    ram_percent?: number;
    process_rss_mb?: number;
    disk_used_gb?: number;
    disk_total_gb?: number;
    disk_free_gb?: number;
    disk_percent?: number;
    uptime_human?: string;
  };
  image_summary?: {
    mode?: string;
    model?: string;
    relax_mode?: boolean;
    requested_24h?: number;
    completed_24h?: number;
    failed_24h?: number;
    credits_24h?: number;
    credits_total?: number;
    queue?: {
      max_slots?: number;
      in_flight_total?: number;
      waiting_chat?: number;
    };
  };
  ai_conversation_health?: {
    total_generations?: number;
    failed_generations?: number;
    unexpected_refusals?: number;
    unexpected_refusal_rate?: number;
    provider_refusals?: number;
    provider_refusal_rate?: number;
    open_high_severity_issues?: number;
    open_issues_total?: number;
    resolved_issues_total?: number;
    repeated_fallbacks?: number;
    memory_failures?: number;
  };
  api_monitor?: {
    total_requests_24h?: number;
    errors_24h?: number;
    errors_5xx_24h?: number;
    errors_4xx_24h?: number;
    scanner_probes_24h?: number;
    reliability_score?: number;
    recent_errors?: Array<{
      method: string;
      path: string;
      route: string;
      status: number;
      duration_ms: number;
      created_at: string;
    }>;
  };
}

function MiniBarChart({
  title,
  valueLabel,
  points,
  getValue,
  barClass,
  formatTooltip,
}: {
  title: string;
  valueLabel: string;
  points: TrendPoint[];
  getValue: (p: TrendPoint) => number;
  barClass: string;
  formatTooltip: (p: TrendPoint, v: number) => string;
}) {
  const max = Math.max(1, ...points.map(getValue));
  return (
    <div className="p-4 rounded-2xl bg-white border border-[#e5ddd5] shadow-xs">
      <div className="flex items-center justify-between mb-3">
        <span className="text-[11px] font-semibold uppercase tracking-wider text-[#7A6B7D]">{title}</span>
        <span className="text-xs font-mono font-semibold text-[#3D2430]">{valueLabel}</span>
      </div>
      <div className="h-20 flex items-end gap-1">
        {points.map((pt) => {
          const v = getValue(pt);
          const pct = Math.max(4, Math.round((v / max) * 100));
          return (
            <div
              key={pt.key}
              title={formatTooltip(pt, v)}
              className="flex-1 h-full flex items-end group"
            >
              <div
                style={{ height: `${v === 0 ? 4 : pct}%` }}
                className={`w-full rounded-t-sm transition-all ${v === 0 ? 'bg-[#EFE9E2]' : barClass} group-hover:opacity-80`}
              />
            </div>
          );
        })}
      </div>
      <div className="flex justify-between mt-1.5 text-[10px] font-mono text-[#8B7D8E]">
        <span>{points[0]?.label ?? ''}</span>
        <span>{points[points.length - 1]?.label ?? ''}</span>
      </div>
    </div>
  );
}

export default function AdminDashboardPage() {
  const [data, setData] = useState<DashboardData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [timeWindow, setTimeWindow] = useState<TimeWindow>('7d');
  const [autoRefreshSec, setAutoRefreshSec] = useState<number>(0);
  const [lastSyncedAt, setLastSyncedAt] = useState<Date | null>(null);
  const [feedTab, setFeedTab] = useState<'admin' | 'ai' | 'security' | 'payments'>('admin');

  const fetchDashboard = useCallback(
    (win: TimeWindow = timeWindow) => {
      setLoading(true);
      setError(null);
      adminFetch<DashboardData>(`/dashboard?window=${win}`)
        .then((res) => {
          setData(res);
          setLastSyncedAt(new Date());
          setLoading(false);
        })
        .catch((err) => {
          setError(err.message || 'Failed to load dashboard metrics.');
          setLoading(false);
        });
    },
    [timeWindow]
  );

  useEffect(() => {
    fetchDashboard(timeWindow);
  }, [fetchDashboard, timeWindow]);

  useEffect(() => {
    if (!autoRefreshSec) return;
    const id = setInterval(() => fetchDashboard(timeWindow), autoRefreshSec * 1000);
    return () => clearInterval(id);
  }, [autoRefreshSec, fetchDashboard, timeWindow]);

  const trendTotals = useMemo(() => {
    const pts = data?.trends ?? [];
    return {
      signups: pts.reduce((a, b) => a + b.signups, 0),
      messages: pts.reduce((a, b) => a + b.messages, 0),
      revenue_minor: pts.reduce((a, b) => a + b.revenue_minor, 0),
      ai_failovers: pts.reduce((a, b) => a + b.ai_failovers, 0),
    };
  }, [data?.trends]);

  if (loading && !data) {
    return (
      <div className="flex flex-col items-center justify-center min-h-[50vh] text-[#5E4F61]">
        <RefreshCw className="animate-spin mb-3 text-[#8F3557]" size={28} />
        <p className="text-sm">Loading real-time Control Tower telemetry…</p>
      </div>
    );
  }

  if (error) {
    return (
      <div className="p-6 rounded-2xl bg-rose-50 border border-rose-200 text-rose-800">
        <h3 className="font-semibold text-lg mb-2">Dashboard Error</h3>
        <p className="text-sm mb-4">{error}</p>
        <button
          onClick={() => fetchDashboard(timeWindow)}
          className="px-4 py-2 rounded-xl bg-[#8F3557] text-white hover:bg-[#7A2A49] text-xs font-medium"
        >
          Retry Telemetry Probe
        </button>
      </div>
    );
  }

  if (!data) return null;

  const alerts = data.alerts ?? [];
  const ai = data.ai_summary ?? {};
  const emailAuth = data.email_auth_summary ?? {};
  const trends = data.trends ?? [];
  const feeds = data.live_feeds ?? {};
  const infra = data.infra_health ?? {};
  const apiMon = data.api_monitor ?? {};
  const imgSum = data.image_summary ?? {};
  const aiHealth = data.ai_conversation_health ?? {};

  return (
    <div className="space-y-6">
      {/* Top Command Header */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div>
          <h1 className="font-serif text-3xl font-semibold text-[#3D2430]">Command Center</h1>
          <p className="text-xs text-[#5E4F61] mt-1">
            Unified telemetry across AI routing, email &amp; OTP, payments, user safety, and content operations
            {lastSyncedAt && (
              <span className="ml-2 font-mono text-[#8B7D8E]">
                · Synced {lastSyncedAt.toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit', second: '2-digit' })}
              </span>
            )}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="inline-flex rounded-xl bg-white border border-[#e5ddd5] p-0.5">
            {(['24h', '7d', '30d'] as TimeWindow[]).map((w) => (
              <button
                key={w}
                onClick={() => setTimeWindow(w)}
                className={`px-2.5 py-1 rounded-lg text-xs font-medium transition-colors ${
                  timeWindow === w
                    ? 'bg-[#8F3557] text-white'
                    : 'text-[#5E4F61] hover:text-[#3D2430]'
                }`}
              >
                {w}
              </button>
            ))}
          </div>

          <select
            aria-label="Auto refresh interval"
            value={autoRefreshSec}
            onChange={(e) => setAutoRefreshSec(Number(e.target.value))}
            className="px-2.5 py-1.5 rounded-xl bg-white border border-[#e5ddd5] text-xs text-[#5E4F61] focus:outline-none"
          >
            <option value={0}>Auto: Off</option>
            <option value={30}>Auto: 30s</option>
            <option value={60}>Auto: 60s</option>
          </select>

          <button
            onClick={() => fetchDashboard(timeWindow)}
            disabled={loading}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-white border border-[#e5ddd5] hover:border-[#8F3557]/40 text-xs font-medium text-[#3D2430] transition-colors"
          >
            <RefreshCw size={13} className={loading ? 'animate-spin text-[#8F3557]' : 'text-[#8F3557]'} />
            <span>Refresh</span>
          </button>
        </div>
      </div>

      {/* Quick Actions Launchpad */}
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-[11px] font-semibold uppercase tracking-wider text-[#8B7D8E] mr-1">Quick Actions:</span>
        <Link
          href="/admin/ai-providers"
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-white border border-[#e5ddd5] hover:border-[#8F3557]/40 text-xs font-medium text-[#3D2430]"
        >
          <Plus size={13} className="text-[#8F3557]" /> Add AI Key
        </Link>
        <Link
          href="/admin/email"
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-white border border-[#e5ddd5] hover:border-[#8F3557]/40 text-xs font-medium text-[#3D2430]"
        >
          <Send size={13} className="text-[#8F3557]" /> Test SMTP
        </Link>
        <Link
          href="/admin/users"
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-white border border-[#e5ddd5] hover:border-[#8F3557]/40 text-xs font-medium text-[#3D2430]"
        >
          <ShieldAlert size={13} className="text-amber-600" /> High-Risk Users ({data.high_risk_users ?? 0})
        </Link>
        <Link
          href="/admin/discover"
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-white border border-[#e5ddd5] hover:border-[#8F3557]/40 text-xs font-medium text-[#3D2430]"
        >
          <CalendarClock size={13} className="text-purple-700" /> Discover Schedule
        </Link>
        <Link
          href="/admin/jobs"
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-white border border-[#e5ddd5] hover:border-[#8F3557]/40 text-xs font-medium text-[#3D2430]"
        >
          <Activity size={13} className="text-cyan-700" /> Jobs ({data.jobs_failed_reminders} failed)
        </Link>
      </div>

      {/* P0: System Alerts & Triage Banner */}
      {alerts.length === 0 ? (
        <div className="px-4 py-3 rounded-2xl bg-emerald-50 border border-emerald-200 flex items-center justify-between gap-3">
          <div className="flex items-center gap-2.5 text-emerald-800">
            <CheckCircle2 size={18} className="text-emerald-600 shrink-0" />
            <span className="text-xs font-semibold">All systems operational</span>
            <span className="text-xs text-emerald-700">· No active AI cooldowns, email failures, payment errors, or failed jobs.</span>
          </div>
        </div>
      ) : (
        <div className="space-y-2">
          {alerts.map((al) => {
            const isCrit = al.severity === 'critical';
            return (
              <div
                key={al.id}
                className={`px-4 py-3 rounded-2xl border flex flex-col sm:flex-row sm:items-center justify-between gap-3 ${
                  isCrit
                    ? 'bg-rose-50 border-rose-200 text-rose-900'
                    : 'bg-amber-50 border-amber-200 text-amber-900'
                }`}
              >
                <div className="flex items-start sm:items-center gap-2.5">
                  <AlertTriangle
                    size={17}
                    className={`mt-0.5 sm:mt-0 shrink-0 ${isCrit ? 'text-rose-600' : 'text-amber-600'}`}
                  />
                  <div>
                    <p className="text-xs font-semibold">{al.title}</p>
                    <p className="text-[11px] opacity-85">{al.detail}</p>
                  </div>
                </div>
                <Link
                  href={al.href}
                  className={`self-start sm:self-auto shrink-0 px-3 py-1 rounded-xl text-xs font-medium border transition-colors ${
                    isCrit
                      ? 'bg-rose-600 text-white border-rose-600 hover:bg-rose-700'
                      : 'bg-white text-amber-900 border-amber-300 hover:bg-amber-100'
                  }`}
                >
                  {al.action_label} →
                </Link>
              </div>
            );
          })}
        </div>
      )}

      {/* Hero Monetization & Live Pulse Strip */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <div className="p-5 rounded-2xl bg-gradient-to-br from-[#8F3557] to-[#6B2340] text-white shadow-xs">
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-semibold uppercase tracking-wider text-white/80">Total Revenue</span>
            <Wallet size={17} className="text-[#F5D6A3]" />
          </div>
          <div className="text-3xl font-serif font-bold mt-2">
            ₹{Math.round((data.revenue_total_minor ?? 0) / 100).toLocaleString('en-IN')}
          </div>
          <p className="text-[11px] text-white/80 mt-1">
            Today: ₹{Math.round((data.revenue_today_minor ?? 0) / 100).toLocaleString('en-IN')} · 30d: ₹{Math.round((data.revenue_30d_minor ?? 0) / 100).toLocaleString('en-IN')}
          </p>
        </div>

        <div className="p-5 rounded-2xl bg-gradient-to-br from-[#B88946] to-[#8C652D] text-white shadow-xs">
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-semibold uppercase tracking-wider text-white/85">Credits Sold</span>
            <Coins size={17} className="text-white/90" />
          </div>
          <div className="text-3xl font-serif font-bold mt-2">
            {(data.credits_sold_total ?? 0).toLocaleString('en-IN')}
          </div>
          <p className="text-[11px] text-white/85 mt-1">
            {data.credits_in_circulation ?? 0} circulating · {data.credits_burned_7d ?? 0} burned (7d)
          </p>
        </div>

        <div className="p-5 rounded-2xl bg-white border border-[#D5AE78]/60 shadow-xs">
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-semibold uppercase tracking-wider text-[#7A6B7D]">Paid VIP Subscribers</span>
            <div className="p-1.5 rounded-lg bg-[#D5AE78]/20 text-[#7A541C]">
              <Crown size={16} />
            </div>
          </div>
          <div className="text-3xl font-serif font-bold text-[#3D2430] mt-2">
            {data.vip_subscribers ?? 0}
          </div>
          <p className="text-[11px] text-[#5E4F61] mt-1">
            {data.memberships?.['Premium Plus'] ?? 0} Premium Plus · {data.memberships?.['Premium'] ?? 0} Premium
          </p>
        </div>

        <div className="p-5 rounded-2xl bg-white border border-emerald-200 shadow-xs">
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-semibold uppercase tracking-wider text-[#7A6B7D]">Online Now (10m)</span>
            <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200 text-[10px] font-bold">
              <Radio size={11} className="animate-pulse" /> LIVE
            </span>
          </div>
          <div className="text-3xl font-serif font-bold text-[#3D2430] mt-2">
            {data.online_now ?? 0}
          </div>
          <p className="text-[11px] text-[#5E4F61] mt-1">
            {data.active_streams ?? 0} active generation(s) · {data.moments_unlocks_total ?? 0} unlocks total
          </p>
        </div>
      </div>

      {/* P0: Control Tower 4-Card Strip (AI, Auth/Email, Revenue, Engagement) */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        {/* AI Engine & Failover */}
        <div className="p-5 rounded-2xl bg-white border border-[#e5ddd5] flex flex-col justify-between">
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-semibold uppercase tracking-wider text-[#7A6B7D]">AI Engine &amp; Routing</span>
            <div className="p-2 rounded-xl bg-[#8F3557]/10 text-[#8F3557]">
              <Cpu size={17} />
            </div>
          </div>
          <div className="my-3">
            <div className="text-lg font-serif font-bold text-[#3D2430] truncate">
              {ai.next_up ? `${ai.next_up.provider} · ${ai.next_up.label}` : 'No healthy key'}
            </div>
            <p className="text-[11px] font-mono text-[#5E4F61] truncate mt-0.5">
              {ai.next_up?.model ?? '—'} · {ai.routing_mode === 'strict_sequence' ? 'Strict' : 'Smart RR'}
            </p>
            <div className="mt-2 flex flex-wrap gap-1.5 text-[11px]">
              <span className="px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200 font-medium">
                {ai.healthy_keys ?? 0}/{ai.total_keys ?? 0} healthy
              </span>
              {(ai.failovers_window ?? 0) > 0 && (
                <span className="px-2 py-0.5 rounded-full bg-amber-50 text-amber-800 border border-amber-200 font-medium">
                  {ai.failovers_window} failovers ({timeWindow})
                </span>
              )}
              {ai.p95_latency_ms != null && (
                <span className="px-2 py-0.5 rounded-full bg-[#F8F5F1] text-[#5E4F61] border border-[#e5ddd5] font-mono">
                  P95 {ai.p95_latency_ms}ms
                </span>
              )}
              {ai.openai_balance_usd != null && (
                <span className="px-2 py-0.5 rounded-full bg-[#D5AE78]/20 text-[#7A541C] border border-[#D5AE78]/40 font-mono">
                  OpenAI ${ai.openai_balance_usd.toFixed(2)}
                </span>
              )}
            </div>
          </div>
          <Link href="/admin/ai-providers" className="text-xs font-medium text-[#8F3557] hover:underline flex items-center gap-1">
            <span>AI Control Tower</span>
            <ArrowUpRight size={12} />
          </Link>
        </div>

        {/* Auth & Email Delivery */}
        <div className="p-5 rounded-2xl bg-white border border-[#e5ddd5] flex flex-col justify-between">
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-semibold uppercase tracking-wider text-[#7A6B7D]">Auth &amp; Email (24h)</span>
            <div className="p-2 rounded-xl bg-cyan-50 text-cyan-700">
              <Mail size={17} />
            </div>
          </div>
          <div className="my-3">
            <div className="text-2xl font-serif font-bold text-[#3D2430]">
              {data.email_verification_rate ?? 0}% verified
            </div>
            <p className="text-xs text-[#5E4F61] mt-1">
              {emailAuth.verified_users ?? 0} verified · {emailAuth.unverified_users ?? 0} unverified
            </p>
            <p className="text-[11px] text-[#5E4F61] mt-1">
              Mail: <span className="text-emerald-700 font-semibold">{emailAuth.emails_sent_24h ?? 0} sent</span> ·{' '}
              <span className={(emailAuth.emails_failed_24h ?? 0) > 0 ? 'text-rose-600 font-semibold' : ''}>
                {emailAuth.emails_failed_24h ?? 0} failed
              </span>{' '}
              · OTP {emailAuth.otp_verified_24h ?? 0} ok
            </p>
          </div>
          <div className="flex items-center justify-between text-xs">
            <Link href="/admin/authentication" className="font-medium text-[#8F3557] hover:underline flex items-center gap-1">
              <span>Auth &amp; OTP</span>
              <ArrowUpRight size={12} />
            </Link>
            <Link href="/admin/email" className="font-medium text-[#5E4F61] hover:text-[#3D2430]">
              SMTP ({emailAuth.smtp_configured ? 'Ready' : 'Setup'})
            </Link>
          </div>
        </div>

        {/* Revenue & Credits Economy */}
        <div className="p-5 rounded-2xl bg-white border border-[#e5ddd5] flex flex-col justify-between">
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-semibold uppercase tracking-wider text-[#7A6B7D]">Revenue &amp; Credits</span>
            <div className="p-2 rounded-xl bg-[#D5AE78]/20 text-[#7A541C]">
              <Wallet size={17} />
            </div>
          </div>
          <div className="my-3">
            <div className="text-2xl font-serif font-bold text-[#3D2430]">
              ₹{Math.round((data.revenue_total_minor ?? 0) / 100).toLocaleString('en-IN')}
            </div>
            <p className="text-xs text-[#5E4F61] mt-1">
              30d: ₹{Math.round((data.revenue_30d_minor ?? 0) / 100).toLocaleString('en-IN')} ·{' '}
              <span className="text-emerald-700 font-semibold">{data.payments_succeeded ?? 0} paid</span> ·{' '}
              <span className={(data.payments_failed ?? 0) > 0 ? 'text-rose-600 font-semibold' : ''}>
                {data.payments_failed ?? 0} failed
              </span>
            </p>
            <p className="text-[11px] text-[#5E4F61] mt-1">
              {data.credits_in_circulation ?? 0} credits circulating · {data.credits_burned_7d ?? 0} burned (7d)
            </p>
          </div>
          <Link href="/admin/payments" className="text-xs font-medium text-[#8F3557] hover:underline flex items-center gap-1">
            <span>Payments &amp; Ledger</span>
            <ArrowUpRight size={12} />
          </Link>
        </div>

        {/* Engagement & Retention */}
        <div className="p-5 rounded-2xl bg-white border border-[#e5ddd5] flex flex-col justify-between">
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-semibold uppercase tracking-wider text-[#7A6B7D]">DAU / WAU / MAU</span>
            <div className="p-2 rounded-xl bg-purple-50 text-purple-700">
              <MessageSquare size={17} />
            </div>
          </div>
          <div className="my-3">
            <div className="text-2xl font-serif font-bold text-[#3D2430]">
              {data.active_users_24h ?? 0} / {data.wau_7d ?? 0} / {data.mau_30d ?? 0}
            </div>
            <p className="text-xs text-[#5E4F61] mt-1">
              +{data.signups_today ?? 0} signups today · +{data.signups_7d ?? 0} (7d)
            </p>
            <p className="text-[11px] text-[#5E4F61] mt-1">
              {data.user_messages_today ?? 0} user msgs ·{' '}
              <Link href="/admin/image-monitor" className="text-[#8F3557] hover:underline font-medium">
                {imgSum.completed_24h ?? 0}/{imgSum.requested_24h ?? 0} img ok ({imgSum.credits_24h ?? 0} cr · {imgSum.queue?.in_flight_total ?? 0}/{imgSum.queue?.max_slots ?? 4} slots)
              </Link>
            </p>
          </div>
          <Link href="/admin/analytics" className="text-xs font-medium text-[#8F3557] hover:underline flex items-center gap-1">
            <span>Analytics &amp; Outbox</span>
            <ArrowUpRight size={12} />
          </Link>
        </div>
      </div>

      {/* AI Conversation Health */}
      <div className="p-5 rounded-2xl bg-white border border-[#e5ddd5] space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <ShieldCheck size={17} className="text-[#8F3557]" />
            <h2 className="font-serif text-lg font-semibold text-[#3D2430]">AI Conversation Health</h2>
          </div>
          <Link href="/admin/ai-inspector?tab=issues" className="text-xs font-medium text-[#8F3557] hover:underline">
            Open Response Issues &amp; Refusal Monitor →
          </Link>
        </div>
        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3 text-xs">
          <Link href="/admin/ai-inspector" className="p-3 rounded-xl bg-[#FAF7F4] border border-[#e5ddd5] hover:border-[#8F3557]/40">
            <span className="text-[10px] uppercase text-[#7A6B7D] font-semibold">Total Generations</span>
            <div className="text-xl font-serif font-bold text-[#3D2430] mt-1">{aiHealth.total_generations ?? 0}</div>
            <p className="text-[11px] text-[#5E4F61]">{aiHealth.failed_generations ?? 0} failed</p>
          </Link>
          <Link href="/admin/ai-inspector?tab=issues&category=unexpected_refusal" className="p-3 rounded-xl bg-[#FAF7F4] border border-[#e5ddd5] hover:border-[#8F3557]/40">
            <span className="text-[10px] uppercase text-[#7A6B7D] font-semibold">Unexpected Refusals</span>
            <div className="text-xl font-serif font-bold text-[#3D2430] mt-1">{aiHealth.unexpected_refusals ?? 0}</div>
            <p className="text-[11px] text-[#5E4F61]">{aiHealth.unexpected_refusal_rate ?? 0}% rate</p>
          </Link>
          <Link href="/admin/ai-inspector?tab=issues&category=provider_refusal" className="p-3 rounded-xl bg-[#FAF7F4] border border-[#e5ddd5] hover:border-[#8F3557]/40">
            <span className="text-[10px] uppercase text-[#7A6B7D] font-semibold">Provider Refusals</span>
            <div className="text-xl font-serif font-bold text-[#3D2430] mt-1">{aiHealth.provider_refusals ?? 0}</div>
            <p className="text-[11px] text-[#5E4F61]">{aiHealth.provider_refusal_rate ?? 0}% rate</p>
          </Link>
          <Link href="/admin/ai-inspector?tab=issues&severity=high" className="p-3 rounded-xl bg-[#FAF7F4] border border-[#e5ddd5] hover:border-[#8F3557]/40">
            <span className="text-[10px] uppercase text-[#7A6B7D] font-semibold">Open High-Severity</span>
            <div className={`text-xl font-serif font-bold mt-1 ${(aiHealth.open_high_severity_issues ?? 0) > 0 ? 'text-rose-600' : 'text-[#3D2430]'}`}>
              {aiHealth.open_high_severity_issues ?? 0}
            </div>
            <p className="text-[11px] text-[#5E4F61]">{aiHealth.open_issues_total ?? 0} open total</p>
          </Link>
          <Link href="/admin/ai-inspector?tab=issues&category=repeated_fallback" className="p-3 rounded-xl bg-[#FAF7F4] border border-[#e5ddd5] hover:border-[#8F3557]/40">
            <span className="text-[10px] uppercase text-[#7A6B7D] font-semibold">Repeated Fallbacks</span>
            <div className="text-xl font-serif font-bold text-[#3D2430] mt-1">{aiHealth.repeated_fallbacks ?? 0}</div>
            <p className="text-[11px] text-[#5E4F61]">{aiHealth.memory_failures ?? 0} memory issues</p>
          </Link>
          <Link href="/admin/ai-inspector?tab=issues&status=resolved" className="p-3 rounded-xl bg-[#FAF7F4] border border-[#e5ddd5] hover:border-[#8F3557]/40">
            <span className="text-[10px] uppercase text-[#7A6B7D] font-semibold">Issues Resolved</span>
            <div className="text-xl font-serif font-bold text-emerald-700 mt-1">{aiHealth.resolved_issues_total ?? 0}</div>
            <p className="text-[11px] text-[#5E4F61]">Audit-logged</p>
          </Link>
        </div>
      </div>

      {/* P1: Trend Charts */}
      {trends.length > 0 && (
        <div>
          <div className="flex items-center gap-2 mb-3">
            <TrendingUp size={16} className="text-[#8F3557]" />
            <h2 className="font-serif text-lg font-semibold text-[#3D2430]">
              Activity Trends ({timeWindow})
            </h2>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
            <MiniBarChart
              title="New Signups"
              valueLabel={`${trendTotals.signups} total`}
              points={trends}
              getValue={(p) => p.signups}
              barClass="bg-[#8F3557]"
              formatTooltip={(p, v) => `${p.label}: ${v} signup(s)`}
            />
            <MiniBarChart
              title="Chat Messages"
              valueLabel={`${trendTotals.messages} total`}
              points={trends}
              getValue={(p) => p.messages}
              barClass="bg-purple-600"
              formatTooltip={(p, v) => `${p.label}: ${v} message(s)`}
            />
            <MiniBarChart
              title="Revenue (₹)"
              valueLabel={`₹${Math.round(trendTotals.revenue_minor / 100).toLocaleString('en-IN')}`}
              points={trends}
              getValue={(p) => Math.round(p.revenue_minor / 100)}
              barClass="bg-emerald-600"
              formatTooltip={(p, v) => `${p.label}: ₹${v.toLocaleString('en-IN')}`}
            />
            <MiniBarChart
              title="AI Failovers & Errors"
              valueLabel={`${trendTotals.ai_failovers} events`}
              points={trends}
              getValue={(p) => p.ai_failovers}
              barClass="bg-amber-500"
              formatTooltip={(p, v) => `${p.label}: ${v} failover/error event(s)`}
            />
          </div>
        </div>
      )}

      {/* Catalog & Content Operations Strip */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="p-5 rounded-2xl bg-white border border-[#e5ddd5] flex flex-col justify-between">
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-semibold text-[#7A6B7D] uppercase tracking-wider">Registered Users</span>
            <div className="p-2 rounded-xl bg-[#8F3557]/10 text-[#8F3557]">
              <Users size={17} />
            </div>
          </div>
          <div className="my-3">
            <div className="text-3xl font-serif font-bold text-[#3D2430]">{data.users_total}</div>
            <p className="text-xs text-[#5E4F61] mt-1">
              <span className="text-emerald-700 font-semibold">{data.users_active} active</span> · {data.users_pending} pending · {data.users_deactivated} suspended
            </p>
          </div>
          <Link href="/admin/users" className="text-xs font-medium text-[#8F3557] hover:underline flex items-center gap-1">
            <span>Manage user accounts</span>
            <ArrowUpRight size={12} />
          </Link>
        </div>

        <div className="p-5 rounded-2xl bg-white border border-[#e5ddd5] flex flex-col justify-between">
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-semibold text-[#7A6B7D] uppercase tracking-wider">Moments Media</span>
            <div className="p-2 rounded-xl bg-[#D5AE78]/20 text-[#7A541C]">
              <ImageIcon size={17} />
            </div>
          </div>
          <div className="my-3">
            <div className="text-3xl font-serif font-bold text-[#3D2430]">{data.moments_total}</div>
            <p className="text-xs text-[#5E4F61] mt-1">
              <span className="text-[#7A541C] font-semibold">{data.moments_published} published</span> · {data.moments_archived} archived
            </p>
          </div>
          <Link href="/admin/moments" className="text-xs font-medium text-[#8F3557] hover:underline flex items-center gap-1">
            <span>Media catalog</span>
            <ArrowUpRight size={12} />
          </Link>
        </div>

        <div className="p-5 rounded-2xl bg-white border border-[#e5ddd5] flex flex-col justify-between">
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-semibold text-[#7A6B7D] uppercase tracking-wider">Discover Releases</span>
            <div className="p-2 rounded-xl bg-purple-50 text-purple-700">
              <Sparkles size={17} />
            </div>
          </div>
          <div className="my-3">
            <div className="text-3xl font-serif font-bold text-[#3D2430]">{data.releases_total}</div>
            <p className="text-xs text-[#5E4F61] mt-1">
              <span className="text-purple-700 font-semibold">{data.releases_scheduled} scheduled</span> · {data.releases_published} published
            </p>
          </div>
          <Link href="/admin/discover" className="text-xs font-medium text-[#8F3557] hover:underline flex items-center gap-1">
            <span>Release schedule</span>
            <ArrowUpRight size={12} />
          </Link>
        </div>

        <div className="p-5 rounded-2xl bg-white border border-[#e5ddd5] flex flex-col justify-between">
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-semibold text-[#7A6B7D] uppercase tracking-wider">Knowledge Library</span>
            <div className="p-2 rounded-xl bg-cyan-50 text-cyan-700">
              <BookOpen size={17} />
            </div>
          </div>
          <div className="my-3">
            <div className="text-3xl font-serif font-bold text-[#3D2430]">
              {data.knowledge_published} Published
            </div>
            <p className="text-xs text-[#5E4F61] mt-1">
              {data.knowledge_total_sources} pilot · {data.knowledge_variants} variants · {data.knowledge_drafts} drafts
            </p>
          </div>
          <Link href="/admin/knowledge" className="text-xs font-medium text-[#8F3557] hover:underline flex items-center gap-1">
            <span>Editorial review &amp; approval</span>
            <ArrowUpRight size={12} />
          </Link>
        </div>
      </div>

      {/* Server Infrastructure & DevOps Health */}
      <div className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Gauge size={17} className="text-[#8F3557]" />
            <h2 className="font-serif text-lg font-semibold text-[#3D2430]">Server Infrastructure &amp; DevOps Health</h2>
            {infra.hostname && (
              <span className="px-2 py-0.5 rounded-lg bg-white border border-[#e5ddd5] text-[11px] font-mono text-[#5E4F61]">
                Host: {infra.hostname}
              </span>
            )}
          </div>
          <Link href="/admin/health" className="text-xs font-medium text-[#8F3557] hover:underline">
            Full Telemetry Console →
          </Link>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
          <div className="p-4 rounded-2xl bg-white border border-[#e5ddd5]">
            <div className="flex items-center justify-between text-xs">
              <span className="text-[#7A6B7D] font-medium">CPU Core Load</span>
              <span className="font-mono text-[11px] text-[#5E4F61]">{infra.cpu_cores ?? 1} Cores</span>
            </div>
            <div className="text-2xl font-serif font-bold text-[#3D2430] mt-2">{infra.cpu_percent ?? 0}%</div>
            <div className="h-1.5 rounded-full bg-[#EFE9E2] mt-2 overflow-hidden">
              <div className="h-full bg-[#8F3557] rounded-full" style={{ width: `${Math.min(100, infra.cpu_percent ?? 0)}%` }} />
            </div>
            <p className="text-[11px] text-[#5E4F61] mt-2 font-mono">Load (1m): {infra.load_1m ?? 0}</p>
          </div>

          <div className="p-4 rounded-2xl bg-white border border-[#e5ddd5]">
            <div className="flex items-center justify-between text-xs">
              <span className="text-[#7A6B7D] font-medium">Host Memory (RAM)</span>
              <span className="font-mono text-[11px] text-emerald-700">{infra.ram_percent ?? 0}% Used</span>
            </div>
            <div className="text-2xl font-serif font-bold text-[#3D2430] mt-2">
              {infra.ram_used_gb ?? 0} <span className="text-sm font-normal text-[#7A6B7D]">/ {infra.ram_total_gb ?? 0} GB</span>
            </div>
            <div className="h-1.5 rounded-full bg-[#EFE9E2] mt-2 overflow-hidden">
              <div className="h-full bg-emerald-600 rounded-full" style={{ width: `${Math.min(100, infra.ram_percent ?? 0)}%` }} />
            </div>
            <p className="text-[11px] text-[#5E4F61] mt-2 font-mono">API Process RSS: {infra.process_rss_mb ?? 0} MB</p>
          </div>

          <div className="p-4 rounded-2xl bg-white border border-[#e5ddd5]">
            <div className="flex items-center justify-between text-xs">
              <span className="text-[#7A6B7D] font-medium">Root Storage (/)</span>
              <span className={`font-mono text-[11px] ${(infra.disk_percent ?? 0) >= 85 ? 'text-rose-600 font-semibold' : 'text-purple-700'}`}>
                {infra.disk_percent ?? 0}% Used
              </span>
            </div>
            <div className="text-2xl font-serif font-bold text-[#3D2430] mt-2">
              {infra.disk_used_gb ?? 0} <span className="text-sm font-normal text-[#7A6B7D]">/ {infra.disk_total_gb ?? 0} GB</span>
            </div>
            <div className="h-1.5 rounded-full bg-[#EFE9E2] mt-2 overflow-hidden">
              <div
                className={`h-full rounded-full ${(infra.disk_percent ?? 0) >= 85 ? 'bg-rose-600' : 'bg-purple-600'}`}
                style={{ width: `${Math.min(100, infra.disk_percent ?? 0)}%` }}
              />
            </div>
            <p className="text-[11px] text-[#5E4F61] mt-2 font-mono">{infra.disk_free_gb ?? 0} GB Free</p>
          </div>

          <div className="p-4 rounded-2xl bg-white border border-[#e5ddd5]">
            <div className="flex items-center justify-between text-xs">
              <span className="text-[#7A6B7D] font-medium">API Process Uptime</span>
              <span className="px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200 text-[10px] font-semibold">ONLINE</span>
            </div>
            <div className="text-2xl font-serif font-bold text-[#3D2430] mt-2 font-mono">
              {infra.uptime_human ?? '—'}
            </div>
            <p className="text-[11px] text-[#5E4F61] mt-4 font-mono truncate">{infra.os ?? 'Host'}</p>
          </div>
        </div>
      </div>

      {/* Side-by-Side: Service Health Diagnostics & Live API Failure Monitor */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="p-6 rounded-2xl bg-white border border-[#e5ddd5]">
          <div className="flex items-center justify-between mb-4">
            <div className="flex items-center gap-2">
              <Server size={18} className="text-[#8F3557]" />
              <h2 className="font-serif text-lg font-semibold text-[#3D2430]">System Health &amp; Live Services</h2>
            </div>
            <Link href="/admin/health" className="text-xs font-mono text-[#8F3557] hover:underline">
              Full Health Matrix →
            </Link>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            {data.services.map((svc) => {
              const isOk = svc.status === 'healthy';
              const isDegraded = svc.status === 'degraded';
              const isDisabled = svc.status === 'disabled' || svc.status === 'not_configured';

              return (
                <div
                  key={svc.name}
                  className="p-3.5 rounded-xl bg-[#FAF7F4] border border-[#e5ddd5] flex items-start gap-3"
                >
                  <div className="mt-0.5 shrink-0">
                    {isOk ? (
                      <CheckCircle2 size={16} className="text-emerald-600" />
                    ) : isDegraded ? (
                      <AlertTriangle size={16} className="text-amber-600" />
                    ) : isDisabled ? (
                      <Clock size={16} className="text-[#8B7D8E]" />
                    ) : (
                      <XCircle size={16} className="text-rose-600" />
                    )}
                  </div>
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center justify-between gap-1">
                      <p className="text-xs font-semibold text-[#3D2430] truncate">{svc.name}</p>
                      {svc.latency_ms !== undefined && (
                        <span className="text-[10px] font-mono text-[#7A6B7D]">{svc.latency_ms}ms</span>
                      )}
                    </div>
                    <p className="text-[11px] text-[#5E4F61] mt-0.5 line-clamp-1">{svc.details}</p>
                  </div>
                </div>
              );
            })}
          </div>
        </div>

        {/* Live API Failure & Error Monitor */}
        <div className="p-6 rounded-2xl bg-white border border-[#e5ddd5] flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between mb-4">
              <div className="flex items-center gap-2">
                <AlertTriangle size={18} className="text-amber-600" />
                <h2 className="font-serif text-lg font-semibold text-[#3D2430]">Live API Failure &amp; Error Monitor</h2>
              </div>
              <span className="px-2.5 py-0.5 rounded-full bg-rose-50 text-rose-700 border border-rose-200 text-[11px] font-semibold">
                {apiMon.errors_24h ?? 0} Errors (24h)
              </span>
            </div>

            {(apiMon.recent_errors ?? []).length === 0 ? (
              <div className="p-6 rounded-xl bg-emerald-50/70 border border-emerald-200 text-center">
                <CheckCircle2 size={20} className="text-emerald-600 mx-auto mb-1.5" />
                <p className="text-xs font-semibold text-emerald-900">Zero application API failures recorded</p>
                <p className="text-[11px] text-emerald-700 mt-0.5">
                  {apiMon.total_requests_24h ?? 0} requests tracked · {apiMon.scanner_probes_24h ?? 0} scanner probes filtered
                </p>
              </div>
            ) : (
              <div className="space-y-2 max-h-60 overflow-y-auto pr-1">
                {(apiMon.recent_errors ?? []).map((err, idx) => (
                  <div
                    key={`${err.path}-${err.created_at}-${idx}`}
                    className="p-2.5 rounded-xl bg-[#FAF7F4] border border-[#e5ddd5] flex items-center justify-between gap-2 text-xs"
                  >
                    <div className="flex items-center gap-2 min-w-0">
                      <span
                        className={`px-1.5 py-0.5 rounded font-mono text-[10px] font-bold shrink-0 ${
                          err.status >= 500
                            ? 'bg-rose-100 text-rose-800'
                            : 'bg-amber-100 text-amber-800'
                        }`}
                      >
                        {err.method} {err.status}
                      </span>
                      <span className="font-mono text-[#3D2430] truncate">{err.path}</span>
                    </div>
                    <span className="text-[10px] font-mono text-[#8B7D8E] shrink-0">
                      {new Date(err.created_at).toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit' })}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="mt-4 pt-3 border-t border-[#EFE9E2] flex flex-wrap items-center justify-between gap-2 text-xs">
            <span className="text-[#5E4F61]">
              Traffic: <strong className="text-[#3D2430]">{apiMon.total_requests_24h ?? 0}</strong> · Scanner probes filtered:{' '}
              <strong className="text-[#3D2430]">{apiMon.scanner_probes_24h ?? 0}</strong>
            </span>
            <span className="font-mono font-semibold text-[#3D2430]">
              API Reliability Score:{' '}
              <span className={(apiMon.reliability_score ?? 100) >= 99 ? 'text-emerald-700' : 'text-amber-700'}>
                {(apiMon.reliability_score ?? 100).toFixed(1)}%
              </span>
            </span>
          </div>
        </div>
      </div>

      {/* Bottom Grid: Memberships & P2 Tabbed Live Operations Feed */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Membership distribution */}
        <div className="p-6 rounded-2xl bg-white border border-[#e5ddd5]">
          <div className="flex items-center justify-between mb-4">
            <h2 className="font-serif text-lg font-semibold text-[#3D2430]">Membership Distribution</h2>
            <Link href="/admin/credits?tab=membership" className="text-xs text-[#8F3557] hover:underline font-medium">
              Configure
            </Link>
          </div>
          <div className="space-y-3">
            {Object.entries(data.memberships).map(([tier, count]) => (
              <div key={tier} className="flex items-center justify-between p-3 rounded-xl bg-[#FAF7F4] border border-[#e5ddd5]">
                <span className="text-xs text-[#3D2430] font-medium">{tier}</span>
                <span className="text-xs font-mono font-semibold text-[#8F3557]">{count} users</span>
              </div>
            ))}
          </div>
          <div className="mt-4 p-3 rounded-xl bg-[#F8F5F1] border border-[#e5ddd5] text-[11px] text-[#5E4F61]">
            Active Payment Mode: <span className="font-semibold text-[#3D2430]">{data.payment_mode ?? 'Cashfree'}</span>
          </div>
        </div>

        {/* P2: Tabbed Live Operations Feed */}
        <div className="lg:col-span-2 p-6 rounded-2xl bg-white border border-[#e5ddd5]">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 mb-4">
            <div className="flex items-center gap-2">
              <ShieldCheck size={18} className="text-[#8F3557]" />
              <h2 className="font-serif text-lg font-semibold text-[#3D2430]">Live Operations Feed</h2>
            </div>
            <div className="flex flex-wrap gap-1 bg-[#FAF7F4] p-1 rounded-xl border border-[#e5ddd5]">
              {(
                [
                  { id: 'admin', label: 'Admin Actions' },
                  { id: 'ai', label: 'AI Failovers' },
                  { id: 'security', label: 'Security & Auth' },
                  { id: 'payments', label: 'Payments' },
                ] as const
              ).map((tab) => (
                <button
                  key={tab.id}
                  onClick={() => setFeedTab(tab.id)}
                  className={`px-2.5 py-1 rounded-lg text-[11px] font-medium transition-colors ${
                    feedTab === tab.id
                      ? 'bg-[#8F3557] text-white'
                      : 'text-[#5E4F61] hover:text-[#3D2430]'
                  }`}
                >
                  {tab.label}
                </button>
              ))}
            </div>
          </div>

          {feedTab === 'admin' && (
            data.recent_activity.length === 0 ? (
              <p className="text-xs text-[#7A6B7D] py-8 text-center">No administrative actions logged yet.</p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-[#e5ddd5] text-[#7A6B7D] font-mono text-[11px]">
                      <th className="pb-2">Action</th>
                      <th className="pb-2">Resource</th>
                      <th className="pb-2">Administrator</th>
                      <th className="pb-2">Time</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#EFE9E2]">
                    {data.recent_activity.map((act) => (
                      <tr key={act.id} className="hover:bg-[#FAF7F4] transition-colors">
                        <td className="py-2.5 font-mono text-[#8F3557] font-medium">{act.action}</td>
                        <td className="py-2.5 text-[#5E4F61]">{act.resource_type}</td>
                        <td className="py-2.5 text-[#3D2430] font-medium">{act.admin_email}</td>
                        <td className="py-2.5 font-mono text-[#8B7D8E]">
                          {new Date(act.created_at).toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit', second: '2-digit' })}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )
          )}

          {feedTab === 'ai' && (
            (feeds.ai_events ?? []).length === 0 ? (
              <p className="text-xs text-[#7A6B7D] py-8 text-center">No recent AI failover or error events.</p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-[#e5ddd5] text-[#7A6B7D] font-mono text-[11px]">
                      <th className="pb-2">Provider / Key</th>
                      <th className="pb-2">Model</th>
                      <th className="pb-2">Outcome</th>
                      <th className="pb-2">Time</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#EFE9E2]">
                    {(feeds.ai_events ?? []).map((ev) => (
                      <tr key={ev.id} className="hover:bg-[#FAF7F4]">
                        <td className="py-2.5 text-[#3D2430] font-medium">{ev.provider} · {ev.account_label}</td>
                        <td className="py-2.5 font-mono text-[#5E4F61]">{ev.model}</td>
                        <td className="py-2.5 font-mono text-amber-700">
                          {ev.outcome}{ev.status_code ? ` (${ev.status_code})` : ''}
                        </td>
                        <td className="py-2.5 font-mono text-[#8B7D8E]">
                          {new Date(ev.created_at).toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit', second: '2-digit' })}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )
          )}

          {feedTab === 'security' && (
            (feeds.security_events ?? []).length === 0 ? (
              <p className="text-xs text-[#7A6B7D] py-8 text-center">No recent security or auth events.</p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-[#e5ddd5] text-[#7A6B7D] font-mono text-[11px]">
                      <th className="pb-2">Event</th>
                      <th className="pb-2">Severity</th>
                      <th className="pb-2">User ID</th>
                      <th className="pb-2">Time</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#EFE9E2]">
                    {(feeds.security_events ?? []).map((ev) => (
                      <tr key={ev.id} className="hover:bg-[#FAF7F4]">
                        <td className="py-2.5 font-mono text-[#8F3557]">{ev.event_type}</td>
                        <td className="py-2.5 text-[#3D2430]">{ev.severity}</td>
                        <td className="py-2.5 font-mono text-[#5E4F61]">{ev.user_id ? ev.user_id.slice(0, 8) : '—'}</td>
                        <td className="py-2.5 font-mono text-[#8B7D8E]">
                          {new Date(ev.created_at).toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit', second: '2-digit' })}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )
          )}

          {feedTab === 'payments' && (
            (feeds.recent_payments ?? []).length === 0 ? (
              <p className="text-xs text-[#7A6B7D] py-8 text-center">No payment orders recorded yet.</p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-[#e5ddd5] text-[#7A6B7D] font-mono text-[11px]">
                      <th className="pb-2">User</th>
                      <th className="pb-2">Amount</th>
                      <th className="pb-2">Status</th>
                      <th className="pb-2">Time</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#EFE9E2]">
                    {(feeds.recent_payments ?? []).map((ord) => (
                      <tr key={ord.id} className="hover:bg-[#FAF7F4]">
                        <td className="py-2.5 text-[#3D2430] font-medium">{ord.user_email}</td>
                        <td className="py-2.5 font-mono text-[#3D2430]">
                          {ord.currency} {(ord.amount_minor / 100).toFixed(2)}
                        </td>
                        <td className="py-2.5 font-mono">
                          <span className={ord.status === 'completed' ? 'text-emerald-700' : ord.status === 'failed' ? 'text-rose-600' : 'text-amber-700'}>
                            {ord.status}
                          </span>
                        </td>
                        <td className="py-2.5 font-mono text-[#8B7D8E]">
                          {new Date(ord.created_at).toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit', second: '2-digit' })}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )
          )}

          <div className="mt-4 pt-3 border-t border-[#EFE9E2] flex justify-end">
            <Link
              href={
                feedTab === 'ai'
                  ? '/admin/ai-providers'
                  : feedTab === 'security'
                    ? '/admin/authentication'
                    : feedTab === 'payments'
                      ? '/admin/payments'
                      : '/admin/audit'
              }
              className="text-xs font-medium text-[#8F3557] hover:underline"
            >
              Open full {feedTab === 'admin' ? 'audit logs' : feedTab === 'ai' ? 'AI monitor' : feedTab === 'security' ? 'auth & security' : 'payments'} →
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}
