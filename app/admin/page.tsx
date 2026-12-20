'use client';

import React, { useEffect, useState } from 'react';
import Link from 'next/link';
import {
  Users,
  CreditCard,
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
  RefreshCw
} from 'lucide-react';
import { adminFetch } from '../../lib/admin-client';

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
  generations_today?: number;
  revenue_total_minor?: number;
  revenue_7d_minor?: number;
  payments_succeeded?: number;
  payments_failed?: number;
  high_risk_users?: number;
  frozen_bonus_users?: number;
  discover_posts_published?: number;
  wau_7d?: number;
  mau_30d?: number;
  email_verification_rate?: number;
  revenue_today_minor?: number;
  revenue_30d_minor?: number;
  credits_in_circulation?: number;
  credits_burned_7d?: number;
  moments_unlocks_total?: number;
  moments_favorites_total?: number;
  generations_completed_24h?: number;
  generations_failed_24h?: number;
  emails_pending?: number;
  failed_admin_logins_24h?: number;
  rate_limit_events_24h?: number;
}

export default function AdminDashboardPage() {
  const [data, setData] = useState<DashboardData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const fetchDashboard = () => {
    setLoading(true);
    setError(null);
    adminFetch<DashboardData>('/dashboard')
      .then((res) => {
        setData(res);
        setLoading(false);
      })
      .catch((err) => {
        setError(err.message || 'Failed to load dashboard metrics.');
        setLoading(false);
      });
  };

  useEffect(() => {
    fetchDashboard();
  }, []);

  if (loading && !data) {
    return (
      <div className="flex flex-col items-center justify-center min-h-[50vh] text-lavender">
        <RefreshCw className="animate-spin mb-3 text-blush" size={28} />
        <p className="text-sm">Loading real-time operational telemetry…</p>
      </div>
    );
  }

  if (error) {
    return (
      <div className="p-6 rounded-2xl bg-rose/10 border border-rose/30 text-blush">
        <h3 className="font-semibold text-lg mb-2">Dashboard Error</h3>
        <p className="text-sm mb-4">{error}</p>
        <button
          onClick={fetchDashboard}
          className="px-4 py-2 rounded-xl bg-blush/20 text-blush border border-blush/40 hover:bg-blush/30 text-xs font-medium"
        >
          Retry Telemetry Probe
        </button>
      </div>
    );
  }

  if (!data) return null;

  return (
    <div className="space-y-8">
      {/* Top Welcome / Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="font-serif text-3xl font-semibold text-ivory">System Telemetry & Controls</h1>
          <p className="text-xs text-lavender mt-1">
            Real-time status across users, catalog, releases, and offline editorial repositories
          </p>
        </div>
        <button
          onClick={fetchDashboard}
          disabled={loading}
          className="self-start sm:self-auto flex items-center gap-2 px-3 py-1.5 rounded-xl bg-white/5 border border-white/10 hover:border-white/20 text-xs text-lavender hover:text-ivory transition-colors"
        >
          <RefreshCw size={14} className={loading ? 'animate-spin' : ''} />
          <span>Refresh Metrics</span>
        </button>
      </div>

      {/* Primary KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {/* Users */}
        <div className="p-5 rounded-2xl bg-[#1d1527] border border-white/10 flex flex-col justify-between">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-lavender uppercase tracking-wider">Registered Users</span>
            <div className="p-2 rounded-xl bg-blush/10 text-blush">
              <Users size={18} />
            </div>
          </div>
          <div className="my-3">
            <div className="text-3xl font-serif font-bold text-ivory">{data.users_total}</div>
            <p className="text-xs text-lavender mt-1">
              <span className="text-emerald-400 font-semibold">{data.users_active} active</span> · {data.users_pending} pending · {data.users_deactivated} suspended
            </p>
          </div>
          <Link href="/admin/users" className="text-xs text-blush hover:underline flex items-center gap-1 mt-2">
            <span>Manage user accounts</span>
            <ArrowUpRight size={12} />
          </Link>
        </div>

        {/* Moments Media */}
        <div className="p-5 rounded-2xl bg-[#1d1527] border border-white/10 flex flex-col justify-between">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-lavender uppercase tracking-wider">Moments Media</span>
            <div className="p-2 rounded-xl bg-champagne/10 text-champagne">
              <ImageIcon size={18} />
            </div>
          </div>
          <div className="my-3">
            <div className="text-3xl font-serif font-bold text-ivory">{data.moments_total}</div>
            <p className="text-xs text-lavender mt-1">
              <span className="text-champagne font-semibold">{data.moments_published} published</span> · {data.moments_archived} archived
            </p>
          </div>
          <Link href="/admin/moments" className="text-xs text-champagne hover:underline flex items-center gap-1 mt-2">
            <span>Media catalog</span>
            <ArrowUpRight size={12} />
          </Link>
        </div>

        {/* Discover Releases */}
        <div className="p-5 rounded-2xl bg-[#1d1527] border border-white/10 flex flex-col justify-between">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-lavender uppercase tracking-wider">Discover Releases</span>
            <div className="p-2 rounded-xl bg-purple-400/10 text-purple-400">
              <Sparkles size={18} />
            </div>
          </div>
          <div className="my-3">
            <div className="text-3xl font-serif font-bold text-ivory">{data.releases_total}</div>
            <p className="text-xs text-lavender mt-1">
              <span className="text-purple-300 font-semibold">{data.releases_scheduled} scheduled</span> · {data.releases_published} published
            </p>
          </div>
          <Link href="/admin/discover" className="text-xs text-purple-300 hover:underline flex items-center gap-1 mt-2">
            <span>Release schedule</span>
            <ArrowUpRight size={12} />
          </Link>
        </div>

        {/* Knowledge Library */}
        <div className="p-5 rounded-2xl bg-[#1d1527] border border-white/10 flex flex-col justify-between">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-lavender uppercase tracking-wider">Knowledge Library</span>
            <div className="p-2 rounded-xl bg-cyan-400/10 text-cyan-400">
              <BookOpen size={18} />
            </div>
          </div>
          <div className="my-3">
            <div className="text-3xl font-serif font-bold text-ivory">
              {data.knowledge_published} Published
            </div>
            <p className="text-xs text-lavender mt-1">
              {data.knowledge_total_sources} pilot · {data.knowledge_variants} variants · {data.knowledge_drafts} drafts
            </p>
          </div>
          <Link href="/admin/knowledge" className="text-xs text-cyan-300 hover:underline flex items-center gap-1 mt-2">
            <span>Editorial review & approval</span>
            <ArrowUpRight size={12} />
          </Link>
        </div>
      </div>

      {/* Live Growth, Revenue & Anti-Abuse Strip */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="p-4 rounded-2xl bg-[#1d1527] border border-white/10">
          <span className="text-[11px] font-medium text-lavender uppercase tracking-wider">DAU / WAU / MAU</span>
          <div className="text-2xl font-serif font-bold text-ivory mt-1">
            {data.active_users_24h ?? 0} / {data.wau_7d ?? 0} / {data.mau_30d ?? 0}
          </div>
          <p className="text-xs text-lavender mt-0.5">
            +{data.signups_today ?? 0} today · +{data.signups_7d ?? 0} (7d) · {data.email_verification_rate ?? 0}% verified
          </p>
        </div>
        <div className="p-4 rounded-2xl bg-[#1d1527] border border-white/10">
          <span className="text-[11px] font-medium text-lavender uppercase tracking-wider">24h AI &amp; Email Health</span>
          <div className="text-2xl font-serif font-bold text-ivory mt-1">{data.messages_today ?? 0} msgs</div>
          <p className="text-xs text-lavender mt-0.5">
            {data.generations_completed_24h ?? 0} img ok ·{' '}
            <span className={(data.generations_failed_24h ?? 0) > 0 ? 'text-rose font-semibold' : ''}>
              {data.generations_failed_24h ?? 0} failed
            </span>{' '}
            · {data.emails_pending ?? 0} queued mail
          </p>
        </div>
        <div className="p-4 rounded-2xl bg-[#1d1527] border border-white/10">
          <span className="text-[11px] font-medium text-lavender uppercase tracking-wider">Payments &amp; Credits</span>
          <div className="text-2xl font-serif font-bold text-ivory mt-1">
            ₹{Math.round((data.revenue_total_minor ?? 0) / 100).toLocaleString('en-IN')}
          </div>
          <p className="text-xs text-lavender mt-0.5">
            ₹{Math.round((data.revenue_30d_minor ?? 0) / 100).toLocaleString('en-IN')} (30d) · {data.credits_in_circulation ?? 0} circulating · {data.credits_burned_7d ?? 0} burned (7d)
          </p>
        </div>
        <div className="p-4 rounded-2xl bg-[#1d1527] border border-white/10">
          <span className="text-[11px] font-medium text-lavender uppercase tracking-wider">Security &amp; Rollouts</span>
          <div className="text-2xl font-serif font-bold text-ivory mt-1">{data.high_risk_users ?? 0} high-risk</div>
          <p className="text-xs text-lavender mt-0.5">
            {data.frozen_bonus_users ?? 0} frozen · {data.failed_admin_logins_24h ?? 0} failed admin ·{' '}
            <Link href="/admin/users" className="text-blush underline">Users</Link> ·{' '}
            <Link href="/admin/settings#feature-flags" className="text-champagne underline">Flags</Link>
          </p>
        </div>
      </div>

      {/* Service Health Diagnostics */}
      <div className="p-6 rounded-2xl bg-[#1d1527] border border-white/10">
        <div className="flex items-center justify-between mb-4">
          <div className="flex items-center gap-2">
            <Server size={18} className="text-blush" />
            <h2 className="font-serif text-lg font-semibold text-ivory">Service Health Diagnostics</h2>
          </div>
          <span className="text-xs text-lavender font-mono">Live Loopback Probes</span>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
          {data.services.map((svc) => {
            const isOk = svc.status === 'healthy';
            const isDegraded = svc.status === 'degraded';
            const isDisabled = svc.status === 'disabled' || svc.status === 'not_configured';

            return (
              <div
                key={svc.name}
                className="p-3.5 rounded-xl bg-[#150f1e] border border-white/5 flex items-start gap-3"
              >
                <div className="mt-0.5 shrink-0">
                  {isOk ? (
                    <CheckCircle2 size={16} className="text-emerald-400" />
                  ) : isDegraded ? (
                    <AlertTriangle size={16} className="text-amber-400" />
                  ) : isDisabled ? (
                    <Clock size={16} className="text-lavender/50" />
                  ) : (
                    <XCircle size={16} className="text-rose" />
                  )}
                </div>
                <div className="flex-1 min-w-0">
                  <div className="flex items-center justify-between gap-1">
                    <p className="text-xs font-semibold text-ivory truncate">{svc.name}</p>
                    {svc.latency_ms !== undefined && (
                      <span className="text-[10px] font-mono text-lavender/70">{svc.latency_ms}ms</span>
                    )}
                  </div>
                  <p className="text-[11px] text-lavender mt-0.5 line-clamp-1">{svc.details}</p>
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Bottom Grid: Memberships & Recent Activity */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Membership distribution */}
        <div className="p-6 rounded-2xl bg-[#1d1527] border border-white/10">
          <div className="flex items-center justify-between mb-4">
            <h2 className="font-serif text-lg font-semibold text-ivory">Membership Distribution</h2>
            <Link href="/admin/credits?tab=membership" className="text-xs text-blush hover:underline">
              Configure
            </Link>
          </div>
          <div className="space-y-3">
            {Object.entries(data.memberships).map(([tier, count]) => (
              <div key={tier} className="flex items-center justify-between p-3 rounded-xl bg-[#150f1e] border border-white/5">
                <span className="text-xs text-ivory font-medium">{tier}</span>
                <span className="text-xs font-mono font-semibold text-champagne">{count} users</span>
              </div>
            ))}
          </div>
          <div className="mt-4 p-3 rounded-xl bg-champagne/10 border border-champagne/20 text-[11px] text-champagne">
            Local Billing Simulator is active. No real credit card or gateway charges are processed.
          </div>
        </div>

        {/* Recent Admin Activity Feed */}
        <div className="lg:col-span-2 p-6 rounded-2xl bg-[#1d1527] border border-white/10">
          <div className="flex items-center justify-between mb-4">
            <div className="flex items-center gap-2">
              <ShieldCheck size={18} className="text-champagne" />
              <h2 className="font-serif text-lg font-semibold text-ivory">Recent Administrative Activity</h2>
            </div>
            <Link href="/admin/audit" className="text-xs text-lavender hover:text-ivory">
              View all audit logs →
            </Link>
          </div>

          {data.recent_activity.length === 0 ? (
            <p className="text-xs text-lavender py-8 text-center">No administrative actions logged yet.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-white/10 text-lavender font-mono text-[11px]">
                    <th className="pb-2">Action</th>
                    <th className="pb-2">Resource</th>
                    <th className="pb-2">Administrator</th>
                    <th className="pb-2">Time</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-white/5">
                  {data.recent_activity.map((act) => (
                    <tr key={act.id} className="hover:bg-white/5 transition-colors">
                      <td className="py-2.5 font-mono text-blush font-medium">{act.action}</td>
                      <td className="py-2.5 text-lavender">{act.resource_type}</td>
                      <td className="py-2.5 text-ivory font-medium">{act.admin_email}</td>
                      <td className="py-2.5 font-mono text-lavender/60">
                        {new Date(act.created_at).toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit', second: '2-digit' })}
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
