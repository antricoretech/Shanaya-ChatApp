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
import { trackEvent } from '../../../lib/analytics';
import {
  captureReferralFromUrl,
  clearStoredReferralCode,
  previewReferralInvite,
} from '../../../lib/api/growth-client';
import type { ApiModels } from '../../../lib/api/account-client';
import { OtpInput } from './OtpInput';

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
  register: 'Create your account and verify your email with a 6-digit code to unlock your space.',
  'verify-email': 'Complete your profile and accept the space guidelines to enter.',
  'forgot-password': 'Enter your account email to receive a 6-digit recovery verification code.',
  'reset-password': 'Set a fresh password (8+ characters) for your private account.',
  reactivate: 'Re-activate your account and return to your saved conversations.',
};

const SHOWCASE_LOOKS = [
  {
    src: '/shanaya-auth-full-1.jpg',
    tag: 'Evening Rooftop · Delhi',
    quote: 'Just wrapped up sketching by candlelight—how is your night going?',
  },
  {
    src: '/shanaya-auth-full-2.jpg',
    tag: 'Poolside Sunset · Resort',
    quote: 'Golden hour by the pool in my new champagne resort wrap ✨',
  },
  {
    src: '/shanaya-auth-full-3.jpg',
    tag: 'South Delhi Atelier',
    quote: 'Draping emerald silk silhouettes tonight—come keep me company.',
  },
];

const policy = process.env.NEXT_PUBLIC_POLICY_VERSION ?? 'development-v1';

export function AuthForm({ screen }: { screen: AuthScreen }) {
  const { accept, transport, clear } = useAuth();
  const router = useRouter();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [rememberMe, setRememberMe] = useState(false);
  const [name, setName] = useState('');
  const [token, setToken] = useState('');
  const [otpCode, setOtpCode] = useState('');
  const [regStep, setRegStep] = useState<'form' | 'otp'>('form');
  const [pendingId, setPendingId] = useState<string | null>(null);
  const [editingRegEmail, setEditingRegEmail] = useState(false);
  const [newRegEmail, setNewRegEmail] = useState('');
  const [forgotStep, setForgotStep] = useState<'email' | 'otp' | 'new-password'>('email');
  const [resetToken, setResetToken] = useState('');
  const [resendSeconds, setResendSeconds] = useState(0);
  const [acknowledged, setAcknowledged] = useState(true);
  const [adult, setAdult] = useState(true);
  const [busy, setBusy] = useState(false);
  const [interactive, setInteractive] = useState(false);
  const [isLocalhost, setIsLocalhost] = useState(false);
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');
  const [lookIndex, setLookIndex] = useState(0);
  const [referralCode, setReferralCode] = useState<string | null>(null);
  const [invitePreview, setInvitePreview] = useState<{
    valid: boolean;
    inviter_name: string | null;
    invitee_credits: number;
  } | null>(null);
  const [activeTab, setActiveTab] = useState<'sign-in' | 'register'>(
    screen === 'register' ? 'register' : 'sign-in'
  );

  useEffect(() => {
    if (screen === 'sign-in' || screen === 'register') {
      setActiveTab(screen);
    }
  }, [screen]);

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
    const capturedRef = captureReferralFromUrl();
    if (capturedRef) {
      setReferralCode(capturedRef);
      if (screen === 'register') {
        void previewReferralInvite(capturedRef)
          .then((res) => {
            if (res.valid) setInvitePreview(res);
          })
          .catch(() => {});
      }
    }
    setInteractive(true);
    setIsLocalhost(
      window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1'
    );
    window.addEventListener('hashchange', consumeFragment);
    return () => window.removeEventListener('hashchange', consumeFragment);
  }, []);

  useEffect(() => {
    if (resendSeconds <= 0) return;
    const t = window.setInterval(() => {
      setResendSeconds(prev => (prev > 1 ? prev - 1 : 0));
    }, 1000);
    return () => window.clearInterval(t);
  }, [resendSeconds]);

  useEffect(() => {
    const timer = window.setInterval(() => {
      setLookIndex(prev => (prev + 1) % SHOWCASE_LOOKS.length);
    }, 5500);
    return () => window.clearInterval(timer);
  }, []);

  const handleResendOtp = async () => {
    if (busy || resendSeconds > 0) return;
    setBusy(true);
    setError('');
    setMessage('');
    try {
      if (screen === 'register') {
        const res = await transport.request<{
          pending_id: string;
          email: string;
          resend_cooldown_seconds: number;
          message: string;
        }>('/auth/register/resend-otp', {
          method: 'POST',
          body: { email },
        });
        setPendingId(res.pending_id);
        setResendSeconds(res.resend_cooldown_seconds || 60);
        setOtpCode('');
        setMessage(res.message);
      } else if (screen === 'forgot-password') {
        const res = await transport.request<ApiModels['Accepted']>('/auth/password/reset/request', {
          method: 'POST',
          body: { email },
        });
        setResendSeconds(60);
        setOtpCode('');
        setMessage(res.message);
      }
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to resend verification code.');
    } finally {
      setBusy(false);
    }
  };

  const handleChangeRegEmail = async () => {
    if (busy || !newRegEmail.trim()) return;
    setBusy(true);
    setError('');
    setMessage('');
    try {
      const res = await transport.request<{
        pending_id: string;
        email: string;
        resend_cooldown_seconds: number;
        message: string;
      }>('/auth/register/change-email', {
        method: 'POST',
        body: {
          current_email: email,
          new_email: newRegEmail.trim(),
          pending_id: pendingId,
        },
      });
      setEmail(res.email);
      setPendingId(res.pending_id);
      setNewRegEmail('');
      setEditingRegEmail(false);
      setOtpCode('');
      setResendSeconds(res.resend_cooldown_seconds || 60);
      setMessage(res.message);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to update email address.');
    } finally {
      setBusy(false);
    }
  };

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setError('');
    setMessage('');
    try {
      if (screen === 'sign-in') {
        const result = await transport.request<ApiModels['AuthOutput']>('/auth/login', {
          method: 'POST',
          body: { email, password, remember_me: rememberMe },
        });
        accept(result);
        trackEvent('login', { method: 'email' });
        router.push('/chat');
      } else if (screen === 'register') {
        if (regStep === 'form') {
          if (!adult || !acknowledged) {
            throw new Error('Confirm 18+ eligibility and accept the space notices to continue.');
          }
          if (password !== confirmPassword) {
            throw new Error('Password and confirmation password do not match.');
          }
          const body = {
            email,
            display_name: name.trim(),
            password,
            confirm_password: confirmPassword,
            adult_attested: true,
            terms_version: policy,
            privacy_version: policy,
            ai_disclosure_version: policy,
            ...(referralCode ? { referral_code: referralCode } : {}),
          };
          const pending = await transport.request<{
            pending_id: string;
            email: string;
            resend_cooldown_seconds: number;
            message: string;
          }>('/auth/register', {
            method: 'POST',
            body,
          });
          setPendingId(pending.pending_id);
          setEmail(pending.email);
          setOtpCode('');
          setResendSeconds(pending.resend_cooldown_seconds || 60);
          setRegStep('otp');
          setMessage(pending.message);
        } else {
          if (otpCode.trim().length !== 6) {
            throw new Error('Enter the 6-digit verification code sent to your email.');
          }
          const result = await transport.request<ApiModels['AuthOutput']>('/auth/register/verify-otp', {
            method: 'POST',
            body: {
              email,
              otp: otpCode.trim(),
              pending_id: pendingId,
            },
          });
          clearStoredReferralCode();
          accept(result);
          trackEvent('sign_up', { method: 'email' });
          router.push('/chat');
        }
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
        if (confirmPassword && password !== confirmPassword) {
          throw new Error('Password and confirmation password do not match.');
        }
        const result = await transport.request<ApiModels['Accepted']>('/auth/password/reset/confirm', {
          method: 'POST',
          body: { token, new_password: password, ...(confirmPassword ? { confirm_password: confirmPassword } : {}) },
        });
        clear(true);
        setPassword('');
        setConfirmPassword('');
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
      } else if (screen === 'forgot-password') {
        if (forgotStep === 'email') {
          const result = await transport.request<ApiModels['Accepted']>('/auth/password/reset/request', {
            method: 'POST',
            body: { email } satisfies ApiModels['EmailInput'],
          });
          setOtpCode('');
          setResendSeconds(60);
          setForgotStep('otp');
          setMessage(result.message);
        } else if (forgotStep === 'otp') {
          if (otpCode.trim().length !== 6) {
            throw new Error('Enter the 6-digit recovery code sent to your email.');
          }
          const res = await transport.request<{ reset_token: string; message: string }>(
            '/auth/password/reset/verify-otp',
            {
              method: 'POST',
              body: { email, otp: otpCode.trim() },
            }
          );
          setResetToken(res.reset_token);
          setPassword('');
          setConfirmPassword('');
          setForgotStep('new-password');
          setMessage(res.message);
        } else {
          if (password !== confirmPassword) {
            throw new Error('Password and confirmation password do not match.');
          }
          const result = await transport.request<ApiModels['Accepted']>('/auth/password/reset/confirm', {
            method: 'POST',
            body: { token: resetToken, new_password: password, confirm_password: confirmPassword },
          });
          clear(true);
          setPassword('');
          setConfirmPassword('');
          setResetToken('');
          setForgotStep('email');
          setMessage(result.message);
        }
      } else {
        const result = await transport.request<ApiModels['Accepted']>('/auth/reactivation/request', {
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

  const inOtpStep =
    (screen === 'register' && regStep === 'otp') ||
    (screen === 'forgot-password' && forgotStep === 'otp');
  const hasPassword =
    screen === 'sign-in' ||
    (screen === 'register' && regStep === 'form') ||
    screen === 'verify-email' ||
    screen === 'reset-password' ||
    (screen === 'forgot-password' && forgotStep === 'new-password') ||
    (screen === 'reactivate' && !!token);
  const isNewPassword =
    (screen === 'register' && regStep === 'form') ||
    screen === 'verify-email' ||
    screen === 'reset-password' ||
    (screen === 'forgot-password' && forgotStep === 'new-password');
  const showConfirmPassword =
    (screen === 'register' && regStep === 'form') ||
    screen === 'reset-password' ||
    (screen === 'forgot-password' && forgotStep === 'new-password');
  const linkScreen = screen === 'verify-email' || screen === 'reset-password';
  const showNameField = (screen === 'register' && regStep === 'form') || screen === 'verify-email';
  const showConsent = (screen === 'register' && regStep === 'form') || screen === 'verify-email';

  const emailLooksValid = /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim());
  const pwdLen = password.length;
  const pwdSegments = pwdLen === 0 ? 0 : pwdLen < 8 ? 1 : pwdLen < 12 ? 2 : 3;
  const pwdStrengthLabel =
    pwdLen === 0 ? '' : pwdLen < 8 ? 'Too short (min 8)' : pwdLen < 12 ? 'Good' : 'Strong';

  const activeLook = SHOWCASE_LOOKS[lookIndex];

  return (
    <div className="relative w-full overflow-x-clip py-2">
      {/* Ambient background orbs */}
      <div className="pointer-events-none absolute -left-16 -top-12 h-64 w-64 rounded-full bg-accent/15 blur-3xl animate-float-slow" />
      <div className="pointer-events-none absolute -bottom-16 -right-12 h-72 w-72 rounded-full bg-[#D5AE78]/10 blur-3xl animate-float-delayed" />

      <div className="relative grid overflow-hidden rounded-[26px] sm:rounded-[32px] border border-[var(--border)] bg-[var(--surface)] shadow-glow backdrop-blur-2xl lg:grid-cols-[1.02fr_1.06fr]">
        {/* Left Full-Height Visual Showcase (Desktop) */}
        <aside className="group relative hidden min-h-[560px] flex-col justify-between overflow-hidden border-r border-[var(--border)] bg-[#120d18] lg:flex">
          <Image
            key={activeLook.src}
            src={activeLook.src}
            alt={`Shanaya Mehra — ${activeLook.tag}`}
            fill
            sizes="(max-width: 1024px) 100vw, 480px"
            priority
            className="object-cover object-top transition duration-700 group-hover:scale-[1.03] animate-chat-in"
          />
          <div className="pointer-events-none absolute inset-0 bg-gradient-to-b from-[#120d18]/65 via-transparent to-[#120d18]/95" />

          {/* Floating Top Bar */}
          <div className="relative z-10 flex items-center justify-between gap-2 p-6">
            <div className="inline-flex items-center gap-2 rounded-full border border-white/20 bg-black/45 px-3 py-1 text-[11px] font-medium text-champagne backdrop-blur-md">
              <Sparkles size={13} className="text-rose" />
              <span>Private Sanctuary</span>
            </div>
            <div className="flex items-center gap-2">
              <span className="rounded-full border border-white/15 bg-black/45 px-2.5 py-0.5 text-[10px] font-medium text-white/90 backdrop-blur-md">
                {activeLook.tag}
              </span>
              <div className="flex items-center gap-1.5 rounded-full bg-black/40 px-2 py-1 backdrop-blur-md">
                {SHOWCASE_LOOKS.map((look, idx) => (
                  <button
                    key={look.src}
                    type="button"
                    aria-label={`Preview ${look.tag}`}
                    onClick={() => setLookIndex(idx)}
                    className={`h-1.5 rounded-full transition-all duration-300 ${
                      idx === lookIndex ? 'w-5 bg-[#F2EDE9]' : 'w-1.5 bg-white/40 hover:bg-white/75'
                    }`}
                  />
                ))}
              </div>
            </div>
          </div>

          {/* Floating Bottom Overlay */}
          <div className="relative z-10 space-y-3.5 bg-gradient-to-t from-[#120d18] via-[#120d18]/80 to-transparent p-6 pt-24">
            <div className="flex items-end justify-between gap-2">
              <div>
                <p className="font-serif text-2xl text-white drop-shadow">Shanaya Mehra</p>
                <p className="text-xs text-rose-200">Delhi · Swimwear &amp; Resort Designer</p>
              </div>
              <span className="inline-flex shrink-0 items-center gap-1.5 rounded-full border border-emerald-400/35 bg-emerald-500/20 px-2.5 py-0.5 text-[11px] font-medium text-emerald-300 backdrop-blur-md">
                <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-emerald-400" />
                Online
              </span>
            </div>

            <div className="rounded-2xl border border-[#C77D96]/30 bg-black/45 p-3 backdrop-blur-md transition hover:border-[#C77D96]/55">
              <div className="flex items-start gap-2.5">
                <div className="grid h-7 w-7 shrink-0 place-items-center rounded-full bg-[#C77D96]/25 text-rose-200">
                  <MessageCircleHeart size={14} />
                </div>
                <div className="min-w-0 space-y-1">
                  <p className="text-xs italic leading-relaxed text-[#f2eaf5]">
                    &ldquo;{activeLook.quote}&rdquo;
                  </p>
                  <div className="flex items-center gap-1.5 text-[10px] text-white/75">
                    <span className="inline-flex gap-0.5">
                      <span className="h-1 w-1 rounded-full bg-rose-400 animate-bounce" />
                      <span className="h-1 w-1 rounded-full bg-rose-400 animate-bounce [animation-delay:120ms]" />
                      <span className="h-1 w-1 rounded-full bg-rose-400 animate-bounce [animation-delay:240ms]" />
                    </span>
                    <span>Ready to chat when you are</span>
                  </div>
                </div>
              </div>
            </div>

            <div className="grid grid-cols-2 gap-2 text-[11px] text-white/85">
              <div className="flex items-center gap-2 rounded-xl border border-white/15 bg-black/40 px-3 py-2 backdrop-blur-md">
                <ShieldCheck size={14} className="shrink-0 text-amber-300" />
                <span>18+ Private Space</span>
              </div>
              <div className="flex items-center gap-2 rounded-xl border border-white/15 bg-black/40 px-3 py-2 backdrop-blur-md">
                <Lock size={14} className="shrink-0 text-rose-300" />
                <span>Encrypted Sessions</span>
              </div>
            </div>
          </div>
        </aside>

        {/* Right Form Panel */}
        <section className="relative flex flex-col justify-center space-y-6 p-5 sm:p-8 lg:p-10">
          {/* Compact Mobile Companion Strip */}
          <div className="flex items-center gap-3 rounded-2xl border border-[var(--border)] bg-[var(--raised)]/60 p-2.5 lg:hidden">
            <div className="relative shrink-0">
              <Image
                src="/shanaya-auth.jpg"
                alt="Shanaya Mehra"
                width={44}
                height={44}
                className="h-11 w-11 rounded-full object-cover ring-2 ring-[var(--accent)]/50"
              />
              <span className="absolute bottom-0 right-0 h-2.5 w-2.5 rounded-full border-2 border-[var(--surface)] bg-emerald-400" />
            </div>
            <div className="min-w-0">
              <p className="truncate font-serif text-base text-[var(--text)]">Shanaya Mehra</p>
              <p className="truncate text-[11px] text-[var(--accent)]">Online · Delhi Resort Designer</p>
            </div>
          </div>

          {screen === 'register' && invitePreview?.valid && (
            <div className="rounded-2xl border border-[#D5AE78]/40 bg-[#D5AE78]/10 px-4 py-3 text-xs text-[var(--text)]">
              <p className="font-semibold text-[#D5AE78]">
                {invitePreview.inviter_name} invited you into Shanaya&apos;s world ✨
              </p>
              <p className="mt-0.5 text-[11px] text-[var(--muted)]">
                Create your account &amp; verify your email to unlock{' '}
                <strong className="text-[var(--text)]">+{invitePreview.invitee_credits} bonus credits</strong>.
              </p>
            </div>
          )}

          {(screen === 'sign-in' || screen === 'register') && (
            <div className="relative grid grid-cols-2 gap-1 rounded-2xl border border-[var(--border)] bg-[var(--raised)] p-1 text-xs font-medium">
              <span
                aria-hidden="true"
                className={`pointer-events-none absolute bottom-1 left-1 top-1 w-[calc(50%-6px)] rounded-xl border border-[var(--accent)]/35 bg-[var(--surface)] shadow-sm transition-transform duration-300 ease-out motion-reduce:transition-none ${
                  activeTab === 'register' ? 'translate-x-[calc(100%+4px)]' : 'translate-x-0'
                }`}
              />
              <Link
                href="/sign-in"
                onClick={() => setActiveTab('sign-in')}
                className={`relative z-10 flex items-center justify-center gap-1.5 rounded-xl py-2.5 transition-colors duration-200 ${
                  activeTab === 'sign-in'
                    ? 'text-[var(--accent)]'
                    : 'text-[var(--muted)] hover:text-[var(--text)]'
                }`}
              >
                <LogIn size={13} />
                <span>Sign in</span>
              </Link>
              <Link
                href="/register"
                onClick={() => setActiveTab('register')}
                className={`relative z-10 flex items-center justify-center gap-1.5 rounded-xl py-2.5 transition-colors duration-200 ${
                  activeTab === 'register'
                    ? 'text-[var(--accent)]'
                    : 'text-[var(--muted)] hover:text-[var(--text)]'
                }`}
              >
                <UserPlus size={13} />
                <span>Create account</span>
              </Link>
            </div>
          )}

          <div className="space-y-1.5">
            <p className="text-xs font-medium text-[var(--accent)]">Member Access</p>
            <h2 className="font-serif text-3xl text-[var(--text)] sm:text-4xl">{titles[screen]}</h2>
            <p className="text-sm leading-relaxed text-[var(--muted)]">{subtitles[screen]}</p>
          </div>

          <form onSubmit={submit} className="space-y-4">
            {showNameField && (
              <label className="block text-xs font-medium text-text">
                Your Name
                <div className="relative mt-1.5">
                  <UserIcon
                    size={16}
                    className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-lavender/70"
                  />
                  <input
                    className="input !h-11 !pl-11 !text-sm transition focus:shadow-[0_0_0_3px_rgba(199,125,150,0.16)]"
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

            {!linkScreen && !inOtpStep && !(screen === 'forgot-password' && forgotStep === 'new-password') && !(screen === 'reactivate' && token) && (
              <label className="block text-xs font-medium text-text">
                Email (User ID)
                <div className="relative mt-1.5">
                  <Mail
                    size={16}
                    className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-lavender/70"
                  />
                  <input
                    className="input !h-11 !pl-11 !pr-10 !text-sm transition focus:shadow-[0_0_0_3px_rgba(199,125,150,0.16)]"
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

            {inOtpStep && (
              <div className="space-y-4 rounded-2xl border border-[var(--border)] bg-[var(--raised)]/60 p-4">
                <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                  <div>
                    <p className="font-medium text-[var(--text)]">Enter 6-digit verification code</p>
                    <p className="mt-0.5 text-[var(--muted)]">
                      Sent to <strong className="text-[var(--text)]">{email}</strong> (expires in 5 min)
                    </p>
                    <p className="mt-1 text-[11px] text-[var(--muted)]">
                      If you don&apos;t see it in your inbox, please check your spam or junk folder.
                    </p>
                  </div>
                  {screen === 'register' && (
                    <button
                      type="button"
                      onClick={() => {
                        setEditingRegEmail(prev => !prev);
                        setNewRegEmail(email);
                      }}
                      className="font-medium text-[var(--accent)] hover:underline"
                    >
                      {editingRegEmail ? 'Cancel' : 'Change email'}
                    </button>
                  )}
                </div>

                {screen === 'register' && editingRegEmail && (
                  <div className="flex gap-2">
                    <input
                      type="email"
                      className="input !h-10 flex-1 !text-xs"
                      placeholder="new@example.com"
                      value={newRegEmail}
                      onChange={e => setNewRegEmail(e.target.value)}
                    />
                    <button
                      type="button"
                      onClick={handleChangeRegEmail}
                      disabled={busy}
                      className="rounded-xl bg-[var(--accent)] px-3 py-2 text-xs font-semibold text-[#17131E] hover:brightness-105 disabled:opacity-50"
                    >
                      Update
                    </button>
                  </div>
                )}

                <OtpInput value={otpCode} onChange={setOtpCode} disabled={busy} error={!!error} />

                <div className="flex items-center justify-between text-xs text-[var(--muted)]">
                  <span>Didn&apos;t receive the code?</span>
                  <button
                    type="button"
                    disabled={busy || resendSeconds > 0}
                    onClick={handleResendOtp}
                    className="font-medium text-champagne hover:underline disabled:cursor-not-allowed disabled:opacity-50"
                  >
                    {resendSeconds > 0 ? `Resend in ${resendSeconds}s` : 'Resend code'}
                  </button>
                </div>
              </div>
            )}

            {hasPassword && (
              <div className="space-y-1.5">
                <div className="flex items-center justify-between text-xs">
                  <label htmlFor="auth-password-input" className="font-medium text-text">
                    Password
                  </label>
                  {screen === 'sign-in' && (
                    <Link
                      href="/forgot-password"
                      className="text-[11px] font-medium text-champagne hover:text-[var(--text)] hover:underline"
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
                    className="input !h-11 !pl-11 !pr-11 !text-sm transition focus:shadow-[0_0_0_3px_rgba(199,125,150,0.16)]"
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
                    className="absolute right-2.5 top-1/2 -translate-y-1/2 rounded-lg p-1.5 text-lavender/70 transition hover:bg-raised hover:text-text"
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
                              : 'bg-border'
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
                {showConfirmPassword && (
                  <label className="mt-2 block text-xs font-medium text-text">
                    Confirm Password
                    <div className="relative mt-1.5">
                      <Lock
                        size={16}
                        className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-lavender/70"
                      />
                      <input
                        className="input !h-11 !pl-11 !pr-11 !text-sm transition focus:shadow-[0_0_0_3px_rgba(199,125,150,0.16)]"
                        type={showPassword ? 'text' : 'password'}
                        placeholder="Re-enter your password"
                        value={confirmPassword}
                        onChange={e => setConfirmPassword(e.target.value)}
                        autoComplete="new-password"
                        minLength={8}
                        maxLength={128}
                        required
                      />
                    </div>
                  </label>
                )}
                {screen === 'sign-in' && (
                  <label className="mt-2 flex cursor-pointer items-center gap-2 text-xs text-[var(--muted)]">
                    <input
                      type="checkbox"
                      checked={rememberMe}
                      onChange={e => setRememberMe(e.target.checked)}
                      className="accent-[#C77D96]"
                    />
                    <span>Remember me for 30 days</span>
                  </label>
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
              <div className="space-y-2.5 rounded-2xl border border-[var(--border)] bg-[var(--raised)]/60 p-3.5 text-xs">
                <p className="leading-relaxed text-[var(--muted)]">
                  Private space notices: conversations, profile preferences, and saved Moments are stored securely for your account.
                </p>
                <label className="flex cursor-pointer items-start gap-2.5 text-text">
                  <input
                    type="checkbox"
                    checked={adult}
                    onChange={e => setAdult(e.target.checked)}
                    required
                    className="mt-0.5 accent-[#C77D96]"
                  />
                  <span>I confirm I am at least 18 years old.</span>
                </label>
                <label className="flex cursor-pointer items-start gap-2.5 text-text">
                  <input
                    type="checkbox"
                    checked={acknowledged}
                    onChange={e => setAcknowledged(e.target.checked)}
                    required
                    className="mt-0.5 accent-[#C77D96]"
                  />
                  <span>I accept the terms, privacy notice, and space guidelines.</span>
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
                      ? regStep === 'otp'
                        ? 'Verify & Create Account'
                        : 'Send Verification Code'
                      : screen === 'forgot-password'
                      ? forgotStep === 'email'
                        ? 'Send Recovery Code'
                        : forgotStep === 'otp'
                        ? 'Verify Code'
                        : 'Reset Password'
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
              className="rounded-xl border border-rose-500/35 bg-rose-500/10 px-3.5 py-2.5 text-sm text-rose-600 dark:text-rose-300 animate-chat-in"
            >
              {error}
            </p>
          )}

          {message && (
            <div className="space-y-2 rounded-xl border border-[var(--border)] bg-[var(--raised)] p-3.5 text-sm text-[var(--text)] animate-chat-in">
              <p role="status">{message}</p>
              {isLocalhost && (
                <p className="text-xs text-[var(--muted)]">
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
            className="flex flex-wrap items-center justify-between gap-3 border-t border-[var(--border)] pt-4 text-xs"
            aria-label="Account navigation"
          >
            <div className="flex flex-wrap items-center gap-3 text-[var(--muted)]">
              {screen !== 'sign-in' && screen !== 'register' && (
                <Link href="/sign-in" className="text-[var(--accent)] hover:underline">
                  Back to Sign in
                </Link>
              )}
              <Link href="/reactivate" className="hover:text-[var(--text)] hover:underline">
                Reactivate account
              </Link>
              <Link href="/legal/terms" className="hover:text-[var(--text)] hover:underline">
                Terms
              </Link>
              <Link href="/legal/privacy" className="hover:text-[var(--text)] hover:underline">
                Privacy
              </Link>
              <Link href="/legal/about" className="hover:text-[var(--text)] hover:underline">
                About
              </Link>
            </div>
            <Link
              href="/chat"
              className="inline-flex items-center gap-1.5 rounded-full border border-[var(--border)] bg-[var(--raised)] px-3.5 py-1.5 text-xs font-medium text-[var(--accent)] transition hover:border-[var(--accent)]"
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
