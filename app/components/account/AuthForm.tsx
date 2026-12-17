'use client';

import Image from 'next/image';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { FormEvent, useEffect, useState } from 'react';
import {
  ArrowRight,
  CheckCircle2,
  Eye,
  EyeOff,
  Loader2,
  Lock,
  LogIn,
  Mail,
  MessageCircleHeart,
  ShieldCheck,
  Sparkles,
  User as UserIcon,
  UserPlus,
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
  register: 'Join in seconds with your name, email, and password—start chatting immediately.',
  'verify-email': 'Complete your profile and accept the space guidelines to enter.',
  'forgot-password': 'Enter your account email and we will send a password reset link.',
  'reset-password': 'Set a fresh password (8+ characters) for your private account.',
  reactivate: 'Re-activate your account and return to your saved conversations.',
};

const SHOWCASE_LOOKS = [
  {
    src: '/shanaya-auth.jpg',
    tag: 'Evening Atelier · Delhi',
    quote: 'Just wrapped up sketching by candlelight—how is your night going?',
  },
  {
    src: '/shanaya-home-1.jpg',
    tag: 'Design Studio · Delhi',
    quote: 'Picking silk palettes for the new resort drop. Come say hi ✨',
  },
  {
    src: '/shanaya-home-3.jpg',
    tag: 'Golden Hour · Resort',
    quote: 'Poolside breeze, warm tea, and waiting to hear about your day.',
  },
];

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
  const [lookIndex, setLookIndex] = useState(0);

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

  useEffect(() => {
    const timer = window.setInterval(() => {
      setLookIndex(prev => (prev + 1) % SHOWCASE_LOOKS.length);
    }, 5500);
    return () => window.clearInterval(timer);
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

  const emailLooksValid = /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim());
  const pwdLen = password.length;
  const pwdSegments = pwdLen === 0 ? 0 : pwdLen < 8 ? 1 : pwdLen < 12 ? 2 : 3;
  const pwdStrengthLabel =
    pwdLen === 0 ? '' : pwdLen < 8 ? 'Too short (min 8)' : pwdLen < 12 ? 'Good' : 'Strong';

  const activeLook = SHOWCASE_LOOKS[lookIndex];

  return (
    <div className="relative mx-auto max-w-5xl py-2">
      {/* Ambient Romantic Noir background orbs */}
      <div className="pointer-events-none absolute -left-16 -top-12 h-64 w-64 rounded-full bg-[#C77D96]/15 blur-3xl animate-float-slow" />
      <div className="pointer-events-none absolute -bottom-16 -right-12 h-72 w-72 rounded-full bg-[#D5AE78]/10 blur-3xl animate-float-delayed" />

      <div className="relative grid overflow-hidden rounded-[32px] border border-white/15 bg-gradient-to-br from-[#241b2f]/95 via-[#1a1423]/98 to-[#130e1a] shadow-[0_32px_100px_rgba(0,0,0,0.65)] backdrop-blur-2xl lg:grid-cols-[1.02fr_1.06fr]">
        {/* Left Visual Showcase (Desktop) */}
        <aside className="relative hidden flex-col justify-between overflow-hidden border-r border-white/10 p-8 lg:flex">
          <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(circle_at_top_right,rgba(199,125,150,0.2),transparent_55%),radial-gradient(circle_at_bottom_left,rgba(213,174,120,0.14),transparent_55%)]" />
          <div className="relative z-10 space-y-5">
            <div className="flex items-center justify-between">
              <div className="inline-flex items-center gap-2 rounded-full border border-white/15 bg-white/5 px-3 py-1 text-[11px] font-medium text-champagne backdrop-blur-md">
                <Sparkles size={13} className="text-rose" />
                <span>Private Sanctuary</span>
              </div>
              <div className="flex items-center gap-1.5">
                {SHOWCASE_LOOKS.map((look, idx) => (
                  <button
                    key={look.src}
                    type="button"
                    aria-label={`Preview ${look.tag}`}
                    onClick={() => setLookIndex(idx)}
                    className={`h-1.5 rounded-full transition-all duration-300 ${
                      idx === lookIndex ? 'w-6 bg-[#F2EDE9]' : 'w-1.5 bg-white/30 hover:bg-white/60'
                    }`}
                  />
                ))}
              </div>
            </div>

            <div className="group relative overflow-hidden rounded-2xl border border-white/15 bg-[#120d18] shadow-2xl">
              <div className="relative aspect-[4/3] w-full overflow-hidden">
                <Image
                  key={activeLook.src}
                  src={activeLook.src}
                  alt={`Shanaya Mehra — ${activeLook.tag}`}
                  fill
                  sizes="(max-width: 1024px) 100vw, 440px"
                  priority
                  className="object-cover object-top transition duration-700 group-hover:scale-[1.03] animate-chat-in"
                />
                <div className="absolute inset-0 bg-gradient-to-t from-[#120d18] via-[#120d18]/25 to-transparent" />
                <div className="absolute left-3 top-3 rounded-full border border-white/15 bg-black/45 px-2.5 py-0.5 text-[10px] font-medium text-ivory/90 backdrop-blur-md">
                  {activeLook.tag}
                </div>
                <div className="absolute bottom-3 left-3 right-3 flex items-end justify-between gap-2">
                  <div>
                    <p className="font-serif text-xl text-ivory">Shanaya Mehra</p>
                    <p className="text-xs text-blush">Delhi · Swimwear &amp; Resort Designer</p>
                  </div>
                  <span className="inline-flex shrink-0 items-center gap-1.5 rounded-full border border-emerald-400/30 bg-emerald-500/15 px-2.5 py-0.5 text-[11px] font-medium text-emerald-300 backdrop-blur-md">
                    <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-emerald-400" />
                    Online
                  </span>
                </div>
              </div>
            </div>

            {/* Live Companion Message Preview Bubble */}
            <div className="rounded-2xl border border-[#C77D96]/25 bg-white/[0.04] p-3.5 backdrop-blur-md transition hover:border-[#C77D96]/45">
              <div className="flex items-start gap-3">
                <div className="grid h-8 w-8 shrink-0 place-items-center rounded-full bg-[#C77D96]/20 text-blush">
                  <MessageCircleHeart size={15} />
                </div>
                <div className="min-w-0 space-y-1">
                  <p className="text-xs italic leading-relaxed text-[#ece2ef]">
                    &ldquo;{activeLook.quote}&rdquo;
                  </p>
                  <div className="flex items-center gap-1.5 text-[10px] text-lavender/75">
                    <span className="inline-flex gap-0.5">
                      <span className="h-1 w-1 rounded-full bg-rose animate-bounce" />
                      <span className="h-1 w-1 rounded-full bg-rose animate-bounce [animation-delay:120ms]" />
                      <span className="h-1 w-1 rounded-full bg-rose animate-bounce [animation-delay:240ms]" />
                    </span>
                    <span>Ready to chat when you are</span>
                  </div>
                </div>
              </div>
            </div>
          </div>

          <div className="relative z-10 grid grid-cols-2 gap-2.5 pt-5 text-[11px] text-lavender">
            <div className="flex items-center gap-2 rounded-xl border border-white/10 bg-white/[0.03] px-3 py-2.5">
              <ShieldCheck size={14} className="shrink-0 text-champagne" />
              <span>18+ Private Space</span>
            </div>
            <div className="flex items-center gap-2 rounded-xl border border-white/10 bg-white/[0.03] px-3 py-2.5">
              <Lock size={14} className="shrink-0 text-rose" />
              <span>Encrypted Sessions</span>
            </div>
          </div>
        </aside>

        {/* Right Form Panel */}
        <section className="relative flex flex-col justify-center space-y-6 p-6 sm:p-9 lg:p-10">
          {/* Compact Mobile Companion Strip */}
          <div className="flex items-center gap-3 rounded-2xl border border-white/10 bg-white/[0.03] p-2.5 lg:hidden">
            <div className="relative shrink-0">
              <Image
                src="/shanaya-auth.jpg"
                alt="Shanaya Mehra"
                width={44}
                height={44}
                className="h-11 w-11 rounded-full object-cover ring-2 ring-[#C77D96]/50"
              />
              <span className="absolute bottom-0 right-0 h-2.5 w-2.5 rounded-full border-2 border-[#1a1423] bg-emerald-400" />
            </div>
            <div className="min-w-0">
              <p className="truncate font-serif text-base text-ivory">Shanaya Mehra</p>
              <p className="truncate text-[11px] text-blush">Online · Delhi Resort Designer</p>
            </div>
          </div>

          {(screen === 'sign-in' || screen === 'register') && (
            <div className="grid grid-cols-2 gap-1 rounded-2xl border border-white/10 bg-[#130e1a]/95 p-1 text-xs font-medium">
              <Link
                href="/sign-in"
                className={`flex items-center justify-center gap-1.5 rounded-xl py-2.5 transition-all ${
                  screen === 'sign-in'
                    ? 'border border-[#C77D96]/40 bg-gradient-to-r from-[#3b2745] to-[#2d1e36] text-ivory shadow-sm'
                    : 'text-lavender hover:text-ivory'
                }`}
              >
                <LogIn size={13} />
                <span>Sign in</span>
              </Link>
              <Link
                href="/register"
                className={`flex items-center justify-center gap-1.5 rounded-xl py-2.5 transition-all ${
                  screen === 'register'
                    ? 'border border-[#C77D96]/40 bg-gradient-to-r from-[#3b2745] to-[#2d1e36] text-ivory shadow-sm'
                    : 'text-lavender hover:text-ivory'
                }`}
              >
                <UserPlus size={13} />
                <span>Create account</span>
              </Link>
            </div>
          )}

          <div className="space-y-1.5">
            <p className="text-xs font-medium text-rose">Member Access</p>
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
                    className="input !pl-11 transition focus:shadow-[0_0_0_3px_rgba(199,125,150,0.16)]"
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
                    className="input !pl-11 !pr-10 transition focus:shadow-[0_0_0_3px_rgba(199,125,150,0.16)]"
                    type="email"
                    placeholder="you@example.com"
                    autoComplete="email"
                    value={email}
                    onChange={e => setEmail(e.target.value)}
                    required
                    maxLength={320}
                  />
                  {emailLooksValid && (
                    <CheckCircle2
                      size={15}
                      className="pointer-events-none absolute right-3.5 top-1/2 -translate-y-1/2 text-emerald-400"
                    />
                  )}
                </div>
              </label>
            )}

            {hasPassword && (
              <div className="space-y-1.5">
                <div className="flex items-center justify-between text-xs">
                  <label htmlFor="auth-password-input" className="font-medium text-[#e4dae6]">
                    Password
                  </label>
                  {screen === 'sign-in' && (
                    <Link
                      href="/forgot-password"
                      className="text-[11px] font-medium text-champagne hover:text-ivory hover:underline"
                    >
                      Forgot password?
                    </Link>
                  )}
                </div>
                <div className="relative">
                  <Lock
                    size={16}
                    className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-lavender/70"
                  />
                  <input
                    id="auth-password-input"
                    className="input !pl-11 !pr-11 transition focus:shadow-[0_0_0_3px_rgba(199,125,150,0.16)]"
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
                  <div className="pt-1 space-y-1.5">
                    <div className="grid grid-cols-3 gap-1.5">
                      {[1, 2, 3].map(seg => (
                        <div
                          key={seg}
                          className={`h-1 rounded-full transition-all duration-300 ${
                            pwdSegments >= seg
                              ? pwdSegments === 1
                                ? 'bg-rose/80'
                                : pwdSegments === 2
                                ? 'bg-champagne'
                                : 'bg-emerald-400'
                              : 'bg-white/10'
                          }`}
                        />
                      ))}
                    </div>
                    <div className="flex items-center justify-between text-[11px] text-lavender/80">
                      <span>Minimum 8 characters</span>
                      {pwdStrengthLabel && <span className="text-champagne">{pwdStrengthLabel}</span>}
                    </div>
                  </div>
                )}
              </div>
            )}

            {linkScreen && !token && !message && (
              <p
                role="status"
                className="rounded-xl border border-champagne/25 bg-champagne/10 p-3 text-xs text-champagne"
              >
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
              <div className="space-y-2.5 rounded-2xl border border-white/10 bg-white/[0.02] p-3.5 text-xs">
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
              className="group flex w-full items-center justify-center gap-2 rounded-2xl bg-gradient-to-r from-[#C77D96] via-[#d38da4] to-[#D5AE78] px-5 py-3.5 text-sm font-semibold text-[#17131E] shadow-[0_10px_30px_rgba(199,125,150,0.3)] transition-all duration-200 hover:-translate-y-0.5 hover:brightness-105 active:translate-y-0 active:scale-[0.99] disabled:pointer-events-none disabled:opacity-50"
              disabled={!interactive || busy || (linkScreen && !token)}
            >
              {busy ? (
                <>
                  <Loader2 size={16} className="animate-spin" />
                  <span>Please wait…</span>
                </>
              ) : (
                <>
                  <span>
                    {screen === 'register'
                      ? 'Create Account'
                      : hasPassword
                      ? 'Continue'
                      : 'Send Reset Link'}
                  </span>
                  <ArrowRight
                    size={16}
                    className="transition-transform duration-200 group-hover:translate-x-0.5"
                  />
                </>
              )}
            </button>
          </form>

          {error && (
            <p
              role="alert"
              className="rounded-xl border border-rose/35 bg-rose/10 px-3.5 py-2.5 text-sm text-[#f2a6ad] animate-chat-in"
            >
              {error}
            </p>
          )}

          {message && (
            <div className="space-y-2 rounded-xl border border-white/10 bg-plum/40 p-3.5 text-sm text-blush animate-chat-in">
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

          <div
            className="flex flex-wrap items-center justify-between gap-3 border-t border-white/10 pt-4 text-xs"
            aria-label="Account navigation"
          >
            <div className="flex items-center gap-3 text-lavender">
              {screen !== 'sign-in' && screen !== 'register' && (
                <Link href="/sign-in" className="text-blush hover:text-ivory hover:underline">
                  Back to Sign in
                </Link>
              )}
              <Link href="/reactivate" className="hover:text-ivory hover:underline">
                Reactivate account
              </Link>
            </div>
            <Link
              href="/chat"
              className="inline-flex items-center gap-1.5 rounded-full border border-white/15 bg-white/[0.04] px-3.5 py-1.5 text-xs font-medium text-champagne transition hover:border-champagne/45 hover:bg-white/[0.08]"
            >
              <Sparkles size={12} />
              <span>Continue as Guest →</span>
            </Link>
          </div>
        </section>
      </div>
    </div>
  );
}
