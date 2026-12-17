'use client';

import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { FormEvent, useEffect, useState } from 'react';
import {
  ArrowRight,
  Eye,
  EyeOff,
  KeyRound,
  Lock,
  Mail,
  ShieldCheck,
  Sparkles,
  User as UserIcon,
} from 'lucide-react';
import { useAuth } from '../../../lib/auth-context';
import type { ApiModels } from '../../../lib/api/account-client';

export type AuthScreen =
  | 'sign-in'
  | 'register'
  | 'verify-email'
  | 'forgot-password'
  | 'reset-password'
  | 'reactivate';

const titles: Record<AuthScreen, string> = {
  'sign-in': 'Welcome back',
  register: 'Create your account',
  'verify-email': 'Make this space yours',
  'forgot-password': 'Reset your password',
  'reset-password': 'Choose a new password',
  reactivate: 'Restore your account',
};

const subtitles: Record<AuthScreen, string> = {
  'sign-in': 'Sign in with your email and password to pick up right where you left off with Shanaya.',
  register: 'Set up your private 18+ account in seconds with your name, email, and password.',
  'verify-email': 'Complete your profile and accept the space guidelines to enter.',
  'forgot-password': 'Enter your account email and we will send a password reset link.',
  'reset-password': 'Set a fresh password (8+ characters) for your private account.',
  reactivate: 'Re-activate your account and return to your saved conversations.',
};

const policy = process.env.NEXT_PUBLIC_POLICY_VERSION ?? 'development-v1';

export function AuthForm({ screen }: { screen: AuthScreen }) {
  const { accept, transport, clear } = useAuth();
  const router = useRouter();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [name, setName] = useState('');
  const [token, setToken] = useState('');
  const [acknowledged, setAcknowledged] = useState(false);
  const [adult, setAdult] = useState(false);
  const [busy, setBusy] = useState(false);
  const [interactive, setInteractive] = useState(false);
  const [isLocalhost, setIsLocalhost] = useState(false);
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');

  useEffect(() => {
    const consumeFragment = () => {
      const value = new URLSearchParams(window.location.hash.slice(1)).get('token');
      if (value) {
        setToken(value);
        setMessage('');
        setError('');
        window.history.replaceState(window.history.state, '', window.location.pathname);
      }
    };
    consumeFragment();
    setInteractive(true);
    setIsLocalhost(
      window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1'
    );
    window.addEventListener('hashchange', consumeFragment);
    return () => window.removeEventListener('hashchange', consumeFragment);
  }, []);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setError('');
    setMessage('');
    try {
      if (screen === 'sign-in') {
        const result = await transport.request<ApiModels['AuthOutput']>('/auth/login', {
          method: 'POST',
          body: { email, password } satisfies ApiModels['LoginInput'],
        });
        accept(result);
        router.push('/chat');
      } else if (screen === 'register') {
        if (!adult || !acknowledged) {
          throw new Error('Confirm 18+ eligibility and accept the space notices to continue.');
        }
        const body: ApiModels['RegisterInput'] = {
          email,
          display_name: name.trim(),
          password,
          adult_attested: true,
          terms_version: policy,
          privacy_version: policy,
          ai_disclosure_version: policy,
        };
        const result = await transport.request<ApiModels['AuthOutput']>('/auth/register', {
          method: 'POST',
          body,
        });
        accept(result);
        router.push('/chat');
      } else if (screen === 'verify-email') {
        if (!adult || !acknowledged) {
          throw new Error('Confirm eligibility and review the development notices.');
        }
        const body: ApiModels['VerificationInput'] = {
          token,
          password,
          display_name: name.trim(),
          adult_attested: true,
          terms_version: policy,
          privacy_version: policy,
          ai_disclosure_version: policy,
        };
        accept(
          await transport.request<ApiModels['AuthOutput']>('/auth/email/verify', {
            method: 'POST',
            body,
          })
        );
        router.push('/chat');
      } else if (screen === 'reset-password') {
        const result = await transport.request<ApiModels['Accepted']>('/auth/password/reset/confirm', {
          method: 'POST',
          body: { token, new_password: password } satisfies ApiModels['ResetInput'],
        });
        clear(true);
        setPassword('');
        setToken('');
        setMessage(result.message);
      } else if (screen === 'reactivate' && token) {
        accept(
          await transport.request<ApiModels['AuthOutput']>('/auth/reactivation/confirm', {
            method: 'POST',
            body: { token, password } satisfies ApiModels['ReactivateInput'],
          })
        );
        router.push('/chat');
      } else {
        const path =
          screen === 'reactivate' ? '/auth/reactivation/request' : '/auth/password/reset/request';
        const result = await transport.request<ApiModels['Accepted']>(path, {
          method: 'POST',
          body: { email } satisfies ApiModels['EmailInput'],
        });
        setMessage(result.message);
      }
    } catch (reason) {
      if (!(reason instanceof DOMException && reason.name === 'AbortError')) {
        setError(reason instanceof Error ? reason.message : 'Please try again.');
      }
    } finally {
      setBusy(false);
    }
  };

  const hasPassword =
    screen === 'sign-in' ||
    screen === 'register' ||
    screen === 'verify-email' ||
    screen === 'reset-password' ||
    (screen === 'reactivate' && !!token);
  const isNewPassword =
    screen === 'register' || screen === 'verify-email' || screen === 'reset-password';
  const linkScreen = screen === 'verify-email' || screen === 'reset-password';
  const showNameField = screen === 'register' || screen === 'verify-email';
  const showConsent = screen === 'register' || screen === 'verify-email';

  const pwdLen = password.length;
  const pwdStrengthLabel =
    pwdLen === 0 ? '' : pwdLen < 8 ? 'Too short (min 8)' : pwdLen < 12 ? 'Good' : 'Strong';
  const pwdStrengthColor =
    pwdLen < 8 ? 'bg-rose/70' : pwdLen < 12 ? 'bg-champagne' : 'bg-emerald-400';

  return (
    <div className="mx-auto grid max-w-5xl overflow-hidden rounded-[30px] border border-white/10 bg-gradient-to-br from-[#231b2d]/95 via-[#1a1423]/98 to-[#140f1b] shadow-[0_28px_90px_rgba(0,0,0,0.6)] lg:grid-cols-[1fr_1.08fr]">
      <aside className="relative hidden flex-col justify-between overflow-hidden border-r border-white/10 p-8 lg:flex">
        <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(circle_at_top_right,rgba(199,125,150,0.22),transparent_55%),radial-gradient(circle_at_bottom_left,rgba(213,174,120,0.16),transparent_55%)]" />
        <div className="relative z-10 space-y-5">
          <div className="inline-flex items-center gap-2 rounded-full border border-white/15 bg-white/5 px-3 py-1 text-[11px] font-medium tracking-wider text-champagne">
            <Sparkles size={13} className="text-rose" />
            <span>SHANAYA · PRIVATE SPACE</span>
          </div>
          <div className="overflow-hidden rounded-2xl border border-white/15 bg-[#120d18] shadow-xl">
            <div className="relative aspect-[4/3] w-full overflow-hidden">
              <img
                src="/shanaya-portrait.jpg"
                alt="Shanaya Mehra"
                className="h-full w-full object-cover object-top"
              />
              <div className="absolute inset-0 bg-gradient-to-t from-[#120d18] via-transparent to-transparent" />
              <div className="absolute bottom-3 left-3 right-3 flex items-end justify-between">
                <div>
                  <p className="font-serif text-xl text-ivory">Shanaya Mehra</p>
                  <p className="text-xs text-blush">Delhi · Swimwear &amp; Resort Designer</p>
                </div>
                <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-400/30 bg-emerald-500/15 px-2.5 py-0.5 text-[11px] font-medium text-emerald-300 backdrop-blur-md">
                  <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-emerald-400" />
                  Online
                </span>
              </div>
            </div>
          </div>
          <p className="text-sm leading-relaxed text-[#dfd4e2]">
            Step into your private world—natural conversations, personalized memory, and exclusive Moments tailored to you.
          </p>
        </div>

        <div className="relative z-10 grid gap-2.5 pt-6 text-xs text-lavender">
          <div className="flex items-center gap-2.5 rounded-xl border border-white/10 bg-white/[0.03] px-3.5 py-2.5">
            <ShieldCheck size={15} className="shrink-0 text-champagne" />
            <span>Adults 18+ private space with encrypted sessions</span>
          </div>
          <div className="flex items-center gap-2.5 rounded-xl border border-white/10 bg-white/[0.03] px-3.5 py-2.5">
            <Lock size={15} className="shrink-0 text-rose" />
            <span>Your conversations and memories stay strictly yours</span>
          </div>
        </div>
      </aside>

      <section className="relative flex flex-col justify-center space-y-6 p-6 sm:p-9 lg:p-10">
        {(screen === 'sign-in' || screen === 'register') && (
          <div className="grid grid-cols-2 rounded-2xl border border-white/10 bg-[#140f1b]/90 p-1 text-xs font-medium">
            <Link
              href="/sign-in"
              className={`rounded-xl py-2 text-center transition ${
                screen === 'sign-in'
                  ? 'bg-[#35253F] text-ivory shadow-sm'
                  : 'text-lavender hover:text-ivory'
              }`}
            >
              Sign in
            </Link>
            <Link
              href="/register"
              className={`rounded-xl py-2 text-center transition ${
                screen === 'register'
                  ? 'bg-[#35253F] text-ivory shadow-sm'
                  : 'text-lavender hover:text-ivory'
              }`}
            >
              Create account
            </Link>
          </div>
        )}

        <div className="space-y-2">
          <p className="text-[11px] font-medium tracking-[0.2em] text-rose">SHANAYA · ACCOUNT</p>
          <h2 className="font-serif text-3xl text-ivory sm:text-4xl">{titles[screen]}</h2>
          <p className="text-sm leading-relaxed text-lavender">{subtitles[screen]}</p>
        </div>

        <form onSubmit={submit} className="space-y-4">
          {showNameField && (
            <label className="block text-xs font-medium text-[#e4dae6]">
              Your Name
              <div className="relative mt-1.5">
                <UserIcon
                  size={16}
                  className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-lavender/70"
                />
                <input
                  className="input !pl-11"
                  placeholder="How Shanaya should call you"
                  value={name}
                  autoComplete="name"
                  onChange={e => setName(e.target.value)}
                  required
                  maxLength={30}
                />
              </div>
            </label>
          )}

          {!linkScreen && !(screen === 'reactivate' && token) && (
            <label className="block text-xs font-medium text-[#e4dae6]">
              Email (User ID)
              <div className="relative mt-1.5">
                <Mail
                  size={16}
                  className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-lavender/70"
                />
                <input
                  className="input !pl-11"
                  type="email"
                  placeholder="you@example.com"
                  autoComplete="email"
                  value={email}
                  onChange={e => setEmail(e.target.value)}
                  required
                  maxLength={320}
                />
              </div>
            </label>
          )}

          {hasPassword && (
            <label className="block text-xs font-medium text-[#e4dae6]">
              Password
              <div className="relative mt-1.5">
                <Lock
                  size={16}
                  className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-lavender/70"
                />
                <input
                  className="input !pl-11 !pr-11"
                  aria-label="Password"
                  type={showPassword ? 'text' : 'password'}
                  placeholder={isNewPassword ? 'At least 8 characters' : 'Enter your password'}
                  value={password}
                  onChange={e => setPassword(e.target.value)}
                  autoComplete={
                    screen === 'sign-in' || screen === 'reactivate'
                      ? 'current-password'
                      : 'new-password'
                  }
                  minLength={isNewPassword ? 8 : 1}
                  maxLength={128}
                  required
                />
                <button
                  type="button"
                  aria-label={showPassword ? 'Hide password' : 'Show password'}
                  onClick={() => setShowPassword(prev => !prev)}
                  className="absolute right-2.5 top-1/2 -translate-y-1/2 rounded-lg p-1.5 text-lavender/70 transition hover:bg-white/10 hover:text-ivory"
                >
                  {showPassword ? <EyeOff size={15} /> : <Eye size={15} />}
                </button>
              </div>
              {isNewPassword && (
                <div className="mt-2 space-y-1">
                  <div className="h-1 w-full overflow-hidden rounded-full bg-white/10">
                    <div
                      className={`h-full transition-all duration-300 ${pwdStrengthColor}`}
                      style={{ width: `${Math.min(100, (pwdLen / 12) * 100)}%` }}
                    />
                  </div>
                  <div className="flex items-center justify-between text-[11px] text-lavender/80">
                    <span>Minimum 8 characters</span>
                    {pwdStrengthLabel && <span className="text-champagne">{pwdStrengthLabel}</span>}
                  </div>
                </div>
              )}
            </label>
          )}

          {linkScreen && !token && !message && (
            <p role="status" className="rounded-xl border border-champagne/25 bg-champagne/10 p-3 text-xs text-champagne">
              Open the link in your email to continue.{' '}
              <Link
                href={screen === 'verify-email' ? '/register' : '/forgot-password'}
                className="font-medium underline"
              >
                Request a new link
              </Link>
              .
            </p>
          )}

          {showConsent && (
            <div className="space-y-3 rounded-2xl border border-white/10 bg-white/[0.02] p-4 text-xs">
              <p className="leading-relaxed text-lavender">
                Private space notices ({policy}): conversations, profile preferences, and saved Moments are stored securely for your account.
              </p>
              <label className="flex cursor-pointer items-start gap-2.5 text-[#e4dae6]">
                <input
                  type="checkbox"
                  checked={adult}
                  onChange={e => setAdult(e.target.checked)}
                  required
                  className="mt-0.5 accent-[#C77D96]"
                />
                <span>I confirm I am at least 18 years old.</span>
              </label>
              <label className="flex cursor-pointer items-start gap-2.5 text-[#e4dae6]">
                <input
                  type="checkbox"
                  checked={acknowledged}
                  onChange={e => setAcknowledged(e.target.checked)}
                  required
                  className="mt-0.5 accent-[#C77D96]"
                />
                <span>I accept the terms, privacy notice, and companion disclosure.</span>
              </label>
            </div>
          )}

          <button
            className="btn btn-primary flex w-full items-center justify-center gap-2 py-3 text-sm font-semibold"
            disabled={!interactive || busy || (linkScreen && !token)}
          >
            <span>
              {busy
                ? 'Please wait…'
                : screen === 'register'
                ? 'Create Account'
                : hasPassword
                ? 'Continue'
                : 'Send Reset Link'}
            </span>
            {!busy && <ArrowRight size={16} />}
          </button>
        </form>

        {error && (
          <p
            role="alert"
            className="rounded-xl border border-rose/35 bg-rose/10 px-3.5 py-2.5 text-sm text-[#f2a6ad]"
          >
            {error}
          </p>
        )}

        {message && (
          <div className="space-y-2 rounded-xl border border-white/10 bg-plum/40 p-3.5 text-sm text-blush">
            <p role="status">{message}</p>
            {isLocalhost && (
              <p className="text-xs text-lavender">
                Local testing note: Open{' '}
                <a
                  href="http://127.0.0.1:19050"
                  target="_blank"
                  rel="noreferrer"
                  className="font-medium text-champagne underline"
                >
                  Mailpit Web UI (port 19050)
                </a>{' '}
                to view your verification message and link.
              </p>
            )}
          </div>
        )}

        <nav
          className="flex flex-wrap items-center gap-x-4 gap-y-2 border-t border-white/10 pt-4 text-xs text-blush"
          aria-label="Account navigation"
        >
          <Link href="/sign-in" className="hover:text-ivory hover:underline">
            Sign in
          </Link>
          <Link href="/register" className="hover:text-ivory hover:underline">
            Create account
          </Link>
          <Link href="/forgot-password" className="inline-flex items-center gap-1 hover:text-ivory hover:underline">
            <KeyRound size={12} />
            Forgot password
          </Link>
          <Link href="/reactivate" className="hover:text-ivory hover:underline">
            Reactivate
          </Link>
          <Link href="/chat" className="ml-auto text-champagne hover:underline">
            Try Guest Demo →
          </Link>
        </nav>
      </section>
    </div>
  );
}
