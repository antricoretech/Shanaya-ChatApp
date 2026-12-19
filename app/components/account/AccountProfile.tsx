'use client';

import Link from 'next/link';
import { FormEvent, useEffect, useState } from 'react';
import {
  CheckCircle2,
  Crown,
  Eye,
  EyeOff,
  Heart,
  Image as ImageIcon,
  KeyRound,
  Laptop,
  Lock,
  LogOut,
  MessageSquare,
  Palette,
  ShieldCheck,
  Trash2,
  User as UserIcon,
  Video,
} from 'lucide-react';
import { useAuth } from '../../../lib/auth-context';
import { FollowShanayaCard } from '../FollowShanayaCard';
import type { ApiModels, AccountUser } from '../../../lib/api/account-client';
import { Modal } from '../Modal';

export function AccountProfile() {
  const { user, transport, refresh, logout, clear } = useAuth();
  const [name, setName] = useState(user?.display_name ?? '');
  const [sessions, setSessions] = useState<ApiModels['SessionOutput'][]>([]);
  const [summary, setSummary] = useState<ApiModels['ProfileSummaryOutput'] | null>(null);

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
      transport.request<ApiModels['ProfileSummaryOutput']>('/me/summary').catch(() => null),
    ])
      .then(([items, sum]) => {
        if (!active) return;
        setSessions(items);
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

  const initial = (user.display_name || user.email || 'F').slice(0, 1).toUpperCase();
  const memberSince = summary?.member_since
    ? new Intl.DateTimeFormat('en-IN', { month: 'short', year: 'numeric' }).format(
        new Date(summary.member_since)
      )
    : null;

  return (
    <div className="w-full space-y-4 sm:space-y-5">
      {/* Profile Hero Card */}
      <section className="relative overflow-hidden rounded-[24px] border border-border bg-gradient-to-br from-raised via-surface to-bg p-4 shadow-glow sm:p-5">
        <div className="pointer-events-none absolute -right-12 -top-12 h-48 w-48 rounded-full bg-accent/15 blur-3xl" />
        <div className="relative z-10 flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-center gap-3.5">
            <div className="grid h-14 w-14 shrink-0 place-items-center rounded-2xl bg-accent font-serif text-2xl font-bold text-on-accent shadow-lg">
              {initial}
            </div>
            <div className="min-w-0 space-y-0.5">
              <div className="flex flex-wrap items-center gap-2">
                <h2 className="truncate font-serif text-2xl text-ivory sm:text-3xl">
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
              className="rounded-full border border-border bg-surface px-3.5 py-1.5 text-xs font-medium text-text transition hover:border-accent hover:bg-raised/60"
            >
              Manage plan →
            </Link>
          </div>
        </div>

        {/* Activity Stats Strip */}
        <div className="relative z-10 mt-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
          <div className="rounded-2xl border border-border bg-surface/80 p-3 backdrop-blur-sm">
            <div className="flex items-center gap-1.5 text-[11px] text-lavender">
              <MessageSquare size={13} className="text-blush" />
              <span>Conversations</span>
            </div>
            <p className="mt-0.5 font-serif text-xl text-ivory">{summary?.conversation_count ?? '—'}</p>
          </div>
          <div className="rounded-2xl border border-border bg-surface/80 p-3 backdrop-blur-sm">
            <div className="flex items-center gap-1.5 text-[11px] text-lavender">
              <ImageIcon size={13} className="text-champagne" />
              <span>Photos Unlocked</span>
            </div>
            <p className="mt-0.5 font-serif text-xl text-ivory">
              {summary ? `${summary.photos_used}/${summary.photos_limit}` : '—'}
            </p>
          </div>
          <div className="rounded-2xl border border-border bg-surface/80 p-3 backdrop-blur-sm">
            <div className="flex items-center gap-1.5 text-[11px] text-lavender">
              <Video size={13} className="text-emerald-300" />
              <span>Videos Unlocked</span>
            </div>
            <p className="mt-0.5 font-serif text-xl text-ivory">
              {summary ? `${summary.videos_used}/${summary.videos_limit}` : '—'}
            </p>
          </div>
          <div className="rounded-2xl border border-border bg-surface/80 p-3 backdrop-blur-sm">
            <div className="flex items-center gap-1.5 text-[11px] text-lavender">
              <Heart size={13} className="text-rose" />
              <span>Favorites</span>
            </div>
            <p className="mt-0.5 font-serif text-xl text-ivory">{summary?.favorite_count ?? '—'}</p>
          </div>
        </div>

        {/* Quick Section Jump Bar */}
        <nav className="relative z-10 mt-4 flex flex-wrap gap-2 border-t border-border pt-3 text-xs">
          <Link href="/profile/appearance" className="rounded-full border border-accent/40 bg-selected/60 px-3 py-1.5 font-medium text-accent hover:border-accent">
            <span className="inline-flex items-center gap-1.5"><Palette size={13} /> Appearance</span>
          </Link>
          <a href="#profile-details" className="rounded-full border border-border bg-surface px-3 py-1.5 text-text hover:border-accent">
            Personal Details
          </a>
          <a href="#profile-security" className="rounded-full border border-border bg-surface px-3 py-1.5 text-text hover:border-accent">
            Password &amp; Sessions
          </a>
          <a href="#profile-privacy" className="rounded-full border border-border bg-surface px-3 py-1.5 text-text hover:border-accent">
            Privacy &amp; Account Controls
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
          className="rounded-2xl border border-rose/35 bg-rose/10 px-4 py-3 text-sm text-danger animate-chat-in"
        >
          {error}
        </p>
      )}

      <div className="grid gap-3.5 sm:gap-4 md:grid-cols-2">
        {/* Personal Details */}
        <form id="profile-details" onSubmit={save} className="panel flex flex-col justify-between gap-4 p-4 sm:p-5">
          <div className="space-y-3">
            <div className="flex items-center gap-2.5">
              <UserIcon size={18} className="text-blush" />
              <h3 className="font-serif text-xl sm:text-2xl text-ivory">Personal details</h3>
            </div>
            <label className="block text-sm text-text">
              Display name
              <input
                className="input mt-1.5"
                maxLength={30}
                required
                value={name}
                onChange={e => setName(e.target.value)}
              />
            </label>
            <div className="rounded-xl border border-border bg-bg/60 px-3.5 py-2.5 text-xs text-lavender">
              Account Email (User ID): <span className="font-mono text-ivory">{user.email}</span>
            </div>
          </div>
          <button className="btn btn-primary w-fit" disabled={busy}>
            Save profile
          </button>
        </form>

        {/* Security & Password Change */}
        <section id="profile-security" className="panel space-y-4 p-4 sm:p-5">
          <div className="flex items-center gap-2.5">
            <KeyRound size={18} className="text-rose" />
            <h3 className="font-serif text-2xl text-ivory">Security &amp; password</h3>
          </div>

          <form onSubmit={submitPasswordChange} className="space-y-3 border-b border-border pb-5">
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
                  className="flex items-center justify-between gap-3 rounded-xl border border-border bg-bg/60 px-3 py-2.5 text-xs"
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

        {/* Privacy & Account Controls */}
        <section id="profile-privacy" className="panel space-y-3 p-4 sm:p-5 md:col-span-2">
          <div className="flex items-center gap-2.5">
            <ShieldCheck size={18} className="text-emerald-300" />
            <h3 className="font-serif text-xl sm:text-2xl text-ivory">Privacy &amp; account controls</h3>
          </div>
          <p className="muted text-xs leading-6">
            Deactivating your account revokes active sessions while retaining your profile for reactivation. Deleting your account permanently removes your primary data and revokes access immediately. Confirm your current password below before continuing.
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
                disabled={busy || !password}
                className="rounded-xl border border-border px-4 py-2.5 text-xs font-medium text-accent transition hover:bg-raised/60 disabled:opacity-40"
                onClick={() => setConfirmDisableMode('deactivate')}
              >
                Deactivate account
              </button>
              <button
                disabled={busy || !password}
                className="inline-flex items-center gap-1.5 rounded-xl border border-rose/35 bg-rose/10 px-4 py-2.5 text-xs font-medium text-danger transition hover:bg-rose/20 disabled:opacity-40"
                onClick={() => setConfirmDisableMode('delete')}
              >
                <Trash2 size={14} />
                Delete account
              </button>
            </div>
          </div>
        </section>
      </div>

      <div className="grid gap-3.5 sm:gap-4 md:grid-cols-2">
        <FollowShanayaCard />
        <section className="panel flex flex-col justify-between gap-3 p-4 sm:p-5">
          <div className="space-y-1.5">
            <p className="text-[10px] font-medium uppercase tracking-[0.18em] text-accent">
              Service &amp; Policies
            </p>
            <h3 className="font-serif text-xl font-semibold text-text">
              Legal &amp; Support
            </h3>
            <p className="text-xs leading-relaxed text-muted">
              Shanaya is a private digital entertainment and companion experience offering personalized conversations and curated visual Moments. Review our policies and support channels below.
            </p>
          </div>
          <div className="flex flex-wrap gap-2 text-xs">
            <Link href="/legal" className="rounded-xl border border-border bg-bg px-3 py-2 font-medium text-text hover:border-accent">
              Legal Center
            </Link>
            <Link href="/legal/terms" className="rounded-xl border border-border bg-bg px-3 py-2 font-medium text-text hover:border-accent">
              Terms
            </Link>
            <Link href="/legal/privacy" className="rounded-xl border border-border bg-bg px-3 py-2 font-medium text-text hover:border-accent">
              Privacy
            </Link>
            <Link href="/legal/refund-policy" className="rounded-xl border border-border bg-bg px-3 py-2 font-medium text-text hover:border-accent">
              Refund Policy
            </Link>
            <Link href="/legal/support" className="rounded-xl border border-border bg-bg px-3 py-2 font-medium text-text hover:border-accent">
              Support
            </Link>
            <Link href="/legal/about" className="rounded-xl border border-border bg-bg px-3 py-2 font-medium text-text hover:border-accent">
              About Shanaya
            </Link>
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
