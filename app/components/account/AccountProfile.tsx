'use client';

import Link from 'next/link';
import { FormEvent, useEffect, useState } from 'react';
import {
  CheckCircle2,
  ChevronRight,
  Coins,
  Crown,
  Eye,
  EyeOff,
  FileText,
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
import { OtpInput } from './OtpInput';

export function AccountProfile() {
  const { user, transport, refresh, logout, clear } = useAuth();
  const [name, setName] = useState(user?.display_name ?? '');
  const [sessions, setSessions] = useState<ApiModels['SessionOutput'][]>([]);
  const [summary, setSummary] = useState<ApiModels['ProfileSummaryOutput'] | null>(null);

  const [currentPwd, setCurrentPwd] = useState('');
  const [newPwd, setNewPwd] = useState('');
  const [showNewPwd, setShowNewPwd] = useState(false);

  const [verifyOtpStep, setVerifyOtpStep] = useState<'idle' | 'otp'>('idle');
  const [verifyOtpCode, setVerifyOtpCode] = useState('');
  const [changeEmailStep, setChangeEmailStep] = useState<'idle' | 'request' | 'otp'>('idle');
  const [newEmailInput, setNewEmailInput] = useState('');
  const [emailChangePassword, setEmailChangePassword] = useState('');
  const [emailChangeOtp, setEmailChangeOtp] = useState('');

  const [password, setPassword] = useState('');
  const [confirmDisableMode, setConfirmDisableMode] = useState<'deactivate' | 'delete' | null>(null);
  const [activeSheet, setActiveSheet] = useState<'details' | 'security' | 'privacy' | null>(null);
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
      {/* Option 2: Editorial VIP Member Pass */}
      <section className="relative overflow-hidden rounded-[26px] border border-[#5A2442]/40 bg-gradient-to-br from-[#2B1826] via-[#462038] to-[#5A2442] p-5 text-[#FCF2F0] shadow-glow sm:p-6">
        <div className="pointer-events-none absolute -right-12 -top-12 h-48 w-48 rounded-full bg-[#D5AE78]/15 blur-3xl" />
        <div className="relative z-10 flex items-center justify-between gap-2 pb-4">
          <span className="inline-flex items-center gap-1.5 text-xs font-semibold uppercase tracking-[0.18em] text-[#D5AE78]">
            <Crown size={14} />
            {summary?.membership_tier ?? 'Shanaya'} Member
          </span>
          <span className="inline-flex items-center gap-1 rounded-full border border-white/20 bg-white/10 px-2.5 py-0.5 text-xs font-medium text-[#FCF2F0]">
            <CheckCircle2 size={12} className="text-emerald-300" />
            18+ Verified
          </span>
        </div>

        <div className="relative z-10 flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-center gap-3.5">
            <div className="grid h-14 w-14 shrink-0 place-items-center rounded-full border border-white/25 bg-white/15 font-serif text-2xl font-bold text-white shadow-lg">
              {initial}
            </div>
            <div className="min-w-0 space-y-1">
              <div className="flex flex-wrap items-center gap-2">
                <h2 className="truncate font-serif text-2xl font-semibold text-white sm:text-3xl">
                  {user.display_name}
                </h2>
                <span
                  className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[11px] font-medium ${
                    user.email_verified
                      ? 'border border-emerald-400/40 bg-emerald-500/20 text-emerald-200'
                      : 'border border-amber-300/40 bg-amber-500/20 text-amber-100'
                  }`}
                >
                  <CheckCircle2 size={11} />
                  {user.email_verified ? 'Verified' : 'Unverified email'}
                </span>
              </div>
              <p className="truncate text-xs text-white/75">
                {user.email}
                {memberSince ? ` · Since ${memberSince}` : ''}
              </p>
            </div>
          </div>

          <Link
            href="/membership"
            className="w-fit rounded-full border border-white/25 bg-white/10 px-4 py-2 text-xs font-semibold text-white backdrop-blur transition hover:bg-white/20"
          >
            Manage plan →
          </Link>
        </div>

        {/* Activity Stats Strip */}
        <div className="relative z-10 mt-5 grid grid-cols-2 gap-2.5 sm:grid-cols-4">
          <div className="rounded-2xl border border-white/15 bg-black/20 p-3 backdrop-blur-sm">
            <div className="flex items-center gap-1.5 text-xs text-white/75">
              <MessageSquare size={13} className="text-[#EDABC2]" />
              <span>Chats</span>
            </div>
            <p className="mt-0.5 font-serif text-xl font-semibold text-white">{summary?.conversation_count ?? '—'}</p>
          </div>
          <div className="rounded-2xl border border-white/15 bg-black/20 p-3 backdrop-blur-sm">
            <div className="flex items-center gap-1.5 text-xs text-white/75">
              <ImageIcon size={13} className="text-[#D5AE78]" />
              <span>Photos</span>
            </div>
            <p className="mt-0.5 font-serif text-xl font-semibold text-white">
              {summary ? `${summary.photos_used}/${summary.photos_limit}` : '—'}
            </p>
          </div>
          <div className="rounded-2xl border border-white/15 bg-black/20 p-3 backdrop-blur-sm">
            <div className="flex items-center gap-1.5 text-xs text-white/75">
              <Video size={13} className="text-emerald-300" />
              <span>Videos</span>
            </div>
            <p className="mt-0.5 font-serif text-xl font-semibold text-white">
              {summary ? `${summary.videos_used}/${summary.videos_limit}` : '—'}
            </p>
          </div>
          <div className="rounded-2xl border border-white/15 bg-black/20 p-3 backdrop-blur-sm">
            <div className="flex items-center gap-1.5 text-xs text-white/75">
              <Heart size={13} className="text-rose-300" />
              <span>Saved</span>
            </div>
            <p className="mt-0.5 font-serif text-xl font-semibold text-white">{summary?.favorite_count ?? '—'}</p>
          </div>
        </div>
      </section>

      {/* Non-disruptive verification reminder for existing unverified accounts */}
      {!user.email_verified && (
        <section className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-amber-400/35 bg-amber-500/10 px-4 py-3 text-xs">
          <div>
            <p className="font-semibold text-text">Verify your email address</p>
            <p className="text-muted">
              Confirm <span className="font-mono text-text">{user.email}</span> to protect account recovery and security alerts.
            </p>
          </div>
          <button
            type="button"
            disabled={busy}
            onClick={() =>
              void perform(async () => {
                const res = await transport.request<ApiModels['Accepted']>('/auth/email/verification/request', {
                  method: 'POST',
                });
                setVerifyOtpStep('otp');
                setVerifyOtpCode('');
                setActiveSheet('security');
                setMessage(res.message);
              })
            }
            className="rounded-xl bg-[#C77D96] px-3.5 py-2 text-xs font-semibold text-[#17131E] transition hover:brightness-105 disabled:opacity-50"
          >
            Verify email
          </button>
        </section>
      )}

      {/* Option 2: 2x2 Quick Action Tiles (Tap to Open) */}
      <section aria-label="Quick profile shortcuts" className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <button type="button" onClick={() => setActiveSheet('details')} className="panel flex flex-col justify-between gap-2 p-4 text-left transition hover:border-accent active:scale-[0.99]">
          <div className="grid h-9 w-9 place-items-center rounded-xl bg-raised text-accent"><UserIcon size={18} /></div>
          <div>
            <p className="text-sm font-semibold text-text">Personal Details</p>
            <p className="text-xs text-muted">Edit display name</p>
          </div>
        </button>
        <Link href="/profile/appearance" className="panel flex flex-col justify-between gap-2 p-4 transition hover:border-accent active:scale-[0.99]">
          <div className="grid h-9 w-9 place-items-center rounded-xl bg-raised text-accent"><Palette size={18} /></div>
          <div>
            <p className="text-sm font-semibold text-text">Theme</p>
            <p className="text-xs text-muted">Atelier or Midnight</p>
          </div>
        </Link>
        <button type="button" onClick={() => setActiveSheet('security')} className="panel flex flex-col justify-between gap-2 p-4 text-left transition hover:border-accent active:scale-[0.99]">
          <div className="grid h-9 w-9 place-items-center rounded-xl bg-raised text-accent"><KeyRound size={18} /></div>
          <div>
            <p className="text-sm font-semibold text-text">Security</p>
            <p className="text-xs text-muted">Password &amp; sessions</p>
          </div>
        </button>
        <button type="button" onClick={() => setActiveSheet('privacy')} className="panel flex flex-col justify-between gap-2 p-4 text-left transition hover:border-accent active:scale-[0.99]">
          <div className="grid h-9 w-9 place-items-center rounded-xl bg-raised text-accent"><ShieldCheck size={18} /></div>
          <div>
            <p className="text-sm font-semibold text-text">Privacy</p>
            <p className="text-xs text-muted">Account controls</p>
          </div>
        </button>
      </section>

      {message && (
        <p
          role="status"
          className="rounded-2xl border border-emerald-500/30 bg-emerald-500/10 px-4 py-3 text-sm text-emerald-700 dark:text-emerald-200 animate-chat-in"
        >
          {message}
        </p>
      )}
      {error && (
        <p
          role="alert"
          className="rounded-2xl border border-rose-500/35 bg-rose-500/10 px-4 py-3 text-sm text-danger animate-chat-in"
        >
          {error}
        </p>
      )}

      {/* Clean Menu Rows (Tap to Navigate) */}
      <section className="panel divide-y divide-border overflow-hidden">
        <Link href="/credits" className="flex items-center justify-between gap-3 px-4 py-3.5 transition hover:bg-raised/40">
          <div className="flex items-center gap-3">
            <div className="grid h-9 w-9 place-items-center rounded-xl bg-raised text-champagne"><Coins size={17} /></div>
            <div>
              <p className="text-sm font-semibold text-text">Wallet &amp; Invite Friends</p>
              <p className="text-xs text-muted">Credits, offers &amp; +50 referral bonus</p>
            </div>
          </div>
          <ChevronRight size={17} className="text-muted" />
        </Link>
        <Link href="/membership" className="flex items-center justify-between gap-3 px-4 py-3.5 transition hover:bg-raised/40">
          <div className="flex items-center gap-3">
            <div className="grid h-9 w-9 place-items-center rounded-xl bg-raised text-champagne"><Crown size={17} /></div>
            <div>
              <p className="text-sm font-semibold text-text">Membership Plan</p>
              <p className="text-xs text-muted">{summary?.membership_tier ?? 'Manage'} tier &amp; allowances</p>
            </div>
          </div>
          <ChevronRight size={17} className="text-muted" />
        </Link>
        <Link href="/legal" className="flex items-center justify-between gap-3 px-4 py-3.5 transition hover:bg-raised/40">
          <div className="flex items-center gap-3">
            <div className="grid h-9 w-9 place-items-center rounded-xl bg-raised text-accent"><FileText size={17} /></div>
            <div>
              <p className="text-sm font-semibold text-text">Legal &amp; Support</p>
              <p className="text-xs text-muted">About, Terms, Privacy, Refunds &amp; Safety</p>
            </div>
          </div>
          <ChevronRight size={17} className="text-muted" />
        </Link>
        <button
          type="button"
          disabled={busy}
          onClick={() => void perform(() => logout())}
          className="flex w-full items-center justify-between gap-3 px-4 py-3.5 text-left transition hover:bg-raised/40 disabled:opacity-50"
        >
          <div className="flex items-center gap-3">
            <div className="grid h-9 w-9 place-items-center rounded-xl bg-rose-500/10 text-danger"><LogOut size={17} /></div>
            <div>
              <p className="text-sm font-semibold text-danger">Sign out</p>
              <p className="text-xs text-muted">Sign out of this device</p>
            </div>
          </div>
          <ChevronRight size={17} className="text-muted" />
        </button>
      </section>

      <FollowShanayaCard />

      {/* Personal Details Sheet */}
      <Modal
        open={activeSheet === 'details'}
        title="Personal details"
        onClose={() => setActiveSheet(null)}
        className="max-w-md p-6"
      >
        <form onSubmit={save} className="space-y-4 pt-2">
          <div className="flex items-center gap-2.5">
            <UserIcon size={18} className="text-accent" />
            <h3 className="font-serif text-2xl text-text">Personal details</h3>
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
          <div className="rounded-xl border border-border bg-bg/60 px-3.5 py-2.5 text-xs text-muted">
            Account Email: <span className="font-mono text-text">{user.email}</span>
          </div>
          <button className="btn btn-primary w-full" disabled={busy}>
            Save profile
          </button>
        </form>
      </Modal>

      {/* Security & Sessions Sheet */}
      <Modal
        open={activeSheet === 'security'}
        title="Security & password"
        onClose={() => setActiveSheet(null)}
        className="max-w-lg p-6"
      >
        <div className="space-y-5 pt-2">
          <div className="flex items-center gap-2.5">
            <KeyRound size={18} className="text-accent" />
            <h3 className="font-serif text-2xl text-text">Security &amp; password</h3>
          </div>

          {/* Email verification & Change email */}
          <div className="space-y-3 rounded-2xl border border-border bg-bg/50 p-3.5 text-xs">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <p className="font-semibold text-text">Registered Email</p>
                <p className="font-mono text-muted">{user.email}</p>
              </div>
              <span
                className={`rounded-full px-2.5 py-0.5 text-[11px] font-medium ${
                  user.email_verified
                    ? 'bg-emerald-500/15 text-emerald-400'
                    : 'bg-amber-500/15 text-amber-400'
                }`}
              >
                {user.email_verified ? 'Verified' : 'Unverified'}
              </span>
            </div>

            {!user.email_verified && (
              <div className="space-y-2.5 pt-1">
                {verifyOtpStep === 'idle' ? (
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() =>
                      void perform(async () => {
                        const res = await transport.request<ApiModels['Accepted']>(
                          '/auth/email/verification/request',
                          { method: 'POST' }
                        );
                        setVerifyOtpStep('otp');
                        setVerifyOtpCode('');
                        setMessage(res.message);
                      })
                    }
                    className="btn btn-primary w-full text-xs"
                  >
                    Send 6-digit verification code
                  </button>
                ) : (
                  <div className="space-y-3">
                    <OtpInput value={verifyOtpCode} onChange={setVerifyOtpCode} disabled={busy} />
                    <button
                      type="button"
                      disabled={busy || verifyOtpCode.length !== 6}
                      onClick={() =>
                        void perform(async () => {
                          await transport.request<AccountUser>('/auth/email/verification/confirm', {
                            method: 'POST',
                            body: { otp: verifyOtpCode },
                          });
                          await refresh();
                          setVerifyOtpStep('idle');
                          setVerifyOtpCode('');
                          setMessage('Email address verified.');
                        })
                      }
                      className="btn btn-primary w-full text-xs"
                    >
                      Confirm verification code
                    </button>
                  </div>
                )}
              </div>
            )}

            {user.email_verified && (
              <div className="space-y-2.5 border-t border-border pt-2.5">
                {changeEmailStep === 'idle' ? (
                  <button
                    type="button"
                    onClick={() => setChangeEmailStep('request')}
                    className="text-xs font-medium text-accent hover:underline"
                  >
                    Change registered email
                  </button>
                ) : changeEmailStep === 'request' ? (
                  <div className="space-y-2">
                    <input
                      type="email"
                      className="input !h-10 !text-xs"
                      placeholder="New email address"
                      value={newEmailInput}
                      onChange={e => setNewEmailInput(e.target.value)}
                    />
                    <input
                      type="password"
                      className="input !h-10 !text-xs"
                      placeholder="Confirm current password"
                      value={emailChangePassword}
                      onChange={e => setEmailChangePassword(e.target.value)}
                    />
                    <div className="flex gap-2">
                      <button
                        type="button"
                        disabled={busy || !newEmailInput || !emailChangePassword}
                        onClick={() =>
                          void perform(async () => {
                            const res = await transport.request<ApiModels['Accepted']>(
                              '/me/email/change/request',
                              {
                                method: 'POST',
                                body: {
                                  new_email: newEmailInput.trim(),
                                  current_password: emailChangePassword,
                                },
                              }
                            );
                            setEmailChangeOtp('');
                            setChangeEmailStep('otp');
                            setMessage(res.message);
                          })
                        }
                        className="btn btn-primary flex-1 text-xs"
                      >
                        Send OTP to new email
                      </button>
                      <button
                        type="button"
                        onClick={() => setChangeEmailStep('idle')}
                        className="btn btn-outline text-xs"
                      >
                        Cancel
                      </button>
                    </div>
                  </div>
                ) : (
                  <div className="space-y-2.5">
                    <p className="text-muted">
                      Enter the 6-digit code sent to <strong className="text-text">{newEmailInput}</strong>
                    </p>
                    <OtpInput value={emailChangeOtp} onChange={setEmailChangeOtp} disabled={busy} />
                    <div className="flex gap-2">
                      <button
                        type="button"
                        disabled={busy || emailChangeOtp.length !== 6}
                        onClick={() =>
                          void perform(async () => {
                            await transport.request<AccountUser>('/me/email/change/confirm', {
                              method: 'POST',
                              body: {
                                new_email: newEmailInput.trim(),
                                otp: emailChangeOtp,
                              },
                            });
                            await refresh();
                            setChangeEmailStep('idle');
                            setNewEmailInput('');
                            setEmailChangePassword('');
                            setEmailChangeOtp('');
                            setMessage('Registered email updated and verified.');
                          })
                        }
                        className="btn btn-primary flex-1 text-xs"
                      >
                        Verify &amp; update email
                      </button>
                      <button
                        type="button"
                        onClick={() => setChangeEmailStep('idle')}
                        className="btn btn-outline text-xs"
                      >
                        Cancel
                      </button>
                    </div>
                  </div>
                )}
              </div>
            )}

            {(user as AccountUser & { last_login_at?: string | null }).last_login_at && (
              <p className="border-t border-border pt-2 text-[11px] text-muted">
                Last sign-in:{' '}
                {new Date(
                  (user as AccountUser & { last_login_at?: string | null }).last_login_at!
                ).toLocaleString()}
              </p>
            )}
          </div>
          <form onSubmit={submitPasswordChange} className="space-y-3 border-b border-border pb-5">
            <label className="block text-xs text-muted">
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
            <label className="block text-xs text-muted">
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
                  className="absolute right-2.5 top-1/2 -translate-y-1/2 rounded-lg p-1.5 text-muted hover:text-text"
                >
                  {showNewPwd ? <EyeOff size={15} /> : <Eye size={15} />}
                </button>
              </div>
            </label>
            <button
              type="submit"
              disabled={busy || !currentPwd || newPwd.length < 8}
              className="btn btn-outline w-full text-xs"
            >
              Update password
            </button>
          </form>

          <div className="space-y-3">
            <h4 className="flex items-center gap-2 text-sm font-semibold text-text">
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
                    <span className="font-medium text-text">
                      {session.is_current ? 'This device (Current)' : 'Other active session'}
                    </span>
                    <span className="muted block text-xs">
                      Started {new Date(session.created_at).toLocaleString()}
                    </span>
                  </p>
                  {!session.is_current && (
                    <button
                      className="text-xs font-medium text-accent hover:underline"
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
            <button
              type="button"
              className="text-xs text-accent hover:underline"
              disabled={busy}
              onClick={() => void perform(() => logout(true))}
            >
              Sign out all sessions
            </button>
          </div>
        </div>
      </Modal>

      {/* Privacy & Account Controls Sheet */}
      <Modal
        open={activeSheet === 'privacy'}
        title="Privacy & account controls"
        onClose={() => setActiveSheet(null)}
        className="max-w-lg p-6"
      >
        <div className="space-y-4 pt-2">
          <div className="flex items-center gap-2.5">
            <ShieldCheck size={18} className="text-accent" />
            <h3 className="font-serif text-2xl text-text">Privacy &amp; account controls</h3>
          </div>
          <p className="muted text-xs sm:text-sm leading-6">
            Deactivating your account revokes active sessions while retaining your profile for reactivation. Deleting your account permanently removes your primary data and revokes access immediately. Confirm your current password below before continuing.
          </p>
          <label className="block text-sm text-text">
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
          <div className="flex flex-wrap items-center gap-3 pt-1">
            <button
              type="button"
              disabled={busy || !password}
              className="rounded-xl border border-border px-4 py-2.5 text-xs font-medium text-accent transition hover:bg-raised/60 disabled:opacity-40"
              onClick={() => {
                setActiveSheet(null);
                setConfirmDisableMode('deactivate');
              }}
            >
              Deactivate account
            </button>
            <button
              type="button"
              disabled={busy || !password}
              className="inline-flex items-center gap-1.5 rounded-xl border border-rose-500/35 bg-rose-500/10 px-4 py-2.5 text-xs font-medium text-danger transition hover:bg-rose-500/20 disabled:opacity-40"
              onClick={() => {
                setActiveSheet(null);
                setConfirmDisableMode('delete');
              }}
            >
              <Trash2 size={14} />
              Delete account
            </button>
          </div>
        </div>
      </Modal>

      <Modal
        open={confirmDisableMode !== null}
        title={confirmDisableMode === 'delete' ? 'Delete account permanently?' : 'Deactivate account?'}
        onClose={() => setConfirmDisableMode(null)}
        className="max-w-md p-6"
      >
        <div className="space-y-4 pt-3">
          <div className="flex items-center gap-2.5 text-rose">
            <Lock size={18} />
            <h3 className="font-serif text-2xl text-text">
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
