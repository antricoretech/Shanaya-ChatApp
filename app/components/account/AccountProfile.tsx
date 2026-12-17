'use client';

import Link from 'next/link';
import { FormEvent, useEffect, useState } from 'react';
import {
  Bell,
  Brain,
  CheckCircle2,
  Crown,
  Download,
  Eye,
  EyeOff,
  Flame,
  Heart,
  Image as ImageIcon,
  KeyRound,
  Languages,
  Laptop,
  Lock,
  LogOut,
  MessageSquare,
  ShieldCheck,
  Sparkles,
  Trash2,
  User as UserIcon,
} from 'lucide-react';
import { useAuth } from '../../../lib/auth-context';
import type { ApiModels, AccountUser } from '../../../lib/api/account-client';
import { Modal } from '../Modal';
import { AccountPrivateMemory } from './AccountPrivateMemory';

const QUICK_LANGUAGES: {
  code: ApiModels['PreferencesOutput']['language_preference'];
  label: string;
}[] = [
  { code: 'auto', label: 'Follow chat' },
  { code: 'hinglish', label: 'Hinglish' },
  { code: 'english', label: 'English' },
  { code: 'hindi', label: 'Hindi' },
];

export function AccountProfile() {
  const { user, transport, refresh, logout, clear } = useAuth();
  const [name, setName] = useState(user?.display_name ?? '');
  const [sessions, setSessions] = useState<ApiModels['SessionOutput'][]>([]);
  const [summary, setSummary] = useState<ApiModels['ProfileSummaryOutput'] | null>(null);
  const [notifications, setNotifications] = useState(false);
  const [defaultMode, setDefaultMode] =
    useState<ApiModels['PreferencesOutput']['default_conversation_mode']>('auto');
  const [languagePreference, setLanguagePreference] =
    useState<ApiModels['PreferencesOutput']['language_preference']>('auto');
  const [adultOptIn, setAdultOptIn] = useState(false);

  const [currentPwd, setCurrentPwd] = useState('');
  const [newPwd, setNewPwd] = useState('');
  const [showNewPwd, setShowNewPwd] = useState(false);

  const [password, setPassword] = useState('');
  const [confirmDisableMode, setConfirmDisableMode] = useState<'deactivate' | 'delete' | null>(null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');

  const perform = async (work: () => Promise<void>) => {
    setBusy(true);
    setError('');
    setMessage('');
    try {
      await work();
    } catch (reason) {
      if (!(reason instanceof DOMException && reason.name === 'AbortError')) {
        setError(reason instanceof Error ? reason.message : 'Please try again.');
      }
    } finally {
      setBusy(false);
    }
  };

  useEffect(() => {
    let active = true;
    void Promise.all([
      transport.request<ApiModels['SessionOutput'][]>('/auth/sessions'),
      transport.request<ApiModels['PreferencesOutput']>('/me/preferences'),
      transport.request<ApiModels['ProfileSummaryOutput']>('/me/summary').catch(() => null),
    ])
      .then(([items, prefs, sum]) => {
        if (!active) return;
        setSessions(items);
        setNotifications(prefs.release_notifications);
        setDefaultMode(prefs.default_conversation_mode);
        setLanguagePreference(prefs.language_preference);
        setAdultOptIn(Boolean(prefs.adult_intimacy_opt_in));
        if (sum) setSummary(sum);
      })
      .catch(reason => {
        if (active && !(reason instanceof DOMException && reason.name === 'AbortError')) {
          setError('Account controls could not be loaded. Refresh and try again.');
        }
      });
    return () => {
      active = false;
    };
  }, [transport]);

  if (!user) return null;

  const save = (event: FormEvent) => {
    event.preventDefault();
    void perform(async () => {
      await transport.request<AccountUser>('/me', {
        method: 'PATCH',
        body: { display_name: name } satisfies ApiModels['ProfileInput'],
      });
      await refresh();
      setMessage('Profile saved.');
    });
  };

  const submitPasswordChange = (event: FormEvent) => {
    event.preventDefault();
    void perform(async () => {
      const res = await transport.request<ApiModels['Accepted']>('/me/password', {
        method: 'POST',
        body: {
          current_password: currentPwd,
          new_password: newPwd,
        } satisfies ApiModels['ChangePasswordInput'],
      });
      setCurrentPwd('');
      setNewPwd('');
      setMessage(res.message);
      const updatedSessions = await transport
        .request<ApiModels['SessionOutput'][]>('/auth/sessions')
        .catch(() => null);
      if (updatedSessions) setSessions(updatedSessions);
    });
  };

  const executeDisable = (deletion: boolean) =>
    void perform(async () => {
      const result = await transport.request<ApiModels['AuthOutput']>('/auth/reauthenticate', {
        method: 'POST',
        body: { password } satisfies ApiModels['PasswordInput'],
      });
      transport.setCsrf(result.csrf_token);
      if (deletion) {
        await transport.request<ApiModels['DeletionStatusOutput']>('/me', { method: 'DELETE' });
      } else {
        await transport.request<void>('/me/deactivate', { method: 'POST' });
      }
      setPassword('');
      setConfirmDisableMode(null);
      clear(true);
    });

  const updatePreferences = (patch: Partial<ApiModels['PreferencesOutput']>) =>
    void perform(async () => {
      const result = await transport.request<ApiModels['PreferencesOutput']>('/me/preferences', {
        method: 'PATCH',
        body: {
          release_notifications: notifications,
          default_conversation_mode: defaultMode,
          language_preference: languagePreference,
          adult_intimacy_opt_in: adultOptIn,
          ...patch,
        },
      });
      setNotifications(result.release_notifications);
      setDefaultMode(result.default_conversation_mode);
      setLanguagePreference(result.language_preference);
      setAdultOptIn(Boolean(result.adult_intimacy_opt_in));
      setMessage('Preference saved.');
    });

  const downloadExport = () =>
    void perform(async () => {
      if (!password) throw new Error('Enter your current password to confirm the export.');
      const auth = await transport.request<ApiModels['AuthOutput']>('/auth/reauthenticate', {
        method: 'POST',
        body: { password },
      });
      transport.setCsrf(auth.csrf_token);
      const payload = await transport.request<Record<string, unknown>>('/me/export');
      const href = URL.createObjectURL(
        new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' })
      );
      const anchor = document.createElement('a');
      anchor.href = href;
      anchor.download = `shanaya-account-export-${new Date().toISOString().slice(0, 10)}.json`;
      anchor.click();
      URL.revokeObjectURL(href);
      setMessage('Your account export has been downloaded.');
    });

  const initial = (user.display_name || user.email || 'F').slice(0, 1).toUpperCase();
  const memberSince = summary?.member_since
    ? new Intl.DateTimeFormat('en-IN', { month: 'short', year: 'numeric' }).format(
        new Date(summary.member_since)
      )
    : null;

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      {/* Modern Profile Hero Card */}
      <section className="relative overflow-hidden rounded-[28px] border border-white/15 bg-gradient-to-br from-[#35223d] via-[#22192c] to-[#17131e] p-6 shadow-[0_24px_80px_rgba(0,0,0,0.45)] sm:p-8">
        <div className="pointer-events-none absolute -right-12 -top-12 h-56 w-56 rounded-full bg-[#C77D96]/15 blur-3xl" />
        <div className="relative z-10 flex flex-col gap-6 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-center gap-4">
            <div className="grid h-16 w-16 shrink-0 place-items-center rounded-2xl bg-gradient-to-br from-[#C77D96] to-[#D5AE78] font-serif text-3xl font-bold text-[#17131E] shadow-lg">
              {initial}
            </div>
            <div className="min-w-0 space-y-1">
              <div className="flex flex-wrap items-center gap-2">
                <h2 className="truncate font-serif text-3xl text-ivory sm:text-4xl">
                  {user.display_name}
                </h2>
                <span className="inline-flex items-center gap-1 rounded-full border border-emerald-400/30 bg-emerald-500/15 px-2.5 py-0.5 text-[11px] font-medium text-emerald-300">
                  <CheckCircle2 size={12} />
                  Verified
                </span>
              </div>
              <p className="truncate text-xs text-lavender">
                {user.email}
                {memberSince ? ` · Member since ${memberSince}` : ''}
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <span className="inline-flex items-center gap-1.5 rounded-full border border-champagne/35 bg-champagne/10 px-3.5 py-1.5 text-xs font-semibold text-champagne">
              <Crown size={14} />
              <span>{summary?.membership_tier ?? 'Member'}</span>
            </span>
            <Link
              href="/membership"
              className="rounded-full border border-white/15 bg-white/5 px-3.5 py-1.5 text-xs font-medium text-ivory transition hover:border-rose/50 hover:bg-white/10"
            >
              Manage plan →
            </Link>
          </div>
        </div>

        {/* Activity Stats Strip */}
        <div className="relative z-10 mt-6 grid grid-cols-2 gap-3 sm:grid-cols-4">
          <div className="rounded-2xl border border-white/10 bg-black/25 p-3.5 backdrop-blur-sm">
            <div className="flex items-center gap-1.5 text-[11px] text-lavender">
              <MessageSquare size={13} className="text-blush" />
              <span>Conversations</span>
            </div>
            <p className="mt-1 font-serif text-2xl text-ivory">{summary?.conversation_count ?? '—'}</p>
          </div>
          <div className="rounded-2xl border border-white/10 bg-black/25 p-3.5 backdrop-blur-sm">
            <div className="flex items-center gap-1.5 text-[11px] text-lavender">
              <ImageIcon size={13} className="text-champagne" />
              <span>Photos Unlocked</span>
            </div>
            <p className="mt-1 font-serif text-2xl text-ivory">
              {summary ? `${summary.photos_used}/${summary.photos_limit}` : '—'}
            </p>
          </div>
          <div className="rounded-2xl border border-white/10 bg-black/25 p-3.5 backdrop-blur-sm">
            <div className="flex items-center gap-1.5 text-[11px] text-lavender">
              <Heart size={13} className="text-rose" />
              <span>Favorites</span>
            </div>
            <p className="mt-1 font-serif text-2xl text-ivory">{summary?.favorite_count ?? '—'}</p>
          </div>
          <div className="rounded-2xl border border-white/10 bg-black/25 p-3.5 backdrop-blur-sm">
            <div className="flex items-center gap-1.5 text-[11px] text-lavender">
              <Brain size={13} className="text-emerald-300" />
              <span>Saved Memories</span>
            </div>
            <p className="mt-1 font-serif text-2xl text-ivory">{summary?.private_memory_count ?? '—'}</p>
          </div>
        </div>

        {/* Quick Section Jump Bar */}
        <nav className="relative z-10 mt-5 flex flex-wrap gap-2 border-t border-white/10 pt-4 text-xs">
          <a href="#profile-details" className="rounded-full border border-white/10 bg-white/5 px-3 py-1.5 text-ivory hover:border-rose/40">
            Personal Details
          </a>
          <a href="#profile-preferences" className="rounded-full border border-white/10 bg-white/5 px-3 py-1.5 text-ivory hover:border-rose/40">
            Companion &amp; Language
          </a>
          <a href="#profile-security" className="rounded-full border border-white/10 bg-white/5 px-3 py-1.5 text-ivory hover:border-rose/40">
            Password &amp; Sessions
          </a>
          <a href="#profile-privacy" className="rounded-full border border-white/10 bg-white/5 px-3 py-1.5 text-ivory hover:border-rose/40">
            Privacy &amp; Data
          </a>
        </nav>
      </section>

      {message && (
        <p
          role="status"
          className="rounded-2xl border border-emerald-400/30 bg-emerald-500/10 px-4 py-3 text-sm text-emerald-200 animate-chat-in"
        >
          {message}
        </p>
      )}
      {error && (
        <p
          role="alert"
          className="rounded-2xl border border-rose/35 bg-rose/10 px-4 py-3 text-sm text-[#f2a6ad] animate-chat-in"
        >
          {error}
        </p>
      )}

      <div className="grid gap-5 md:grid-cols-2">
        {/* Personal Details */}
        <form id="profile-details" onSubmit={save} className="panel space-y-4 p-6">
          <div className="flex items-center gap-2.5">
            <UserIcon size={18} className="text-blush" />
            <h3 className="font-serif text-2xl text-ivory">Personal details</h3>
          </div>
          <label className="block text-sm text-[#e4dae6]">
            Display name
            <input
              className="input mt-2"
              maxLength={30}
              required
              value={name}
              onChange={e => setName(e.target.value)}
            />
          </label>
          <div className="rounded-xl border border-white/10 bg-white/[0.02] px-3.5 py-2.5 text-xs text-lavender">
            Account Email (User ID): <span className="font-mono text-ivory">{user.email}</span>
          </div>
          <button className="btn btn-primary" disabled={busy}>
            Save profile
          </button>
        </form>

        {/* Conversation Preferences */}
        <section id="profile-preferences" className="panel space-y-4 p-6">
          <div className="flex items-center gap-2.5">
            <Sparkles size={18} className="text-champagne" />
            <h3 className="font-serif text-2xl text-ivory">Conversation preferences</h3>
          </div>

          <div className="space-y-2">
            <span className="flex items-center gap-1.5 text-xs font-medium text-lavender">
              <Languages size={13} className="text-blush" />
              Quick language preset
            </span>
            <div className="flex flex-wrap gap-1.5">
              {QUICK_LANGUAGES.map(item => (
                <button
                  key={item.code}
                  type="button"
                  disabled={busy}
                  onClick={() => updatePreferences({ language_preference: item.code })}
                  className={`rounded-full border px-3 py-1 text-xs transition ${
                    languagePreference === item.code
                      ? 'border-[#C77D96] bg-[#C77D96] font-semibold text-[#17131E]'
                      : 'border-white/15 bg-white/[0.03] text-ivory hover:border-rose/40'
                  }`}
                >
                  {item.label}
                </button>
              ))}
            </div>
          </div>

          <label className="block text-sm">
            Default conversation mode
            <select
              className="input mt-2"
              value={defaultMode}
              disabled={busy}
              onChange={e =>
                updatePreferences({
                  default_conversation_mode:
                    e.target.value as ApiModels['PreferencesOutput']['default_conversation_mode'],
                })
              }
            >
              <option value="auto">Auto</option>
              <option value="romantic">Romantic</option>
              <option value="sensual_romance">Sensual Romance</option>
              <option value="adult_intimacy" disabled={!adultOptIn}>
                Adult Intimacy (18+){!adultOptIn ? ' — Opt-in required below' : ''}
              </option>
              <option value="playful">Playful</option>
              <option value="deep_connection">Deep Connection</option>
            </select>
          </label>

          <label className="block text-sm">
            Preferred language
            <select
              className="input mt-2"
              value={languagePreference}
              disabled={busy}
              onChange={e =>
                updatePreferences({
                  language_preference:
                    e.target.value as ApiModels['PreferencesOutput']['language_preference'],
                })
              }
            >
              <option value="auto">Follow the conversation</option>
              <option value="english">English</option>
              <option value="hindi">Hindi</option>
              <option value="hinglish">Hinglish</option>
              <option value="gujarati">Gujarati</option>
              <option value="marathi">Marathi</option>
              <option value="punjabi">Punjabi</option>
              <option value="bengali">Bengali</option>
              <option value="tamil">Tamil</option>
              <option value="telugu">Telugu</option>
              <option value="urdu">Urdu</option>
              <option value="spanish">Spanish</option>
              <option value="french">French</option>
              <option value="german">German</option>
              <option value="portuguese">Portuguese</option>
              <option value="arabic">Arabic</option>
            </select>
          </label>

          <label className="flex cursor-pointer items-start gap-3 rounded-xl border border-white/10 bg-charcoal/50 p-3 text-sm">
            <input
              type="checkbox"
              checked={adultOptIn}
              disabled={busy}
              onChange={e =>
                updatePreferences({
                  adult_intimacy_opt_in: e.target.checked,
                  ...(e.target.checked
                    ? {}
                    : defaultMode === 'adult_intimacy'
                    ? { default_conversation_mode: 'auto' }
                    : {}),
                })
              }
              className="mt-1 accent-[#C77D96]"
            />
            <div>
              <span className="inline-flex items-center gap-1.5 font-medium text-ivory">
                <Flame size={14} className="text-rose" />
                Adult Intimacy Mode (18+)
              </span>
              <p className="muted mt-1 text-xs leading-5">
                Permits consensual adult relationship and intimacy discussions within companion roleplay. Can be turned off at any time.
              </p>
            </div>
          </label>

          <label className="flex cursor-pointer items-center gap-3 text-sm">
            <input
              type="checkbox"
              checked={notifications}
              disabled={busy}
              onChange={e => updatePreferences({ release_notifications: e.target.checked })}
              className="accent-[#C77D96]"
            />
            <span className="inline-flex items-center gap-1.5">
              <Bell size={14} className="text-champagne" />
              Release notifications
            </span>
          </label>
        </section>

        {/* Security & Password Change */}
        <section id="profile-security" className="panel space-y-5 p-6">
          <div className="flex items-center gap-2.5">
            <KeyRound size={18} className="text-rose" />
            <h3 className="font-serif text-2xl text-ivory">Security &amp; password</h3>
          </div>

          <form onSubmit={submitPasswordChange} className="space-y-3 border-b border-white/10 pb-5">
            <label className="block text-xs text-lavender">
              Current password
              <input
                className="input mt-1.5"
                type="password"
                required
                value={currentPwd}
                onChange={e => setCurrentPwd(e.target.value)}
                autoComplete="current-password"
              />
            </label>
            <label className="block text-xs text-lavender">
              New password (min 8 characters)
              <div className="relative mt-1.5">
                <input
                  className="input !pr-11"
                  type={showNewPwd ? 'text' : 'password'}
                  required
                  minLength={8}
                  maxLength={128}
                  value={newPwd}
                  onChange={e => setNewPwd(e.target.value)}
                  autoComplete="new-password"
                />
                <button
                  type="button"
                  aria-label={showNewPwd ? 'Hide new password' : 'Show new password'}
                  onClick={() => setShowNewPwd(prev => !prev)}
                  className="absolute right-2.5 top-1/2 -translate-y-1/2 rounded-lg p-1.5 text-lavender hover:text-ivory"
                >
                  {showNewPwd ? <EyeOff size={15} /> : <Eye size={15} />}
                </button>
              </div>
            </label>
            <button
              type="submit"
              disabled={busy || !currentPwd || newPwd.length < 8}
              className="btn btn-outline text-xs"
            >
              Update password
            </button>
          </form>

          <div className="space-y-3">
            <h4 className="flex items-center gap-2 text-sm font-semibold text-ivory">
              <Laptop size={15} className="text-champagne" />
              Active sessions ({sessions.length})
            </h4>
            <div className="space-y-2.5">
              {sessions.map(session => (
                <div
                  key={session.id}
                  className="flex items-center justify-between gap-3 rounded-xl border border-white/10 bg-white/[0.02] px-3 py-2.5 text-xs"
                >
                  <p>
                    <span className="font-medium text-ivory">
                      {session.is_current ? 'This device (Current)' : 'Other active session'}
                    </span>
                    <span className="muted block text-[11px]">
                      Started {new Date(session.created_at).toLocaleString()}
                    </span>
                  </p>
                  {!session.is_current && (
                    <button
                      className="text-xs font-medium text-blush hover:underline"
                      disabled={busy}
                      onClick={() =>
                        void perform(async () => {
                          await transport.request<void>(`/auth/sessions/${session.id}`, {
                            method: 'DELETE',
                          });
                          setSessions(previous => previous.filter(item => item.id !== session.id));
                        })
                      }
                    >
                      Revoke
                    </button>
                  )}
                </div>
              ))}
            </div>
            <div className="flex flex-wrap gap-3 pt-1">
              <button
                className="btn btn-outline inline-flex items-center gap-1.5 text-xs"
                disabled={busy}
                onClick={() => void perform(() => logout())}
              >
                <LogOut size={14} />
                Sign out
              </button>
              <button
                className="text-xs text-blush hover:underline"
                disabled={busy}
                onClick={() => void perform(() => logout(true))}
              >
                Sign out all sessions
              </button>
            </div>
          </div>
        </section>

        {/* Private Memory */}
        <AccountPrivateMemory />

        {/* Privacy & Account Controls */}
        <section id="profile-privacy" className="panel space-y-4 p-6 md:col-span-2">
          <div className="flex items-center gap-2.5">
            <ShieldCheck size={18} className="text-emerald-300" />
            <h3 className="font-serif text-2xl text-ivory">Privacy &amp; account controls</h3>
          </div>
          <p className="muted text-xs leading-6">
            Export a complete JSON copy of your profile, preferences, conversations, saved memories, and unlocks, or deactivate/delete your account. Confirm your current password below before running a sensitive action.
          </p>
          <div className="grid gap-4 sm:grid-cols-[1fr_auto] sm:items-end">
            <label className="block text-sm">
              Confirm current password
              <input
                className="input mt-2"
                type="password"
                autoComplete="current-password"
                value={password}
                onChange={e => setPassword(e.target.value)}
                maxLength={128}
              />
            </label>
            <div className="flex flex-wrap items-center gap-3">
              <button
                className="btn btn-outline inline-flex items-center gap-1.5"
                disabled={busy || !password}
                onClick={() => void downloadExport()}
              >
                <Download size={15} />
                Download my data
              </button>
              <button
                disabled={busy || !password}
                className="rounded-xl border border-white/15 px-4 py-2.5 text-xs font-medium text-blush transition hover:bg-white/5 disabled:opacity-40"
                onClick={() => setConfirmDisableMode('deactivate')}
              >
                Deactivate account
              </button>
              <button
                disabled={busy || !password}
                className="inline-flex items-center gap-1.5 rounded-xl border border-rose/35 bg-rose/10 px-4 py-2.5 text-xs font-medium text-[#f2a6ad] transition hover:bg-rose/20 disabled:opacity-40"
                onClick={() => setConfirmDisableMode('delete')}
              >
                <Trash2 size={14} />
                Delete account
              </button>
            </div>
          </div>
        </section>
      </div>

      <Modal
        open={confirmDisableMode !== null}
        title={confirmDisableMode === 'delete' ? 'Delete account permanently?' : 'Deactivate account?'}
        onClose={() => setConfirmDisableMode(null)}
        className="max-w-md p-6"
      >
        <div className="space-y-4 pt-3">
          <div className="flex items-center gap-2.5 text-rose">
            <Lock size={18} />
            <h3 className="font-serif text-2xl text-ivory">
              {confirmDisableMode === 'delete' ? 'Delete account permanently?' : 'Deactivate account?'}
            </h3>
          </div>
          <p className="muted text-xs leading-relaxed">
            {confirmDisableMode === 'delete'
              ? 'Primary account data is queued for permanent removal within 24 hours and all active sessions will be revoked immediately.'
              : 'All active sessions will be revoked, while your conversations and profile data are retained if you decide to reactivate later.'}
          </p>
          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={() => setConfirmDisableMode(null)}
              className="btn btn-outline text-xs"
            >
              Cancel
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={() => executeDisable(confirmDisableMode === 'delete')}
              className="btn btn-primary text-xs"
            >
              {confirmDisableMode === 'delete' ? 'Confirm Delete' : 'Confirm Deactivate'}
            </button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
