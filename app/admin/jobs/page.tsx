'use client';

import React, { useEffect, useState } from 'react';
import { Activity, RefreshCw, RotateCcw, Clock, Mail } from 'lucide-react';
import { adminFetch } from '../../../lib/admin-client';
import { AdminAlertBanners, AdminPageHeader } from '../_components/AdminUI';

interface Reminder {
  id: string;
  release_id: string;
  release_title: string;
  status: string;
  attempts: number;
  due_at: string;
}

interface DiscoverDailyStatus {
  enabled: boolean;
  posts_per_day: number;
  interval_hours: number;
  start_time_ist: string;
  last_run_ist: string;
  completed_slots_today: string[];
  slots_ist: string[];
}

interface JobsData {
  outbox_unsent_count: number;
  discover_daily?: DiscoverDailyStatus;
  reminders: Reminder[];
}

export default function AdminJobsPage() {
  const [data, setData] = useState<JobsData | null>(null);
  const [loading, setLoading] = useState(true);
  const [retryingId, setRetryingId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  const fetchJobs = () => {
    setLoading(true);
    adminFetch<JobsData>('/jobs')
      .then((res) => {
        setData(res);
        setLoading(false);
      })
      .catch((err) => {
        setError(err.message || 'Failed to fetch background jobs.');
        setLoading(false);
      });
  };

  useEffect(() => {
    fetchJobs();
  }, []);

  const handleRetryReminder = async (id: string) => {
    setRetryingId(id);
    setError(null);
    setSuccess(null);

    try {
      await adminFetch(`/jobs/reminders/${id}/retry`, { method: 'POST' });
      setSuccess(`Reminder job ${id} queued for retry.`);
      fetchJobs();
    } catch (err: any) {
      setError(err.message || 'Failed to retry reminder.');
    } finally {
      setRetryingId(null);
    }
  };

  return (
    <div className="space-y-6">
      <AdminPageHeader
        title="Background Jobs & Notification Outbox"
        subtitle="Monitor email delivery queues, release reminders, retry failed dispatches, and verify loopback SMTP health"
        action={
          <button
            onClick={fetchJobs}
            disabled={loading}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-white/5 border border-white/10 text-xs text-lavender hover:text-ivory"
          >
            <RefreshCw size={14} className={loading ? 'animate-spin' : ''} />
            <span>Refresh Jobs</span>
          </button>
        }
      />

      <AdminAlertBanners
        error={error}
        success={success}
        onClearError={() => setError(null)}
        onClearSuccess={() => setSuccess(null)}
      />

      {/* Top Stat Summary */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <div className="p-5 rounded-2xl bg-[#1d1527] border border-white/10 flex items-center justify-between">
          <div>
            <span className="text-xs font-medium text-lavender uppercase tracking-wider">Discover Daily AI</span>
            <div className="text-2xl font-serif font-bold text-ivory mt-1">
              {data?.discover_daily
                ? `${data.discover_daily.completed_slots_today.length}/${data.discover_daily.slots_ist.length} today`
                : '—'}
            </div>
            <p className="text-[11px] text-lavender mt-0.5">
              {data?.discover_daily?.last_run_ist
                ? `Last: ${data.discover_daily.last_run_ist}`
                : data?.discover_daily?.enabled
                ? 'Active · waiting for next IST slot'
                : 'Disabled in Discover settings'}
            </p>
          </div>
          <div className="p-3 rounded-xl bg-emerald-500/10 text-emerald-300">
            <Clock size={22} />
          </div>
        </div>

        <div className="p-5 rounded-2xl bg-[#1d1527] border border-white/10 flex items-center justify-between">
          <div>
            <span className="text-xs font-medium text-lavender uppercase tracking-wider">Unsent Email Outbox</span>
            <div className="text-2xl font-serif font-bold text-ivory mt-1">
              {data ? data.outbox_unsent_count : 0} messages
            </div>
            <p className="text-[11px] text-lavender mt-0.5">Dispatched to Mailpit via loopback port 12050</p>
          </div>
          <div className="p-3 rounded-xl bg-blush/10 text-blush">
            <Mail size={22} />
          </div>
        </div>

        <div className="p-5 rounded-2xl bg-[#1d1527] border border-white/10 flex items-center justify-between">
          <div>
            <span className="text-xs font-medium text-lavender uppercase tracking-wider">Total Reminders Tracked</span>
            <div className="text-2xl font-serif font-bold text-ivory mt-1">
              {data ? data.reminders.length : 0} scheduled
            </div>
            <p className="text-[11px] text-lavender mt-0.5">Automated release subscriber notifications</p>
          </div>
          <div className="p-3 rounded-xl bg-purple-400/10 text-purple-400">
            <Activity size={22} />
          </div>
        </div>
      </div>

      {/* Reminders Table */}
      <div className="rounded-2xl bg-[#1d1527] border border-white/10 overflow-hidden shadow-xl">
        <div className="p-4 bg-[#171020] border-b border-white/10 flex items-center justify-between">
          <h2 className="font-serif text-sm font-semibold text-ivory">Scheduled Release Reminders</h2>
          <span className="text-[11px] font-mono text-lavender">Auto-polled by worker loop</span>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-[#140e1b] text-lavender font-mono text-[11px] border-b border-white/5">
              <tr>
                <th className="p-4">Release Title</th>
                <th className="p-4">Due Date (Local)</th>
                <th className="p-4">Attempts</th>
                <th className="p-4">Status</th>
                <th className="p-4 text-right">Job Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-white/5">
              {loading ? (
                <tr>
                  <td colSpan={5} className="p-8 text-center text-lavender">
                    <RefreshCw className="animate-spin inline-block mr-2" size={16} />
                    Loading background jobs…
                  </td>
                </tr>
              ) : !data || data.reminders.length === 0 ? (
                <tr>
                  <td colSpan={5} className="p-8 text-center text-lavender">
                    No release reminder jobs queued or tracked in database.
                  </td>
                </tr>
              ) : (
                data.reminders.map((rem) => {
                  const isFailed = rem.status === 'failed';
                  const isSent = rem.status === 'sent';
                  return (
                    <tr key={rem.id} className="hover:bg-white/5 transition-colors">
                      <td className="p-4">
                        <div className="font-semibold text-ivory">{rem.release_title}</div>
                        <div className="text-[10px] text-lavender/60 font-mono">Job {rem.id}</div>
                      </td>
                      <td className="p-4 font-mono text-lavender">
                        {new Date(rem.due_at).toLocaleString('en-IN', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })}
                      </td>
                      <td className="p-4 font-mono text-ivory font-semibold">{rem.attempts}</td>
                      <td className="p-4">
                        <span className={`inline-flex px-2 py-0.5 rounded-full text-[10px] font-mono uppercase tracking-wider ${
                          isSent
                            ? 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/30'
                            : isFailed
                            ? 'bg-rose/20 text-rose border border-rose/30'
                            : 'bg-amber-500/20 text-amber-300 border border-amber-500/30'
                        }`}>
                          {rem.status}
                        </span>
                      </td>
                      <td className="p-4 text-right">
                        <button
                          disabled={retryingId === rem.id}
                          onClick={() => handleRetryReminder(rem.id)}
                          className="px-2.5 py-1 rounded-lg bg-white/5 hover:bg-white/10 text-lavender hover:text-ivory text-xs border border-white/10 inline-flex items-center gap-1 disabled:opacity-50"
                        >
                          <RotateCcw size={12} className={retryingId === rem.id ? 'animate-spin' : ''} />
                          <span>Retry</span>
                        </button>
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
