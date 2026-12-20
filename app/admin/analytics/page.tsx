'use client';

import React, { useEffect, useState } from 'react';
import { BarChart3, Download, Mail, MessageSquare, RefreshCw, Sparkles, Users } from 'lucide-react';
import { adminFetch } from '../../../lib/admin-client';
import { AdminAlertBanners, AdminPageHeader } from '../_components/AdminUI';

interface AnalyticsData {
  window_days: number;
  totals: {
    users: number;
    verified_users: number;
    chatted_users: number;
    paying_users: number;
    dau_24h: number;
    wau_7d: number;
    mau_30d: number;
    flagged_security_events: number;
    conversations: number;
    messages: number;
    generations: number;
    generations_completed_window: number;
    generations_failed_window: number;
    media_unlocks: number;
    pending_emails: number;
    credits_granted: number;
    credits_spent: number;
    revenue_minor: number;
  };
  funnel: {
    signed_up: number;
    verified: number;
    chatted: number;
    paid: number;
  };
  daily_messages_7d: { date: string; count: number }[];
  daily_generations_7d: { date: string; count: number }[];
  modes_breakdown: { mode: string; count: number }[];
  membership_breakdown: { plan_code: string; count: number }[];
  email_outbox: {
    id: string;
    user_id: string;
    kind: string;
    attempts: number;
    next_attempt_at: string | null;
    expires_at: string | null;
    created_at: string | null;
  }[];
}

export default function AdminAnalyticsPage() {
  const [data, setData] = useState<AnalyticsData | null>(null);
  const [days, setDays] = useState<number>(7);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadAnalytics = async (targetDays = days) => {
    setLoading(true);
    setError(null);
    try {
      const res = await adminFetch<AnalyticsData>(`/analytics?days=${targetDays}`);
      setData(res);
    } catch (e: any) {
      setError(e?.message || 'Failed to load analytics.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAnalytics(days);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [days]);

  const maxMsg = Math.max(1, ...(data?.daily_messages_7d.map((d) => d.count) || [1]));
  const maxGen = Math.max(1, ...(data?.daily_generations_7d.map((d) => d.count) || [1]));

  return (
    <div className="space-y-6">
      <AdminPageHeader
        title="Usage Analytics & Email Outbox"
        subtitle="Monitor DAU/WAU/MAU, conversion funnel, AI & email telemetry, and export CSV reports."
        action={
          <div className="flex flex-wrap items-center gap-2">
            <div className="inline-flex rounded-xl border border-white/10 bg-[#1a1523] p-0.5 text-xs">
              {[
                { label: 'Today', value: 1 },
                { label: '7d', value: 7 },
                { label: '30d', value: 30 },
                { label: '90d', value: 90 },
              ].map((opt) => (
                <button
                  key={opt.value}
                  type="button"
                  onClick={() => setDays(opt.value)}
                  className={`px-2.5 py-1.5 rounded-lg transition ${
                    days === opt.value
                      ? 'bg-[#C77D96] text-[#17131E] font-semibold'
                      : 'text-lavender hover:text-ivory'
                  }`}
                >
                  {opt.label}
                </button>
              ))}
            </div>
            <a
              href={`/api/v1/admin/analytics/export.csv?days=${days}`}
              className="flex items-center gap-1.5 rounded-xl border border-white/10 bg-white/5 px-3 py-2 text-xs text-champagne hover:bg-white/10"
            >
              <Download size={13} /> Export CSV
            </a>
            <button
              type="button"
              onClick={() => loadAnalytics(days)}
              disabled={loading}
              className="flex items-center gap-2 rounded-xl border border-white/10 bg-white/5 px-3 py-2 text-xs text-lavender hover:text-ivory"
            >
              <RefreshCw size={13} className={loading ? 'animate-spin' : ''} /> Refresh
            </button>
          </div>
        }
      />

      <AdminAlertBanners error={error} onClearError={() => setError(null)} />

      {loading || !data ? (
        <div className="rounded-2xl border border-white/10 bg-[#1a1523] p-8 text-center text-sm text-lavender">
          Loading analytics…
        </div>
      ) : (
        <>
          {/* Totals Grid */}
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {[
              {
                label: 'DAU / WAU / MAU',
                value: `${data.totals.dau_24h} / ${data.totals.wau_7d} / ${data.totals.mau_30d}`,
                icon: Users,
              },
              {
                label: `Revenue (${days}d)`,
                value: `₹${Math.round((data.totals.revenue_minor || 0) / 100).toLocaleString('en-IN')}`,
                icon: BarChart3,
              },
              {
                label: `Credits Granted / Burned (${days}d)`,
                value: `+${data.totals.credits_granted} / -${data.totals.credits_spent}`,
                icon: Sparkles,
              },
              {
                label: `AI Images (${days}d OK / Fail)`,
                value: `${data.totals.generations_completed_window} / ${data.totals.generations_failed_window}`,
                icon: Sparkles,
              },
              { label: 'Total Conversations', value: data.totals.conversations, icon: MessageSquare },
              { label: 'Total Messages', value: data.totals.messages, icon: BarChart3 },
              { label: 'Media Unlocks', value: data.totals.media_unlocks, icon: Sparkles },
              { label: 'Queued Emails / Security Flags', value: `${data.totals.pending_emails} / ${data.totals.flagged_security_events}`, icon: Mail },
            ].map((card) => (
              <div key={card.label} className="rounded-2xl border border-white/10 bg-[#1a1523] p-4 flex items-center gap-3.5">
                <div className="rounded-xl bg-rose/15 p-2.5 text-blush">
                  <card.icon size={18} />
                </div>
                <div>
                  <p className="text-[11px] uppercase tracking-wider text-lavender">{card.label}</p>
                  <p className="mt-0.5 text-xl font-semibold text-ivory">{card.value}</p>
                </div>
              </div>
            ))}
          </div>

          {/* Conversion Funnel */}
          {data.funnel && (
            <div className="rounded-2xl border border-white/10 bg-[#1a1523] p-5 space-y-3">
              <h2 className="text-xs font-semibold uppercase tracking-wider text-champagne">
                Conversion Funnel (All-Time Cohorts)
              </h2>
              <div className="grid gap-3 sm:grid-cols-4">
                {[
                  { label: '1. Signed Up', count: data.funnel.signed_up, base: data.funnel.signed_up },
                  { label: '2. Email Verified', count: data.funnel.verified, base: data.funnel.signed_up },
                  { label: '3. Started 1st Chat', count: data.funnel.chatted, base: data.funnel.signed_up },
                  { label: '4. Paid Order', count: data.funnel.paid, base: data.funnel.signed_up },
                ].map((step) => {
                  const pct = step.base > 0 ? Math.round((step.count / step.base) * 100) : 0;
                  return (
                    <div key={step.label} className="rounded-xl bg-[#130f1a] border border-white/10 p-3.5">
                      <p className="text-[11px] text-lavender">{step.label}</p>
                      <div className="mt-1 flex items-baseline justify-between">
                        <span className="text-2xl font-serif font-bold text-ivory">{step.count}</span>
                        <span className="text-xs font-mono text-champagne">{pct}%</span>
                      </div>
                      <div className="mt-2 h-1.5 w-full rounded-full bg-white/5 overflow-hidden">
                        <div className="h-full rounded-full bg-[#C77D96]" style={{ width: `${Math.max(4, pct)}%` }} />
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          )}

          {/* 7-Day Activity */}
          <div className="grid gap-6 lg:grid-cols-2">
            <div className="rounded-2xl border border-white/10 bg-[#1a1523] p-5 space-y-3">
              <h2 className="text-xs font-semibold uppercase tracking-wider text-champagne">
                Messages (Last 7 Days)
              </h2>
              {data.daily_messages_7d.length === 0 ? (
                <p className="text-xs text-lavender">No message activity in the last 7 days.</p>
              ) : (
                <div className="space-y-2">
                  {data.daily_messages_7d.map((d) => (
                    <div key={d.date} className="flex items-center gap-3 text-xs">
                      <span className="w-24 text-lavender font-mono">{d.date}</span>
                      <div className="flex-1 h-2.5 rounded-full bg-[#130f1a] overflow-hidden">
                        <div
                          className="h-full rounded-full bg-rose"
                          style={{ width: `${Math.max(4, (d.count / maxMsg) * 100)}%` }}
                        />
                      </div>
                      <span className="w-10 text-right font-semibold text-ivory">{d.count}</span>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="rounded-2xl border border-white/10 bg-[#1a1523] p-5 space-y-3">
              <h2 className="text-xs font-semibold uppercase tracking-wider text-champagne">
                Generations (Last 7 Days)
              </h2>
              {data.daily_generations_7d.length === 0 ? (
                <p className="text-xs text-lavender">No generation activity in the last 7 days.</p>
              ) : (
                <div className="space-y-2">
                  {data.daily_generations_7d.map((d) => (
                    <div key={d.date} className="flex items-center gap-3 text-xs">
                      <span className="w-24 text-lavender font-mono">{d.date}</span>
                      <div className="flex-1 h-2.5 rounded-full bg-[#130f1a] overflow-hidden">
                        <div
                          className="h-full rounded-full bg-champagne"
                          style={{ width: `${Math.max(4, (d.count / maxGen) * 100)}%` }}
                        />
                      </div>
                      <span className="w-10 text-right font-semibold text-ivory">{d.count}</span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>

          {/* Mode & Membership Breakdown */}
          <div className="grid gap-6 lg:grid-cols-2">
            <div className="rounded-2xl border border-white/10 bg-[#1a1523] p-5 space-y-3">
              <h2 className="text-xs font-semibold uppercase tracking-wider text-champagne">Conversation Modes</h2>
              <div className="space-y-2">
                {data.modes_breakdown.map((m) => (
                  <div key={m.mode} className="flex items-center justify-between rounded-xl bg-[#130f1a] px-3 py-2 text-xs">
                    <span className="capitalize text-ivory">{m.mode.replace('_', ' ')}</span>
                    <span className="font-semibold text-blush">{m.count}</span>
                  </div>
                ))}
              </div>
            </div>

            <div className="rounded-2xl border border-white/10 bg-[#1a1523] p-5 space-y-3">
              <h2 className="text-xs font-semibold uppercase tracking-wider text-champagne">Membership Tiers</h2>
              <div className="space-y-2">
                {data.membership_breakdown.map((t) => (
                  <div key={t.plan_code} className="flex items-center justify-between rounded-xl bg-[#130f1a] px-3 py-2 text-xs">
                    <span className="uppercase text-ivory">{t.plan_code}</span>
                    <span className="font-semibold text-emerald-300">{t.count}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>

          {/* Email Outbox */}
          <div className="rounded-2xl border border-white/10 bg-[#1a1523] p-5 space-y-3">
            <h2 className="text-xs font-semibold uppercase tracking-wider text-champagne">
              Email Outbox Queue ({data.email_outbox.length})
            </h2>
            {data.email_outbox.length === 0 ? (
              <p className="text-xs text-lavender">Email outbox is empty.</p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-white/10 text-lavender">
                    <tr>
                      <th className="py-2 pr-4">Kind</th>
                      <th className="py-2 pr-4">User ID</th>
                      <th className="py-2 pr-4">Attempts</th>
                      <th className="py-2 pr-4">Created</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-white/5 text-ivory">
                    {data.email_outbox.map((row) => (
                      <tr key={row.id}>
                        <td className="py-2 pr-4 capitalize">{row.kind}</td>
                        <td className="py-2 pr-4 font-mono text-[11px] text-lavender">{row.user_id}</td>
                        <td className="py-2 pr-4">{row.attempts}</td>
                        <td className="py-2 pr-4 text-lavender">
                          {row.created_at ? new Date(row.created_at).toLocaleString() : '—'}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </>
      )}
    </div>
  );
}
