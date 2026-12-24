'use client';

import React, { useCallback, useEffect, useState } from 'react';
import {
  Activity,
  CheckCircle2,
  KeyRound,
  Laptop,
  RefreshCw,
  ShieldAlert,
  Sliders,
  Users,
  XCircle,
} from 'lucide-react';
import { adminFetch } from '../../../lib/admin-client';

type TabKey = 'overview' | 'otp' | 'logins' | 'resets' | 'events' | 'sessions' | 'settings';

export default function AdminAuthenticationPage() {
  const [tab, setTab] = useState<TabKey>('overview');
  const [range, setRange] = useState<'today' | '7d' | '30d'>('30d');
  const [searchEmail, setSearchEmail] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  const [overview, setOverview] = useState<any>(null);
  const [otpRows, setOtpRows] = useState<any[]>([]);
  const [loginRows, setLoginRows] = useState<any[]>([]);
  const [resetRows, setResetRows] = useState<any[]>([]);
  const [eventRows, setEventRows] = useState<any[]>([]);
  const [sessionRows, setSessionRows] = useState<any[]>([]);
  const [settingsForm, setSettingsForm] = useState<any>(null);
  const [savingSettings, setSavingSettings] = useState(false);

  const loadTab = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const qEmail = searchEmail.trim() ? `&email=${encodeURIComponent(searchEmail.trim())}` : '';
      if (tab === 'overview') {
        setOverview(await adminFetch(`/authentication/overview?range=${range}`));
      } else if (tab === 'otp') {
        setOtpRows(await adminFetch(`/authentication/otp-activity?limit=100${qEmail}`));
      } else if (tab === 'logins') {
        setLoginRows(await adminFetch(`/authentication/login-activity?limit=100${qEmail}`));
      } else if (tab === 'resets') {
        setResetRows(await adminFetch(`/authentication/password-resets?limit=100${qEmail}`));
      } else if (tab === 'events') {
        setEventRows(await adminFetch(`/authentication/security-events?limit=100${qEmail}`));
      } else if (tab === 'sessions') {
        setSessionRows(await adminFetch(`/authentication/sessions?limit=100${qEmail}`));
      } else if (tab === 'settings') {
        setSettingsForm(await adminFetch(`/authentication/settings`));
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load authentication data');
    } finally {
      setLoading(false);
    }
  }, [tab, range, searchEmail]);

  useEffect(() => {
    void loadTab();
  }, [loadTab]);

  const handleRevokeSession = async (id: string) => {
    try {
      await adminFetch(`/authentication/sessions/${id}/revoke`, { method: 'POST' });
      setNotice('Session revoked.');
      void loadTab();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to revoke session');
    }
  };

  const handleSaveSettings = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!settingsForm) return;
    setSavingSettings(true);
    setError('');
    setNotice('');
    try {
      const updated = await adminFetch('/authentication/settings', {
        method: 'PATCH',
        body: JSON.stringify({
          email_verification_required: Boolean(settingsForm.email_verification_required),
          otp_expiry_seconds: Number(settingsForm.otp_expiry_seconds),
          otp_resend_cooldown_seconds: Number(settingsForm.otp_resend_cooldown_seconds),
          otp_max_attempts: Number(settingsForm.otp_max_attempts),
          otp_max_requests_per_hour: Number(settingsForm.otp_max_requests_per_hour),
          login_max_failures: Number(settingsForm.login_max_failures),
          remember_me_seconds: Number(settingsForm.remember_me_seconds),
          send_welcome_email: Boolean(settingsForm.send_welcome_email),
          existing_user_verify_reminder: Boolean(settingsForm.existing_user_verify_reminder),
          email_daily_quota: Number(settingsForm.email_daily_quota),
          email_quota_reserved_reset: Number(settingsForm.email_quota_reserved_reset),
        }),
      });
      setSettingsForm(updated);
      setNotice('Authentication & OTP settings updated.');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to save settings');
    } finally {
      setSavingSettings(false);
    }
  };

  const tabs: { key: TabKey; label: string; icon: React.ComponentType<{ className?: string }> }[] = [
    { key: 'overview', label: 'Overview', icon: Activity },
    { key: 'otp', label: 'OTP Activity', icon: KeyRound },
    { key: 'logins', label: 'Login Activity', icon: Users },
    { key: 'resets', label: 'Password Resets', icon: RefreshCw },
    { key: 'events', label: 'Security Events', icon: ShieldAlert },
    { key: 'sessions', label: 'Active Sessions', icon: Laptop },
    { key: 'settings', label: 'Auth Settings', icon: Sliders },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="font-serif text-2xl font-semibold text-neutral-900 dark:text-neutral-100">
            Authentication Management
          </h1>
          <p className="mt-1 text-sm text-neutral-500">
            Monitor registrations, 6-digit OTP challenges, logins, sessions, and security controls.
          </p>
        </div>
        <div className="flex items-center gap-2">
          {tab === 'overview' && (
            <select
              value={range}
              onChange={(e) => setRange(e.target.value as 'today' | '7d' | '30d')}
              className="rounded-lg border border-neutral-200 bg-white px-3 py-2 text-xs font-medium dark:border-neutral-700 dark:bg-neutral-900"
            >
              <option value="today">Today</option>
              <option value="7d">Last 7 days</option>
              <option value="30d">Last 30 days</option>
            </select>
          )}
          <button
            onClick={() => void loadTab()}
            className="inline-flex items-center gap-1.5 rounded-lg border border-neutral-200 bg-white px-3 py-2 text-xs font-medium hover:bg-neutral-50 dark:border-neutral-700 dark:bg-neutral-900"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </button>
        </div>
      </div>

      <div className="flex flex-wrap gap-1.5 border-b border-neutral-200 pb-2 dark:border-neutral-800">
        {tabs.map((item) => {
          const Icon = item.icon;
          const active = tab === item.key;
          return (
            <button
              key={item.key}
              onClick={() => setTab(item.key)}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition ${
                active
                  ? 'bg-[#8f3f5c] text-white'
                  : 'text-neutral-600 hover:bg-neutral-100 dark:text-neutral-300 dark:hover:bg-neutral-800'
              }`}
            >
              <Icon className="h-3.5 w-3.5" />
              {item.label}
            </button>
          );
        })}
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

      {tab !== 'overview' && tab !== 'settings' && (
        <div className="flex items-center gap-3">
          <input
            type="text"
            value={searchEmail}
            onChange={(e) => setSearchEmail(e.target.value)}
            placeholder="Filter by email..."
            className="w-full max-w-xs rounded-lg border border-neutral-200 bg-white px-3 py-2 text-xs dark:border-neutral-700 dark:bg-neutral-900"
          />
          <button
            onClick={() => void loadTab()}
            className="rounded-lg bg-neutral-900 px-3 py-2 text-xs font-medium text-white dark:bg-neutral-100 dark:text-neutral-900"
          >
            Search
          </button>
        </div>
      )}

      {loading ? (
        <div className="rounded-xl border border-neutral-200 bg-white p-8 text-center text-xs text-neutral-500 dark:border-neutral-800 dark:bg-neutral-900">
          Loading authentication data...
        </div>
      ) : tab === 'overview' && overview ? (
        <div className="space-y-6">
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-5">
            {[
              { label: 'Total Users', value: overview.metrics.total_users },
              { label: 'Verified Users', value: overview.metrics.verified_users },
              { label: 'Unverified Users', value: overview.metrics.unverified_users },
              { label: 'Suspended Users', value: overview.metrics.suspended_users },
              { label: 'Pending Regs', value: overview.metrics.pending_registrations },
              { label: 'New Regs Today', value: overview.metrics.new_registrations_today },
              { label: 'Completion Rate', value: `${overview.metrics.registration_completion_rate}%` },
              { label: 'OTPs Sent / Verified', value: `${overview.metrics.otp_total} / ${overview.metrics.otp_verified}` },
              { label: 'Logins OK / Failed', value: `${overview.metrics.login_success} / ${overview.metrics.login_failed}` },
              { label: 'Active Sessions', value: overview.metrics.active_sessions },
            ].map((card) => (
              <div
                key={card.label}
                className="rounded-xl border border-neutral-200 bg-white p-4 dark:border-neutral-800 dark:bg-neutral-900"
              >
                <p className="text-[11px] font-medium text-neutral-500">{card.label}</p>
                <p className="mt-1 font-serif text-xl font-semibold text-neutral-900 dark:text-neutral-100">
                  {card.value}
                </p>
              </div>
            ))}
          </div>

          <div className="grid gap-4 lg:grid-cols-2">
            <div className="rounded-xl border border-neutral-200 bg-white p-5 dark:border-neutral-800 dark:bg-neutral-900">
              <h3 className="text-sm font-semibold">7-Day Authentication Trend</h3>
              <div className="mt-4 space-y-2.5">
                {(overview.trend ?? []).map((day: any) => (
                  <div key={day.date} className="grid grid-cols-[64px_1fr_auto] items-center gap-3 text-xs">
                    <span className="text-neutral-500">{day.date}</span>
                    <div className="flex h-2.5 overflow-hidden rounded-full bg-neutral-100 dark:bg-neutral-800">
                      <div
                        className="bg-[#8f3f5c]"
                        style={{ width: `${Math.min(100, (day.otps || 0) * 10)}%` }}
                        title={`OTPs: ${day.otps}`}
                      />
                    </div>
                    <span className="font-mono text-[11px] text-neutral-600 dark:text-neutral-300">
                      {day.registrations} reg · {day.otps} otp · {day.logins} login
                    </span>
                  </div>
                ))}
              </div>
            </div>

            <div className="rounded-xl border border-neutral-200 bg-white p-5 dark:border-neutral-800 dark:bg-neutral-900">
              <h3 className="text-sm font-semibold">Registration Conversion Funnel</h3>
              <div className="mt-4 space-y-3">
                {(overview.funnel ?? []).map((f: any) => (
                  <div key={f.stage} className="flex items-center justify-between rounded-lg bg-neutral-50 px-3.5 py-2.5 text-xs dark:bg-neutral-800/60">
                    <span>{f.stage}</span>
                    <span className="font-mono font-semibold">{f.count}</span>
                  </div>
                ))}
                <div className="flex items-center justify-between rounded-lg bg-neutral-50 px-3.5 py-2.5 text-xs dark:bg-neutral-800/60">
                  <span>Password Resets (Requested / Completed)</span>
                  <span className="font-mono font-semibold">
                    {overview.metrics.reset_requested} / {overview.metrics.reset_completed}
                  </span>
                </div>
              </div>
            </div>
          </div>
        </div>
      ) : tab === 'otp' ? (
        <div className="overflow-x-auto rounded-xl border border-neutral-200 bg-white dark:border-neutral-800 dark:bg-neutral-900">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-neutral-200 bg-neutral-50 text-neutral-500 dark:border-neutral-800 dark:bg-neutral-800/50">
              <tr>
                <th className="px-4 py-3">Time</th>
                <th className="px-4 py-3">Email</th>
                <th className="px-4 py-3">Purpose</th>
                <th className="px-4 py-3">Delivery</th>
                <th className="px-4 py-3">Attempts</th>
                <th className="px-4 py-3">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-neutral-200 dark:divide-neutral-800">
              {otpRows.map((row) => (
                <tr key={row.id}>
                  <td className="px-4 py-2.5 font-mono text-[11px]">{new Date(row.created_at).toLocaleString()}</td>
                  <td className="px-4 py-2.5">{row.email}</td>
                  <td className="px-4 py-2.5">{row.purpose}</td>
                  <td className="px-4 py-2.5">{row.delivery_status}</td>
                  <td className="px-4 py-2.5">{row.attempt_count}/{row.max_attempts}</td>
                  <td className="px-4 py-2.5">
                    {row.verified_at ? (
                      <span className="inline-flex items-center gap-1 text-emerald-600"><CheckCircle2 className="h-3.5 w-3.5" /> Verified</span>
                    ) : row.revoked_at ? (
                      <span className="text-neutral-500">Revoked</span>
                    ) : (
                      <span className="text-amber-600">Pending/Expired</span>
                    )}
                  </td>
                </tr>
              ))}
              {otpRows.length === 0 && (
                <tr><td colSpan={6} className="px-4 py-6 text-center text-neutral-500">No OTP activity found.</td></tr>
              )}
            </tbody>
          </table>
        </div>
      ) : tab === 'logins' ? (
        <div className="overflow-x-auto rounded-xl border border-neutral-200 bg-white dark:border-neutral-800 dark:bg-neutral-900">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-neutral-200 bg-neutral-50 text-neutral-500 dark:border-neutral-800 dark:bg-neutral-800/50">
              <tr>
                <th className="px-4 py-3">Time</th>
                <th className="px-4 py-3">User</th>
                <th className="px-4 py-3">Outcome</th>
                <th className="px-4 py-3">IP Hash</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-neutral-200 dark:divide-neutral-800">
              {loginRows.map((row) => (
                <tr key={row.id}>
                  <td className="px-4 py-2.5 font-mono text-[11px]">{new Date(row.created_at).toLocaleString()}</td>
                  <td className="px-4 py-2.5">{row.email}</td>
                  <td className="px-4 py-2.5">
                    {row.event_type === 'login_success' ? (
                      <span className="inline-flex items-center gap-1 text-emerald-600"><CheckCircle2 className="h-3.5 w-3.5" /> Success</span>
                    ) : (
                      <span className="inline-flex items-center gap-1 text-rose-600"><XCircle className="h-3.5 w-3.5" /> {row.event_type}</span>
                    )}
                  </td>
                  <td className="px-4 py-2.5 font-mono text-[11px]">{row.ip_hash ?? '—'}</td>
                </tr>
              ))}
              {loginRows.length === 0 && (
                <tr><td colSpan={4} className="px-4 py-6 text-center text-neutral-500">No login activity found.</td></tr>
              )}
            </tbody>
          </table>
        </div>
      ) : tab === 'resets' ? (
        <div className="overflow-x-auto rounded-xl border border-neutral-200 bg-white dark:border-neutral-800 dark:bg-neutral-900">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-neutral-200 bg-neutral-50 text-neutral-500 dark:border-neutral-800 dark:bg-neutral-800/50">
              <tr>
                <th className="px-4 py-3">Requested</th>
                <th className="px-4 py-3">Email</th>
                <th className="px-4 py-3">Delivery</th>
                <th className="px-4 py-3">OTP Verified</th>
                <th className="px-4 py-3">Password Reset</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-neutral-200 dark:divide-neutral-800">
              {resetRows.map((row) => (
                <tr key={row.id}>
                  <td className="px-4 py-2.5 font-mono text-[11px]">{new Date(row.created_at).toLocaleString()}</td>
                  <td className="px-4 py-2.5">{row.email}</td>
                  <td className="px-4 py-2.5">{row.delivery_status}</td>
                  <td className="px-4 py-2.5">{row.otp_verified_at ? new Date(row.otp_verified_at).toLocaleString() : '—'}</td>
                  <td className="px-4 py-2.5">{row.reset_completed_at ? new Date(row.reset_completed_at).toLocaleString() : 'Pending'}</td>
                </tr>
              ))}
              {resetRows.length === 0 && (
                <tr><td colSpan={5} className="px-4 py-6 text-center text-neutral-500">No password resets found.</td></tr>
              )}
            </tbody>
          </table>
        </div>
      ) : tab === 'events' ? (
        <div className="overflow-x-auto rounded-xl border border-neutral-200 bg-white dark:border-neutral-800 dark:bg-neutral-900">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-neutral-200 bg-neutral-50 text-neutral-500 dark:border-neutral-800 dark:bg-neutral-800/50">
              <tr>
                <th className="px-4 py-3">Time</th>
                <th className="px-4 py-3">User</th>
                <th className="px-4 py-3">Event</th>
                <th className="px-4 py-3">Risk Delta</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-neutral-200 dark:divide-neutral-800">
              {eventRows.map((row) => (
                <tr key={row.id}>
                  <td className="px-4 py-2.5 font-mono text-[11px]">{new Date(row.created_at).toLocaleString()}</td>
                  <td className="px-4 py-2.5">{row.email}</td>
                  <td className="px-4 py-2.5 font-medium">{row.event_type}</td>
                  <td className="px-4 py-2.5">{row.risk_delta}</td>
                </tr>
              ))}
              {eventRows.length === 0 && (
                <tr><td colSpan={4} className="px-4 py-6 text-center text-neutral-500">No security events found.</td></tr>
              )}
            </tbody>
          </table>
        </div>
      ) : tab === 'sessions' ? (
        <div className="overflow-x-auto rounded-xl border border-neutral-200 bg-white dark:border-neutral-800 dark:bg-neutral-900">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-neutral-200 bg-neutral-50 text-neutral-500 dark:border-neutral-800 dark:bg-neutral-800/50">
              <tr>
                <th className="px-4 py-3">User</th>
                <th className="px-4 py-3">Last Seen</th>
                <th className="px-4 py-3">Expires</th>
                <th className="px-4 py-3">Remember Me</th>
                <th className="px-4 py-3">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-neutral-200 dark:divide-neutral-800">
              {sessionRows.map((row) => (
                <tr key={row.id}>
                  <td className="px-4 py-2.5">{row.email}</td>
                  <td className="px-4 py-2.5 font-mono text-[11px]">{new Date(row.last_seen_at).toLocaleString()}</td>
                  <td className="px-4 py-2.5 font-mono text-[11px]">{new Date(row.expires_at).toLocaleString()}</td>
                  <td className="px-4 py-2.5">{row.remember_me ? 'Yes (30d)' : 'Standard'}</td>
                  <td className="px-4 py-2.5">
                    <button
                      onClick={() => void handleRevokeSession(row.id)}
                      className="rounded border border-rose-300 px-2.5 py-1 text-[11px] font-medium text-rose-600 hover:bg-rose-50"
                    >
                      Revoke
                    </button>
                  </td>
                </tr>
              ))}
              {sessionRows.length === 0 && (
                <tr><td colSpan={5} className="px-4 py-6 text-center text-neutral-500">No active sessions found.</td></tr>
              )}
            </tbody>
          </table>
        </div>
      ) : tab === 'settings' && settingsForm ? (
        <form onSubmit={handleSaveSettings} className="max-w-2xl space-y-4 rounded-xl border border-neutral-200 bg-white p-6 dark:border-neutral-800 dark:bg-neutral-900">
          <h3 className="text-sm font-semibold">Authentication, OTP &amp; Quota Policies</h3>
          <div className="grid gap-4 sm:grid-cols-2">
            {[
              { key: 'otp_expiry_seconds', label: 'OTP Expiry (seconds)', min: 60, max: 1800 },
              { key: 'otp_resend_cooldown_seconds', label: 'Resend Cooldown (seconds)', min: 15, max: 300 },
              { key: 'otp_max_attempts', label: 'Max OTP Verification Attempts', min: 3, max: 10 },
              { key: 'otp_max_requests_per_hour', label: 'Max OTP Requests / Hour', min: 1, max: 20 },
              { key: 'login_max_failures', label: 'Max Failed Logins (15m)', min: 3, max: 30 },
              { key: 'remember_me_seconds', label: 'Remember Me Duration (sec)', min: 86400, max: 7776000 },
              { key: 'email_daily_quota', label: 'Daily Email Quota (0 = Unlimited)', min: 0, max: 1000000 },
              { key: 'email_quota_reserved_reset', label: 'Reserved Reset Quota', min: 0, max: 5000 },
            ].map((field) => (
              <label key={field.key} className="block text-xs">
                <span className="font-medium text-neutral-700 dark:text-neutral-300">{field.label}</span>
                <input
                  type="number"
                  min={field.min}
                  max={field.max}
                  value={settingsForm[field.key] ?? ''}
                  onChange={(e) => setSettingsForm({ ...settingsForm, [field.key]: e.target.value })}
                  className="mt-1 w-full rounded-lg border border-neutral-200 bg-white px-3 py-2 text-xs dark:border-neutral-700 dark:bg-neutral-950"
                />
              </label>
            ))}
          </div>
          <div className="space-y-2 pt-2 text-xs">
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={Boolean(settingsForm.email_verification_required)}
                onChange={(e) => setSettingsForm({ ...settingsForm, email_verification_required: e.target.checked })}
              />
              <span>Require email OTP verification for new registrations</span>
            </label>
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={Boolean(settingsForm.send_welcome_email)}
                onChange={(e) => setSettingsForm({ ...settingsForm, send_welcome_email: e.target.checked })}
              />
              <span>Send branded welcome email upon registration completion</span>
            </label>
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={Boolean(settingsForm.existing_user_verify_reminder)}
                onChange={(e) => setSettingsForm({ ...settingsForm, existing_user_verify_reminder: e.target.checked })}
              />
              <span>Show verification reminder banner to existing unverified users</span>
            </label>
          </div>
          <button
            type="submit"
            disabled={savingSettings}
            className="rounded-lg bg-[#8f3f5c] px-4 py-2 text-xs font-semibold text-white hover:brightness-110 disabled:opacity-50"
          >
            {savingSettings ? 'Saving...' : 'Save Settings'}
          </button>
        </form>
      ) : null}
    </div>
  );
}
