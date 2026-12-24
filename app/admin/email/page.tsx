'use client';

import React, { useCallback, useEffect, useState } from 'react';
import {
  Activity,
  CheckCircle2,
  Download,
  FileCode,
  Mail,
  RefreshCw,
  RotateCcw,
  Send,
  Server,
  Smartphone,
  Monitor,
  XCircle,
} from 'lucide-react';
import { adminFetch } from '../../../lib/admin-client';

type EmailTab = 'overview' | 'smtp' | 'logs' | 'templates';

export default function AdminEmailPage() {
  const [tab, setTab] = useState<EmailTab>('overview');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  const [overview, setOverview] = useState<any>(null);
  const [smtpConfig, setSmtpConfig] = useState<any>(null);
  const [smtpForm, setSmtpForm] = useState({
    host: '',
    port: '465',
    encryption: 'ssl',
    username: '',
    password: '',
    sender_email: '',
    sender_name: 'Shanaya',
  });
  const [showSmtpPassword, setShowSmtpPassword] = useState(false);
  const [savingSmtp, setSavingSmtp] = useState(false);
  const [diagResult, setDiagResult] = useState<any>(null);
  const [testRecipient, setTestRecipient] = useState('');

  const [logs, setLogs] = useState<any[]>([]);
  const [logStatus, setLogStatus] = useState('');
  const [logSearch, setLogSearch] = useState('');

  const [templates, setTemplates] = useState<any[]>([]);
  const [selectedKey, setSelectedKey] = useState('');
  const [editSubject, setEditSubject] = useState('');
  const [editHtml, setEditHtml] = useState('');
  const [editText, setEditText] = useState('');
  const [previewHtml, setPreviewHtml] = useState('');
  const [previewMode, setPreviewMode] = useState<'desktop' | 'mobile'>('desktop');
  const [versions, setVersions] = useState<any[]>([]);
  const [tplTestEmail, setTplTestEmail] = useState('');

  const loadTab = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      if (tab === 'overview') {
        setOverview(await adminFetch('/email/overview'));
      } else if (tab === 'smtp') {
        const cfg = await adminFetch<any>('/email/smtp-config');
        setSmtpConfig(cfg);
        setSmtpForm({
          host: cfg.host || '',
          port: String(cfg.port ?? 465),
          encryption: cfg.encryption || 'ssl',
          username: cfg.username || '',
          password: '',
          sender_email: cfg.sender_email || '',
          sender_name: cfg.sender_name || 'Shanaya',
        });
      } else if (tab === 'logs') {
        const params = new URLSearchParams({ limit: '100' });
        if (logStatus) params.set('status', logStatus);
        if (logSearch.trim()) params.set('search', logSearch.trim());
        setLogs(await adminFetch(`/email/logs?${params.toString()}`));
      } else if (tab === 'templates') {
        const list = await adminFetch<any[]>('/email/templates');
        setTemplates(list);
        const first = list.find((t) => t.template_key === selectedKey) ?? list[0];
        if (first) {
          setSelectedKey(first.template_key);
          setEditSubject(first.subject);
          setEditHtml(first.html_body);
          setEditText(first.text_body);
          const prev = await adminFetch<any>(`/email/templates/${first.template_key}/preview`, {
            method: 'POST',
            body: JSON.stringify({}),
          });
          setPreviewHtml(prev.html_body);
          setVersions(await adminFetch<any[]>(`/email/templates/${first.template_key}/versions`));
        }
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load email management data');
    } finally {
      setLoading(false);
    }
  }, [tab, logStatus, logSearch, selectedKey]);

  useEffect(() => {
    void loadTab();
  }, [loadTab]);

  const selectTemplate = async (tpl: any) => {
    setSelectedKey(tpl.template_key);
    setEditSubject(tpl.subject);
    setEditHtml(tpl.html_body);
    setEditText(tpl.text_body);
    setNotice('');
    setError('');
    try {
      const prev = await adminFetch<any>(`/email/templates/${tpl.template_key}/preview`, {
        method: 'POST',
        body: JSON.stringify({}),
      });
      setPreviewHtml(prev.html_body);
      setVersions(await adminFetch<any[]>(`/email/templates/${tpl.template_key}/versions`));
    } catch {
      // ignore preview error
    }
  };

  const handleSaveTemplate = async () => {
    if (!selectedKey) return;
    setError('');
    setNotice('');
    try {
      await adminFetch(`/email/templates/${selectedKey}`, {
        method: 'PUT',
        body: JSON.stringify({
          subject: editSubject,
          html_body: editHtml,
          text_body: editText,
        }),
      });
      setNotice('Email template saved.');
      void loadTab();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to save template');
    }
  };

  const handleRestoreTemplate = async () => {
    if (!selectedKey) return;
    setError('');
    setNotice('');
    try {
      await adminFetch(`/email/templates/${selectedKey}/restore`, { method: 'POST' });
      setNotice('Default template restored.');
      void loadTab();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to restore template');
    }
  };

  const handleSendTemplateTest = async () => {
    if (!selectedKey || !tplTestEmail.trim()) return;
    setError('');
    setNotice('');
    try {
      const res = await adminFetch<any>(`/email/templates/${selectedKey}/send-test`, {
        method: 'POST',
        body: JSON.stringify({ recipient: tplTestEmail.trim() }),
      });
      if (res.ok) setNotice(`Test email accepted (${res.status}).`);
      else setError(res.failure_reason || 'Test email failed.');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to send test email');
    }
  };

  const tabs: { key: EmailTab; label: string; icon: React.ComponentType<{ className?: string }> }[] = [
    { key: 'overview', label: 'Overview & Quota', icon: Activity },
    { key: 'smtp', label: 'SMTP & Diagnostics', icon: Server },
    { key: 'logs', label: 'Delivery Logs', icon: Mail },
    { key: 'templates', label: 'Email Templates', icon: FileCode },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="font-serif text-2xl font-semibold text-neutral-900 dark:text-neutral-100">
            Email &amp; SMTP Management
          </h1>
          <p className="mt-1 text-sm text-neutral-500">
            Manage transactional SMTP delivery, daily sending limits, logs, and branded email templates.
          </p>
        </div>
        <button
          onClick={() => void loadTab()}
          className="inline-flex items-center gap-1.5 rounded-lg border border-neutral-200 bg-white px-3 py-2 text-xs font-medium hover:bg-neutral-50 dark:border-neutral-700 dark:bg-neutral-900"
        >
          <RefreshCw className="h-3.5 w-3.5" />
          Refresh
        </button>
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

      {loading ? (
        <div className="rounded-xl border border-neutral-200 bg-white p-8 text-center text-xs text-neutral-500 dark:border-neutral-800 dark:bg-neutral-900">
          Loading email data...
        </div>
      ) : tab === 'overview' && overview ? (
        <div className="space-y-6">
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <div className="rounded-xl border border-neutral-200 bg-white p-4 dark:border-neutral-800 dark:bg-neutral-900">
              <p className="text-[11px] text-neutral-500">SMTP Status</p>
              <p className="mt-1 font-serif text-xl font-semibold">
                {overview.health.configured ? 'Configured' : 'Not Configured'}
              </p>
            </div>
            <div className="rounded-xl border border-neutral-200 bg-white p-4 dark:border-neutral-800 dark:bg-neutral-900">
              <p className="text-[11px] text-neutral-500">24h Success Rate</p>
              <p className="mt-1 font-serif text-xl font-semibold">{overview.health.success_rate_24h}%</p>
            </div>
            <div className="rounded-xl border border-neutral-200 bg-white p-4 dark:border-neutral-800 dark:bg-neutral-900">
              <p className="text-[11px] text-neutral-500">Sent Today / Quota</p>
              <p className="mt-1 font-serif text-xl font-semibold">
                {overview.health.usage.sent_today} / {overview.health.usage.unlimited ? 'Unlimited' : overview.health.usage.daily_quota}
              </p>
            </div>
            <div className="rounded-xl border border-neutral-200 bg-white p-4 dark:border-neutral-800 dark:bg-neutral-900">
              <p className="text-[11px] text-neutral-500">Outbox Queue</p>
              <p className="mt-1 font-serif text-xl font-semibold">{overview.health.queued_outbox}</p>
            </div>
          </div>

          <div className="rounded-xl border border-neutral-200 bg-white p-5 dark:border-neutral-800 dark:bg-neutral-900">
            <div className="flex items-center justify-between text-xs">
              <span className="font-semibold">
                {overview.health.usage.unlimited
                  ? 'Daily Quota: Unlimited (no restriction)'
                  : `Daily Quota Usage (${overview.health.usage.usage_percent}%)`}
              </span>
              <span className="text-neutral-500">
                {overview.health.usage.unlimited
                  ? `Sent today: ${overview.health.usage.sent_today}`
                  : `Reserved for Password Resets: ${overview.health.usage.reserved_reset_quota}`}
              </span>
            </div>
            {!overview.health.usage.unlimited && (
              <div className="mt-2.5 h-3 w-full overflow-hidden rounded-full bg-neutral-100 dark:bg-neutral-800">
                <div
                  className={`h-full transition-all ${
                    overview.health.usage.usage_percent >= 90
                      ? 'bg-rose-500'
                      : overview.health.usage.usage_percent >= 70
                      ? 'bg-amber-500'
                      : 'bg-emerald-500'
                  }`}
                  style={{ width: `${Math.min(100, overview.health.usage.usage_percent)}%` }}
                />
              </div>
            )}
          </div>
        </div>
      ) : tab === 'smtp' && smtpConfig ? (
        <div className="grid gap-6 lg:grid-cols-2">
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              setSavingSmtp(true);
              setError('');
              setNotice('');
              try {
                const payload: Record<string, unknown> = {
                  host: smtpForm.host.trim(),
                  port: Number(smtpForm.port),
                  encryption: smtpForm.encryption,
                  username: smtpForm.username.trim(),
                  sender_email: smtpForm.sender_email.trim(),
                  sender_name: smtpForm.sender_name.trim(),
                };
                if (smtpForm.password.trim()) {
                  payload.password = smtpForm.password.trim();
                }
                const updated = await adminFetch<any>('/email/smtp-config', {
                  method: 'PATCH',
                  body: JSON.stringify(payload),
                });
                setSmtpConfig(updated);
                setSmtpForm((prev) => ({ ...prev, password: '' }));
                setNotice('SMTP configuration saved securely (encrypted in database).');
              } catch (err) {
                setError(err instanceof Error ? err.message : 'Failed to save SMTP configuration');
              } finally {
                setSavingSmtp(false);
              }
            }}
            className="space-y-4 rounded-xl border border-neutral-200 bg-white p-5 dark:border-neutral-800 dark:bg-neutral-900"
          >
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold">SMTP Mailbox Configuration</h3>
              <span className="text-[11px] font-medium text-neutral-500">
                Password: {smtpConfig.password_configured ? 'Encrypted & Set' : 'Not set'}
              </span>
            </div>
            <div className="grid gap-3 sm:grid-cols-2">
              <label className="block text-xs">
                <span className="font-medium">SMTP Host</span>
                <input
                  required
                  value={smtpForm.host}
                  onChange={(e) => setSmtpForm({ ...smtpForm, host: e.target.value })}
                  placeholder="quietchat.in"
                  className="mt-1 w-full rounded-lg border border-neutral-200 bg-white px-3 py-2 text-xs dark:border-neutral-700 dark:bg-neutral-950"
                />
              </label>
              <div className="grid grid-cols-2 gap-2">
                <label className="block text-xs">
                  <span className="font-medium">Port</span>
                  <input
                    required
                    type="number"
                    min={1}
                    max={65535}
                    value={smtpForm.port}
                    onChange={(e) => setSmtpForm({ ...smtpForm, port: e.target.value })}
                    className="mt-1 w-full rounded-lg border border-neutral-200 bg-white px-3 py-2 text-xs dark:border-neutral-700 dark:bg-neutral-950"
                  />
                </label>
                <label className="block text-xs">
                  <span className="font-medium">Encryption</span>
                  <select
                    value={smtpForm.encryption}
                    onChange={(e) => setSmtpForm({ ...smtpForm, encryption: e.target.value })}
                    className="mt-1 w-full rounded-lg border border-neutral-200 bg-white px-2.5 py-2 text-xs dark:border-neutral-700 dark:bg-neutral-950"
                  >
                    <option value="ssl">SSL/TLS (465)</option>
                    <option value="starttls">STARTTLS (587)</option>
                    <option value="none">None (Local)</option>
                  </select>
                </label>
              </div>
              <label className="block text-xs">
                <span className="font-medium">SMTP Username</span>
                <input
                  value={smtpForm.username}
                  onChange={(e) => setSmtpForm({ ...smtpForm, username: e.target.value })}
                  placeholder="shanaya@quietchat.in"
                  className="mt-1 w-full rounded-lg border border-neutral-200 bg-white px-3 py-2 text-xs dark:border-neutral-700 dark:bg-neutral-950"
                />
              </label>
              <label className="block text-xs">
                <span className="font-medium">SMTP Password</span>
                <div className="relative mt-1">
                  <input
                    type={showSmtpPassword ? 'text' : 'password'}
                    value={smtpForm.password}
                    onChange={(e) => setSmtpForm({ ...smtpForm, password: e.target.value })}
                    placeholder={smtpConfig.password_configured ? '•••••••• (unchanged)' : 'Enter mailbox password'}
                    className="w-full rounded-lg border border-neutral-200 bg-white px-3 py-2 pr-14 text-xs dark:border-neutral-700 dark:bg-neutral-950"
                  />
                  <button
                    type="button"
                    onClick={() => setShowSmtpPassword((prev) => !prev)}
                    className="absolute right-2 top-1/2 -translate-y-1/2 text-[11px] font-medium text-neutral-500 hover:text-neutral-800"
                  >
                    {showSmtpPassword ? 'Hide' : 'Show'}
                  </button>
                </div>
              </label>
              <label className="block text-xs">
                <span className="font-medium">Sender Email</span>
                <input
                  required
                  type="email"
                  value={smtpForm.sender_email}
                  onChange={(e) => setSmtpForm({ ...smtpForm, sender_email: e.target.value })}
                  placeholder="shanaya@quietchat.in"
                  className="mt-1 w-full rounded-lg border border-neutral-200 bg-white px-3 py-2 text-xs dark:border-neutral-700 dark:bg-neutral-950"
                />
              </label>
              <label className="block text-xs">
                <span className="font-medium">Sender Name</span>
                <input
                  required
                  value={smtpForm.sender_name}
                  onChange={(e) => setSmtpForm({ ...smtpForm, sender_name: e.target.value })}
                  placeholder="Shanaya"
                  className="mt-1 w-full rounded-lg border border-neutral-200 bg-white px-3 py-2 text-xs dark:border-neutral-700 dark:bg-neutral-950"
                />
              </label>
            </div>
            <div className="flex flex-wrap gap-2 pt-2">
              <button
                type="submit"
                disabled={savingSmtp}
                className="rounded-lg bg-[#8f3f5c] px-4 py-1.5 text-xs font-semibold text-white hover:brightness-110 disabled:opacity-50"
              >
                {savingSmtp ? 'Saving...' : 'Save SMTP Settings'}
              </button>
              <button
                type="button"
                onClick={async () => {
                  setDiagResult(await adminFetch('/email/smtp/test-connection', { method: 'POST' }));
                }}
                className="rounded-lg border border-neutral-300 px-3 py-1.5 text-xs font-medium hover:bg-neutral-50 dark:border-neutral-700"
              >
                Test Connection &amp; TLS
              </button>
              <button
                type="button"
                onClick={async () => {
                  setDiagResult(await adminFetch('/email/smtp/test-auth', { method: 'POST' }));
                }}
                className="rounded-lg border border-neutral-300 px-3 py-1.5 text-xs font-medium hover:bg-neutral-50 dark:border-neutral-700"
              >
                Test Authentication
              </button>
            </div>
            {diagResult && (
              <pre className="overflow-x-auto rounded-lg bg-neutral-950 p-3 text-[11px] text-neutral-100">
                {JSON.stringify(diagResult, null, 2)}
              </pre>
            )}
          </form>

          <div className="space-y-4 rounded-xl border border-neutral-200 bg-white p-5 dark:border-neutral-800 dark:bg-neutral-900">
            <h3 className="text-sm font-semibold">Send Test Email</h3>
            <p className="text-xs text-neutral-500">
              Dispatch a live diagnostic email through the configured SMTP server to verify end-to-end delivery.
            </p>
            <div className="flex gap-2">
              <input
                type="email"
                value={testRecipient}
                onChange={(e) => setTestRecipient(e.target.value)}
                placeholder="recipient@example.com"
                className="flex-1 rounded-lg border border-neutral-200 bg-white px-3 py-2 text-xs dark:border-neutral-700 dark:bg-neutral-950"
              />
              <button
                onClick={async () => {
                  if (!testRecipient.trim()) return;
                  setError('');
                  setNotice('');
                  try {
                    const res = await adminFetch<any>('/email/smtp/send-test', {
                      method: 'POST',
                      body: JSON.stringify({ recipient: testRecipient.trim() }),
                    });
                    if (res.ok) setNotice(`Test email accepted (${res.message_id ?? 'ok'}).`);
                    else setError(res.failure_reason || 'Test email failed.');
                  } catch (err) {
                    setError(err instanceof Error ? err.message : 'Test send failed');
                  }
                }}
                className="inline-flex items-center gap-1.5 rounded-lg bg-[#8f3f5c] px-4 py-2 text-xs font-semibold text-white hover:brightness-110"
              >
                <Send className="h-3.5 w-3.5" />
                Send Test
              </button>
            </div>
          </div>
        </div>
      ) : tab === 'logs' ? (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap items-center gap-2">
              <input
                type="text"
                value={logSearch}
                onChange={(e) => setLogSearch(e.target.value)}
                placeholder="Search recipient or subject..."
                className="rounded-lg border border-neutral-200 bg-white px-3 py-2 text-xs dark:border-neutral-700 dark:bg-neutral-900"
              />
              <select
                value={logStatus}
                onChange={(e) => setLogStatus(e.target.value)}
                className="rounded-lg border border-neutral-200 bg-white px-3 py-2 text-xs dark:border-neutral-700 dark:bg-neutral-900"
              >
                <option value="">All statuses</option>
                <option value="accepted">Accepted</option>
                <option value="queued">Queued</option>
                <option value="failed">Failed</option>
                <option value="expired">Expired</option>
                <option value="rate_limited">Rate Limited</option>
              </select>
              <button
                onClick={() => void loadTab()}
                className="rounded-lg bg-neutral-900 px-3 py-2 text-xs font-medium text-white dark:bg-neutral-100 dark:text-neutral-900"
              >
                Filter
              </button>
            </div>
            <a
              href="/api/v1/admin/email/logs/export"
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
                  <th className="px-4 py-3">Type</th>
                  <th className="px-4 py-3">Recipient</th>
                  <th className="px-4 py-3">Subject</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-neutral-200 dark:divide-neutral-800">
                {logs.map((row) => (
                  <tr key={row.id}>
                    <td className="px-4 py-2.5 font-mono text-[11px]">{new Date(row.created_at).toLocaleString()}</td>
                    <td className="px-4 py-2.5 font-mono text-[11px]">{row.email_type}</td>
                    <td className="px-4 py-2.5">{row.recipient_email}</td>
                    <td className="px-4 py-2.5">{row.subject}</td>
                    <td className="px-4 py-2.5">
                      {row.status === 'accepted' ? (
                        <span className="inline-flex items-center gap-1 text-emerald-600"><CheckCircle2 className="h-3.5 w-3.5" /> Accepted</span>
                      ) : row.status === 'failed' ? (
                        <span className="inline-flex items-center gap-1 text-rose-600" title={row.failure_reason}><XCircle className="h-3.5 w-3.5" /> Failed</span>
                      ) : (
                        <span>{row.status}</span>
                      )}
                    </td>
                    <td className="px-4 py-2.5">
                      {row.status === 'failed' && (
                        <button
                          onClick={async () => {
                            try {
                              await adminFetch(`/email/logs/${row.id}/retry`, { method: 'POST' });
                              void loadTab();
                            } catch (err) {
                              setError(err instanceof Error ? err.message : 'Retry failed');
                            }
                          }}
                          className="rounded border border-neutral-300 px-2 py-1 text-[11px] hover:bg-neutral-50"
                        >
                          Retry
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
                {logs.length === 0 && (
                  <tr><td colSpan={6} className="px-4 py-6 text-center text-neutral-500">No email logs found.</td></tr>
                )}
              </tbody>
            </table>
          </div>
        </div>
      ) : tab === 'templates' ? (
        <div className="grid gap-6 lg:grid-cols-[240px_1fr]">
          <div className="space-y-1.5 rounded-xl border border-neutral-200 bg-white p-3 dark:border-neutral-800 dark:bg-neutral-900">
            <p className="px-2 pb-1 text-[11px] font-semibold uppercase tracking-wider text-neutral-400">
              Templates ({templates.length})
            </p>
            {templates.map((tpl) => (
              <button
                key={tpl.template_key}
                onClick={() => void selectTemplate(tpl)}
                className={`w-full rounded-lg px-3 py-2 text-left text-xs transition ${
                  selectedKey === tpl.template_key
                    ? 'bg-[#8f3f5c] font-semibold text-white'
                    : 'hover:bg-neutral-100 dark:hover:bg-neutral-800'
                }`}
              >
                <div>{tpl.name}</div>
                <div className={`text-[10px] ${selectedKey === tpl.template_key ? 'text-white/80' : 'text-neutral-500'}`}>
                  {tpl.template_key}
                </div>
              </button>
            ))}
          </div>

          <div className="space-y-4 rounded-xl border border-neutral-200 bg-white p-5 dark:border-neutral-800 dark:bg-neutral-900">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="text-sm font-semibold">Edit Template: {selectedKey}</h3>
              <div className="flex items-center gap-2">
                <button
                  onClick={handleRestoreTemplate}
                  className="inline-flex items-center gap-1 rounded-lg border border-neutral-300 px-3 py-1.5 text-xs hover:bg-neutral-50 dark:border-neutral-700"
                >
                  <RotateCcw className="h-3.5 w-3.5" />
                  Restore Default
                </button>
                <button
                  onClick={handleSaveTemplate}
                  className="rounded-lg bg-[#8f3f5c] px-4 py-1.5 text-xs font-semibold text-white hover:brightness-110"
                >
                  Save Template
                </button>
              </div>
            </div>

            <label className="block text-xs">
              <span className="font-medium">Subject Line</span>
              <input
                value={editSubject}
                onChange={(e) => setEditSubject(e.target.value)}
                className="mt-1 w-full rounded-lg border border-neutral-200 bg-white px-3 py-2 text-xs dark:border-neutral-700 dark:bg-neutral-950"
              />
            </label>

            <div className="grid gap-4 lg:grid-cols-2">
              <label className="block text-xs">
                <span className="font-medium">HTML Body</span>
                <textarea
                  rows={10}
                  value={editHtml}
                  onChange={(e) => setEditHtml(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-neutral-200 bg-white p-3 font-mono text-[11px] dark:border-neutral-700 dark:bg-neutral-950"
                />
              </label>
              <label className="block text-xs">
                <span className="font-medium">Plain Text Body</span>
                <textarea
                  rows={10}
                  value={editText}
                  onChange={(e) => setEditText(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-neutral-200 bg-white p-3 font-mono text-[11px] dark:border-neutral-700 dark:bg-neutral-950"
                />
              </label>
            </div>

            <div className="space-y-2 border-t border-neutral-200 pt-4 dark:border-neutral-800">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-xs font-semibold">Live Preview</span>
                <div className="flex items-center gap-2">
                  <button
                    onClick={() => setPreviewMode('desktop')}
                    className={`inline-flex items-center gap-1 rounded px-2.5 py-1 text-xs ${previewMode === 'desktop' ? 'bg-neutral-900 text-white' : 'border border-neutral-300'}`}
                  >
                    <Monitor className="h-3.5 w-3.5" /> Desktop
                  </button>
                  <button
                    onClick={() => setPreviewMode('mobile')}
                    className={`inline-flex items-center gap-1 rounded px-2.5 py-1 text-xs ${previewMode === 'mobile' ? 'bg-neutral-900 text-white' : 'border border-neutral-300'}`}
                  >
                    <Smartphone className="h-3.5 w-3.5" /> Mobile
                  </button>
                </div>
              </div>
              <div className="flex justify-center rounded-xl bg-neutral-100 p-4 dark:bg-neutral-950">
                <iframe
                  title="Email Template Preview"
                  srcDoc={previewHtml}
                  className={`h-[420px] rounded-lg border border-neutral-300 bg-white transition-all ${
                    previewMode === 'mobile' ? 'w-[375px]' : 'w-full'
                  }`}
                />
              </div>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-3 border-t border-neutral-200 pt-4 dark:border-neutral-800">
              <div className="flex items-center gap-2">
                <input
                  type="email"
                  value={tplTestEmail}
                  onChange={(e) => setTplTestEmail(e.target.value)}
                  placeholder="Send template test to..."
                  className="rounded-lg border border-neutral-200 bg-white px-3 py-1.5 text-xs dark:border-neutral-700 dark:bg-neutral-950"
                />
                <button
                  onClick={handleSendTemplateTest}
                  className="inline-flex items-center gap-1 rounded-lg border border-neutral-300 px-3 py-1.5 text-xs font-medium hover:bg-neutral-50"
                >
                  <Send className="h-3.5 w-3.5" /> Send Test
                </button>
              </div>
              <span className="text-[11px] text-neutral-500">
                Saved versions: {versions.length}
              </span>
            </div>
          </div>
        </div>
      ) : null}
    </div>
  );
}
