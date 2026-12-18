'use client';

import React, { useEffect, useMemo, useState } from 'react';
import {
  Activity,
  Calendar,
  CheckCircle2,
  Clock,
  Eye,
  Image as ImageIcon,
  Mail,
  RefreshCw,
  RotateCcw,
  Sparkles,
  X,
} from 'lucide-react';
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

interface DiscoverSlotItem {
  slot_key: string;
  time_ist: string;
  scheduled_at: string;
  status: 'completed' | 'pending' | 'upcoming' | 'disabled';
}

interface GeneratedJobRun {
  id: string;
  section: 'discover' | 'moments';
  title: string;
  subtitle: string;
  status: string;
  provider_used: string;
  created_at: string;
  created_ist: string;
  image_url?: string | null;
}

interface UpcomingMomentItem {
  id: string;
  section: 'moments';
  title: string;
  category: string;
  required_plan: string;
  description: string;
  release_at: string;
  release_ist: string;
  status: string;
}

interface DiscoverDailyStatus {
  enabled: boolean;
  posts_per_day: number;
  interval_hours: number;
  start_time_ist: string;
  last_run_ist: string;
  completed_slots_today: string[];
  slots_ist: string[];
  slots_timeline?: DiscoverSlotItem[];
  recent_runs?: GeneratedJobRun[];
}

interface MomentDailyStatus {
  enabled: boolean;
  schedule_time_ist: string;
  interval_days: number;
  upcoming_count: number;
  last_run_ist: string;
  upcoming_releases?: UpcomingMomentItem[];
  recent_runs?: GeneratedJobRun[];
}

interface JobsData {
  outbox_unsent_count: number;
  discover_daily?: DiscoverDailyStatus;
  moment_daily?: MomentDailyStatus;
  reminders: Reminder[];
}

type JobTab = 'all' | 'discover' | 'moments' | 'upcoming' | 'reminders';

function StatusBadge({ status }: { status: string }) {
  const normalized = status.toLowerCase();
  const cls =
    normalized === 'completed' || normalized === 'published' || normalized === 'sent'
      ? 'bg-emerald-500/20 text-emerald-300 border-emerald-500/30'
      : normalized === 'failed' || normalized === 'archived'
      ? 'bg-rose/20 text-rose border-rose/30'
      : normalized === 'upcoming' || normalized === 'scheduled'
      ? 'bg-sky-500/20 text-sky-300 border-sky-500/30'
      : normalized === 'disabled'
      ? 'bg-white/10 text-lavender border-white/15'
      : 'bg-amber-500/20 text-amber-300 border-amber-500/30';

  return (
    <span className={`inline-flex px-2 py-0.5 rounded-full text-[10px] font-mono uppercase tracking-wider border ${cls}`}>
      {status}
    </span>
  );
}

export default function AdminJobsPage() {
  const [data, setData] = useState<JobsData | null>(null);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState<JobTab>('all');
  const [retryingId, setRetryingId] = useState<string | null>(null);
  const [togglingDiscover, setTogglingDiscover] = useState(false);
  const [togglingMoment, setTogglingMoment] = useState(false);
  const [runningDiscoverNow, setRunningDiscoverNow] = useState(false);
  const [runningMomentNow, setRunningMomentNow] = useState(false);
  const [previewRun, setPreviewRun] = useState<GeneratedJobRun | null>(null);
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

  const handleToggleDiscoverSchedule = async () => {
    if (!data?.discover_daily) return;
    setTogglingDiscover(true);
    setError(null);
    setSuccess(null);
    try {
      const nextEnabled = !data.discover_daily.enabled;
      await adminFetch('/discover/daily-config', {
        method: 'PUT',
        body: JSON.stringify({ enabled: nextEnabled }),
      });
      setSuccess(`Discover Daily AI schedule ${nextEnabled ? 'enabled' : 'paused'}.`);
      fetchJobs();
    } catch (err: any) {
      setError(err.message || 'Failed to update Discover schedule.');
    } finally {
      setTogglingDiscover(false);
    }
  };

  const handleToggleMomentSchedule = async () => {
    if (!data?.moment_daily) return;
    setTogglingMoment(true);
    setError(null);
    setSuccess(null);
    try {
      const nextEnabled = !data.moment_daily.enabled;
      await adminFetch('/moments/daily-config', {
        method: 'PUT',
        body: JSON.stringify({ enabled: nextEnabled }),
      });
      setSuccess(`Moments Daily AI schedule ${nextEnabled ? 'enabled' : 'paused'}.`);
      fetchJobs();
    } catch (err: any) {
      setError(err.message || 'Failed to update Moments schedule.');
    } finally {
      setTogglingMoment(false);
    }
  };

  const handleRunDiscoverNow = async () => {
    setRunningDiscoverNow(true);
    setError(null);
    setSuccess(null);
    try {
      const res = await adminFetch<any>('/discover/generate-daily', {
        method: 'POST',
        body: JSON.stringify({}),
      });
      setSuccess(`Generated Discover post "${res.title}" (${res.provider_used || 'pixverse'}).`);
      fetchJobs();
    } catch (err: any) {
      setError(err.message || 'Failed to run Discover generation.');
    } finally {
      setRunningDiscoverNow(false);
    }
  };

  const handleRunMomentNow = async () => {
    setRunningMomentNow(true);
    setError(null);
    setSuccess(null);
    try {
      const res = await adminFetch<any>('/moments/generate-now', {
        method: 'POST',
        body: JSON.stringify({}),
      });
      setSuccess(`Generated Moment "${res.title}" (${res.provider_used || 'pixverse'}).`);
      fetchJobs();
    } catch (err: any) {
      setError(err.message || 'Failed to run Moment generation.');
    } finally {
      setRunningMomentNow(false);
    }
  };

  const discoverRuns = data?.discover_daily?.recent_runs ?? [];
  const momentRuns = data?.moment_daily?.recent_runs ?? [];
  const discoverSlots = data?.discover_daily?.slots_timeline ?? [];
  const upcomingMoments = data?.moment_daily?.upcoming_releases ?? [];

  const combinedRuns = useMemo(() => {
    const all = [...discoverRuns, ...momentRuns];
    all.sort((a, b) => new Date(b.created_at || 0).getTime() - new Date(a.created_at || 0).getTime());
    if (activeTab === 'discover') return discoverRuns;
    if (activeTab === 'moments') return momentRuns;
    return all;
  }, [activeTab, discoverRuns, momentRuns]);

  const upcomingDiscoverSlots = useMemo(
    () => discoverSlots.filter((s) => s.status === 'upcoming' || s.status === 'pending'),
    [discoverSlots]
  );

  const tabs: Array<{ key: JobTab; label: string; count?: number }> = [
    { key: 'all', label: 'All Activity', count: discoverRuns.length + momentRuns.length },
    { key: 'discover', label: 'Discover AI', count: discoverRuns.length },
    { key: 'moments', label: 'Moments AI', count: momentRuns.length },
    { key: 'upcoming', label: 'Upcoming Queue', count: upcomingDiscoverSlots.length + upcomingMoments.length },
    { key: 'reminders', label: 'Release Reminders', count: data?.reminders.length ?? 0 },
  ];

  return (
    <div className="space-y-6">
      <AdminPageHeader
        title="Background Jobs & AI Schedule Monitor"
        subtitle="Track Discover & Moments AI generation runs with IST timing, preview generated images, inspect upcoming queues, and monitor release reminders"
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
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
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
            <span className="text-xs font-medium text-lavender uppercase tracking-wider">Moments Daily AI</span>
            <div className="text-2xl font-serif font-bold text-ivory mt-1">
              {data?.moment_daily
                ? `${data.moment_daily.upcoming_count} upcoming`
                : '—'}
            </div>
            <p className="text-[11px] text-lavender mt-0.5">
              {data?.moment_daily?.last_run_ist
                ? `Last: ${data.moment_daily.last_run_ist}`
                : data?.moment_daily?.enabled
                ? `${data.moment_daily.schedule_time_ist} IST · every ${data.moment_daily.interval_days}d`
                : 'Disabled in Moments settings'}
            </p>
          </div>
          <div className="p-3 rounded-xl bg-amber-500/10 text-amber-300">
            <Sparkles size={22} />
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

      {/* Tab Filters */}
      <div className="flex flex-wrap items-center gap-2 border-b border-white/10 pb-3">
        {tabs.map((tab) => {
          const active = activeTab === tab.key;
          return (
            <button
              key={tab.key}
              type="button"
              onClick={() => setActiveTab(tab.key)}
              className={`inline-flex items-center gap-2 px-3.5 py-2 rounded-xl text-xs font-medium border transition-colors ${
                active
                  ? 'bg-[#6e3455] text-white border-[#6e3455] shadow-sm'
                  : 'bg-[#1d1527] text-lavender border-white/10 hover:text-ivory'
              }`}
            >
              <span>{tab.label}</span>
              {typeof tab.count === 'number' && (
                <span className="px-1.5 py-0.5 rounded-full bg-white/10 text-[10px] font-mono">
                  {tab.count}
                </span>
              )}
            </button>
          );
        })}
      </div>

      {/* Upcoming Schedule & Today's IST Slots */}
      {(activeTab === 'all' || activeTab === 'discover' || activeTab === 'moments' || activeTab === 'upcoming') && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          {(activeTab === 'all' || activeTab === 'discover' || activeTab === 'upcoming') && (
            <div className="rounded-2xl bg-[#1d1527] border border-white/10 overflow-hidden">
              <div className="p-4 bg-[#171020] border-b border-white/10 flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <Clock size={15} className="text-emerald-300" />
                  <h2 className="font-serif text-sm font-semibold text-ivory">Discover Today&apos;s IST Schedule</h2>
                </div>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={handleToggleDiscoverSchedule}
                    disabled={togglingDiscover || !data?.discover_daily}
                    className={`px-2.5 py-1 rounded-lg text-[11px] font-medium border transition-colors ${
                      data?.discover_daily?.enabled
                        ? 'bg-emerald-500/20 text-emerald-300 border-emerald-500/40'
                        : 'bg-white/5 text-lavender border-white/15'
                    }`}
                  >
                    {togglingDiscover ? 'Saving…' : data?.discover_daily?.enabled ? 'Active' : 'Paused'}
                  </button>
                  <button
                    type="button"
                    onClick={handleRunDiscoverNow}
                    disabled={runningDiscoverNow}
                    className="px-2.5 py-1 rounded-lg bg-[#6e3455] text-white text-[11px] font-medium hover:opacity-90 disabled:opacity-50"
                  >
                    {runningDiscoverNow ? 'Running…' : 'Run Pending Now'}
                  </button>
                </div>
              </div>
              <div className="divide-y divide-white/5">
                {discoverSlots.length === 0 ? (
                  <p className="p-4 text-xs text-lavender">No Discover IST slots configured.</p>
                ) : (
                  discoverSlots.map((slot) => (
                    <div key={slot.slot_key} className="p-3.5 flex items-center justify-between gap-3">
                      <div className="min-w-0">
                        <p className="text-xs font-semibold text-ivory">{slot.time_ist}</p>
                        <p className="text-[11px] text-lavender font-mono">{slot.slot_key}</p>
                      </div>
                      <StatusBadge status={slot.status} />
                    </div>
                  ))
                )}
              </div>
            </div>
          )}

          {(activeTab === 'all' || activeTab === 'moments' || activeTab === 'upcoming') && (
            <div className="rounded-2xl bg-[#1d1527] border border-white/10 overflow-hidden">
              <div className="p-4 bg-[#171020] border-b border-white/10 flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <Calendar size={15} className="text-amber-300" />
                  <h2 className="font-serif text-sm font-semibold text-ivory">
                    Upcoming Moments Queue ({data?.moment_daily?.schedule_time_ist ?? '09:00'} IST · Every {data?.moment_daily?.interval_days ?? 1}d)
                  </h2>
                </div>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={handleToggleMomentSchedule}
                    disabled={togglingMoment || !data?.moment_daily}
                    className={`px-2.5 py-1 rounded-lg text-[11px] font-medium border transition-colors ${
                      data?.moment_daily?.enabled
                        ? 'bg-emerald-500/20 text-emerald-300 border-emerald-500/40'
                        : 'bg-white/5 text-lavender border-white/15'
                    }`}
                  >
                    {togglingMoment ? 'Saving…' : data?.moment_daily?.enabled ? 'Active' : 'Paused'}
                  </button>
                  <button
                    type="button"
                    onClick={handleRunMomentNow}
                    disabled={runningMomentNow}
                    className="px-2.5 py-1 rounded-lg bg-[#6e3455] text-white text-[11px] font-medium hover:opacity-90 disabled:opacity-50"
                  >
                    {runningMomentNow ? 'Running…' : 'Generate Next Now'}
                  </button>
                </div>
              </div>
              <div className="divide-y divide-white/5">
                {upcomingMoments.length === 0 ? (
                  <p className="p-4 text-xs text-lavender">No upcoming Moments drops scheduled yet.</p>
                ) : (
                  upcomingMoments.map((rel) => (
                    <div key={rel.id} className="p-3.5 flex items-center justify-between gap-3">
                      <div className="min-w-0">
                        <p className="text-xs font-semibold text-ivory truncate">{rel.title}</p>
                        <p className="text-[11px] text-lavender truncate">
                          {rel.release_ist} · {rel.required_plan} · {rel.category}
                        </p>
                      </div>
                      <StatusBadge status={rel.status} />
                    </div>
                  ))
                )}
              </div>
            </div>
          )}
        </div>
      )}

      {/* Generated Images & Job Run History (Discover & Moments) */}
      {(activeTab === 'all' || activeTab === 'discover' || activeTab === 'moments') && (
        <div className="rounded-2xl bg-[#1d1527] border border-white/10 overflow-hidden shadow-xl">
          <div className="p-4 bg-[#171020] border-b border-white/10 flex items-center justify-between">
            <div className="flex items-center gap-2">
              <CheckCircle2 size={15} className="text-emerald-300" />
              <h2 className="font-serif text-sm font-semibold text-ivory">
                Generated Job History &amp; Image Previews
              </h2>
            </div>
            <span className="text-[11px] font-mono text-lavender">
              {combinedRuns.length} items
            </span>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-[#140e1b] text-lavender font-mono text-[11px] border-b border-white/5">
                <tr>
                  <th className="p-4">Generated Image &amp; Title</th>
                  <th className="p-4">Section</th>
                  <th className="p-4">Time (IST)</th>
                  <th className="p-4">Provider</th>
                  <th className="p-4">Status</th>
                  <th className="p-4 text-right">Preview</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/5">
                {loading ? (
                  <tr>
                    <td colSpan={6} className="p-8 text-center text-lavender">
                      <RefreshCw className="animate-spin inline-block mr-2" size={16} />
                      Loading job history…
                    </td>
                  </tr>
                ) : combinedRuns.length === 0 ? (
                  <tr>
                    <td colSpan={6} className="p-8 text-center text-lavender">
                      No generated Discover or Moments jobs recorded yet.
                    </td>
                  </tr>
                ) : (
                  combinedRuns.map((run) => (
                    <tr key={`${run.section}-${run.id}`} className="hover:bg-white/5 transition-colors">
                      <td className="p-4">
                        <div className="flex items-center gap-3">
                          {run.image_url ? (
                            <button
                              type="button"
                              onClick={() => setPreviewRun(run)}
                              className="h-12 w-10 rounded-lg overflow-hidden border border-white/15 shrink-0 hover:opacity-90"
                              title="Click to view full image"
                            >
                              <img
                                src={run.image_url}
                                alt={run.title}
                                className="h-full w-full object-cover"
                              />
                            </button>
                          ) : (
                            <div className="h-12 w-10 rounded-lg bg-[#130f1a] border border-white/10 grid place-items-center text-lavender shrink-0">
                              <ImageIcon size={16} />
                            </div>
                          )}
                          <div className="min-w-0 max-w-xs">
                            <div className="font-semibold text-ivory truncate">{run.title}</div>
                            <div className="text-[11px] text-lavender truncate">{run.subtitle || run.id}</div>
                          </div>
                        </div>
                      </td>
                      <td className="p-4">
                        <span
                          className={`inline-flex px-2 py-0.5 rounded-full text-[10px] font-mono uppercase border ${
                            run.section === 'discover'
                              ? 'bg-purple-500/20 text-purple-300 border-purple-500/30'
                              : 'bg-champagne/20 text-champagne border-champagne/30'
                          }`}
                        >
                          {run.section}
                        </span>
                      </td>
                      <td className="p-4 font-mono text-lavender whitespace-nowrap">{run.created_ist || '—'}</td>
                      <td className="p-4 font-mono text-lavender">{run.provider_used || 'pixverse'}</td>
                      <td className="p-4">
                        <StatusBadge status={run.status} />
                      </td>
                      <td className="p-4 text-right">
                        {run.image_url ? (
                          <button
                            type="button"
                            onClick={() => setPreviewRun(run)}
                            className="px-2.5 py-1 rounded-lg bg-white/5 hover:bg-white/10 text-lavender hover:text-ivory text-xs border border-white/10 inline-flex items-center gap-1"
                          >
                            <Eye size={12} />
                            <span>View Image</span>
                          </button>
                        ) : (
                          <span className="text-[11px] text-lavender/50">No image</span>
                        )}
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Reminders Table */}
      {(activeTab === 'all' || activeTab === 'reminders') && (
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
                  data.reminders.map((rem) => (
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
                        <StatusBadge status={rem.status} />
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
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Image Preview Modal */}
      {previewRun && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4"
          role="dialog"
          aria-modal="true"
          aria-label={`Generated image preview: ${previewRun.title}`}
        >
          <div className="w-full max-w-lg rounded-2xl bg-[#1d1527] border border-white/15 overflow-hidden shadow-2xl">
            <div className="p-4 bg-[#171020] border-b border-white/10 flex items-center justify-between gap-3">
              <div className="min-w-0">
                <h3 className="font-serif text-base font-semibold text-ivory truncate">{previewRun.title}</h3>
                <p className="text-[11px] font-mono text-lavender">
                  {previewRun.section.toUpperCase()} · {previewRun.created_ist} · {previewRun.provider_used}
                </p>
              </div>
              <button
                type="button"
                onClick={() => setPreviewRun(null)}
                aria-label="Close image preview"
                className="p-1.5 rounded-lg bg-white/5 hover:bg-white/10 text-lavender hover:text-ivory"
              >
                <X size={16} />
              </button>
            </div>
            <div className="p-4 flex flex-col items-center gap-3">
              {previewRun.image_url && (
                <img
                  src={previewRun.image_url}
                  alt={previewRun.title}
                  className="max-h-[65vh] w-auto rounded-xl object-contain border border-white/10"
                />
              )}
              {previewRun.subtitle && (
                <p className="text-xs text-lavender text-center">{previewRun.subtitle}</p>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
