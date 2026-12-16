'use client';

import React, { useEffect, useState } from 'react';
import { BarChart3, Mail, MessageSquare, RefreshCw, Sparkles, Users } from 'lucide-react';
import { adminFetch } from '../../../lib/admin-client';
import { AdminAlertBanners, AdminPageHeader } from '../_components/AdminUI';

interface AnalyticsData {
  totals: {
    users: number;
    conversations: number;
    messages: number;
    generations: number;
    media_unlocks: number;
    pending_emails: number;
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
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadAnalytics = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await adminFetch<AnalyticsData>('/analytics');
      setData(res);
    } catch (e: any) {
      setError(e?.message || 'Failed to load analytics.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAnalytics();
  }, []);

  const maxMsg = Math.max(1, ...(data?.daily_messages_7d.map((d) => d.count) || [1]));
  const maxGen = Math.max(1, ...(data?.daily_generations_7d.map((d) => d.count) || [1]));

  return (
    <div className="space-y-6">
      <AdminPageHeader
        title="Usage Analytics & Email Outbox"
        subtitle="Monitor 7-day chat & generation activity, mode popularity, membership tiers, and pending email deliveries."
        action={
          <button
            type="button"
            onClick={loadAnalytics}
            disabled={loading}
            className="flex items-center gap-2 rounded-xl border border-white/10 bg-white/5 px-3 py-2 text-xs text-lavender hover:text-ivory"
          >
            <RefreshCw size={13} className={loading ? 'animate-spin' : ''} /> Refresh
          </button>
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
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {[
              { label: 'Total Users', value: data.totals.users, icon: Users },
              { label: 'Total Conversations', value: data.totals.conversations, icon: MessageSquare },
              { label: 'Total Messages', value: data.totals.messages, icon: BarChart3 },
              { label: 'AI Generations', value: data.totals.generations, icon: Sparkles },
              { label: 'Media Unlocks', value: data.totals.media_unlocks, icon: Sparkles },
              { label: 'Queued Emails', value: data.totals.pending_emails, icon: Mail },
            ].map((card) => (
              <div key={card.label} className="rounded-2xl border border-white/10 bg-[#1a1523] p-4 flex items-center gap-3.5">
                <div className="rounded-xl bg-rose/15 p-2.5 text-blush">
                  <card.icon size={18} />
                </div>
                <div>
                  <p className="text-[11px] uppercase tracking-wider text-lavender">{card.label}</p>
                  <p className="mt-0.5 text-2xl font-semibold text-ivory">{card.value}</p>
                </div>
              </div>
            ))}
          </div>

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
