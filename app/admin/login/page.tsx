'use client';

import React, { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import { Shield, KeyRound, Lock, Mail, Eye, EyeOff, ArrowRight, AlertCircle, RefreshCw } from 'lucide-react';
import { adminFetch } from '../../../lib/admin-client';

export default function AdminLoginPage() {
  const router = useRouter();
  const [step, setStep] = useState<'credentials' | 'mfa'>('credentials');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [mfaCode, setMfaCode] = useState('');
  const [challengeToken, setChallengeToken] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    document.title = 'Shanaya — Operator Login';
    if (process.env.NODE_ENV !== 'production') {
      const devEmail = process.env.NEXT_PUBLIC_DEV_ADMIN_EMAIL;
      const devPass = process.env.NEXT_PUBLIC_DEV_ADMIN_PASSWORD;
      if (devEmail && !email) setEmail(devEmail);
      if (devPass && !password) setPassword(devPass);
    }
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const handleCredentialsSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);

    try {
      const res = await adminFetch<{
        challenge_token: string;
        mfa_required: boolean;
        email: string;
      }>('/auth/login', {
        method: 'POST',
        body: JSON.stringify({ email, password }),
      });

      if (!res.mfa_required) {
        const session = await adminFetch<{ admin: any; csrf_token: string }>('/auth/mfa/verify', {
          method: 'POST',
          body: JSON.stringify({
            challenge_token: res.challenge_token,
            code: '000000',
          }),
        });
        if (typeof window !== 'undefined') {
          sessionStorage.setItem('shanaya_admin_csrf', session.csrf_token);
        }
        router.push('/admin');
        return;
      }

      setChallengeToken(res.challenge_token);
      setStep('mfa');
    } catch (err: any) {
      setError(err.message || 'Authentication failed. Please verify credentials.');
    } finally {
      setLoading(false);
    }
  };

  const handleMfaSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);

    try {
      const res = await adminFetch<{
        admin: any;
        csrf_token: string;
      }>('/auth/mfa/verify', {
        method: 'POST',
        body: JSON.stringify({
          challenge_token: challengeToken,
          code: mfaCode,
        }),
      });

      if (typeof window !== 'undefined') {
        sessionStorage.setItem('shanaya_admin_csrf', res.csrf_token);
      }
      router.push('/admin');
    } catch (err: any) {
      setError(err.message || 'Invalid authenticator or recovery code.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="relative flex min-h-screen items-center justify-center bg-[#F8F5F1] p-4 sm:p-6">
      <div className="pointer-events-none fixed inset-0 bg-[radial-gradient(ellipse_at_50%_15%,rgba(199,125,150,0.16),transparent_55%)]" />

      <div className="relative w-full max-w-[420px] rounded-[28px] border border-[#E6DCE3] bg-white p-7 shadow-[0_24px_60px_rgba(34,26,36,0.08)] sm:p-9">
        <div className="mb-7 flex flex-col items-center text-center">
          <div className="mb-4 grid h-14 w-14 place-items-center rounded-2xl bg-gradient-to-br from-[#7e496a] to-[#35253f] text-[#F5D6A8] shadow-md">
            <Shield size={26} />
          </div>
          <p className="text-[10px] font-semibold uppercase tracking-[0.2em] text-[#8E4B68]">
            Shanaya Admin
          </p>
          <h1 className="mt-1 font-serif text-3xl font-semibold tracking-tight text-[#221A24]">
            Operator Console
          </h1>
          <p className="mt-1 text-xs text-[#6B5A6E]">
            Isolated Administration &amp; RBAC Portal
          </p>
        </div>

        {error && (
          <div role="alert" className="mb-5 flex items-start gap-2 rounded-xl border border-rose-300 bg-rose-50 p-3 text-xs text-rose-700">
            <AlertCircle size={16} className="mt-0.5 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        {step === 'credentials' ? (
          <form onSubmit={handleCredentialsSubmit} className="space-y-4">
            <div>
              <label htmlFor="admin-email-input" className="mb-1.5 block text-xs font-medium text-[#4A3B4D]">
                Administrator Email
              </label>
              <div className="relative">
                <Mail size={16} className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-[#8A758E]" />
                <input
                  id="admin-email-input"
                  type="text"
                  required
                  autoComplete="username"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="admin@quietchat.in"
                  className="h-11 w-full rounded-xl border border-[#DFD3DC] bg-[#FAF7F4] pl-10 pr-4 text-sm text-[#221A24] placeholder:text-[#9D8AA1] focus:border-[#8E4B68] focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#8E4B68]/15"
                />
              </div>
            </div>

            <div>
              <label htmlFor="admin-password-input" className="mb-1.5 block text-xs font-medium text-[#4A3B4D]">
                Password
              </label>
              <div className="relative">
                <Lock size={16} className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-[#8A758E]" />
                <input
                  id="admin-password-input"
                  type={showPassword ? 'text' : 'password'}
                  required
                  autoComplete="current-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Enter your password"
                  className="h-11 w-full rounded-xl border border-[#DFD3DC] bg-[#FAF7F4] pl-10 pr-11 text-sm text-[#221A24] placeholder:text-[#9D8AA1] focus:border-[#8E4B68] focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#8E4B68]/15"
                />
                <button
                  type="button"
                  aria-label={showPassword ? 'Hide password' : 'Show password'}
                  onClick={() => setShowPassword((prev) => !prev)}
                  className="absolute right-2.5 top-1/2 -translate-y-1/2 rounded-lg p-1.5 text-[#7A667E] transition hover:bg-[#EFE7EE] hover:text-[#221A24]"
                >
                  {showPassword ? <EyeOff size={16} /> : <Eye size={16} />}
                </button>
              </div>
            </div>

            <button
              type="submit"
              disabled={loading}
              className="mt-2 flex h-11 w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-[#7e496a] to-[#b56384] text-sm font-semibold text-white shadow-sm transition hover:brightness-105 active:scale-[0.99] disabled:opacity-50"
            >
              {loading ? (
                <>
                  <RefreshCw size={16} className="animate-spin" />
                  <span>Verifying Credentials…</span>
                </>
              ) : (
                <>
                  <span>Continue to MFA</span>
                  <ArrowRight size={16} />
                </>
              )}
            </button>
          </form>
        ) : (
          <form onSubmit={handleMfaSubmit} className="space-y-4">
            <div className="mb-2 rounded-xl border border-[#E6DCE3] bg-[#FAF7F4] p-3 text-center text-xs text-[#5E4D61]">
              Step 2: Enter the 6-digit TOTP code from your Authenticator app or an 8-character recovery code.
            </div>

            <div>
              <label htmlFor="admin-mfa-input" className="mb-1.5 block text-xs font-medium text-[#4A3B4D]">
                Authenticator / Recovery Code
              </label>
              <div className="relative">
                <input
                  id="admin-mfa-input"
                  type="text"
                  required
                  autoFocus
                  value={mfaCode}
                  onChange={(e) => setMfaCode(e.target.value)}
                  placeholder="123456 or ABCD-EFGH"
                  className="h-11 w-full rounded-xl border border-[#DFD3DC] bg-[#FAF7F4] px-4 text-center font-mono text-lg tracking-widest text-[#221A24] placeholder:text-[#9D8AA1] focus:border-[#8E4B68] focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#8E4B68]/15"
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={loading}
              className="mt-2 flex h-11 w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-[#7e496a] to-[#c79557] text-sm font-semibold text-white shadow-sm transition hover:brightness-105 active:scale-[0.99] disabled:opacity-50"
            >
              {loading ? (
                <>
                  <RefreshCw size={16} className="animate-spin" />
                  <span>Verifying Code…</span>
                </>
              ) : (
                <>
                  <KeyRound size={16} />
                  <span>Verify &amp; Enter Console</span>
                </>
              )}
            </button>

            <button
              type="button"
              onClick={() => {
                setStep('credentials');
                setMfaCode('');
              }}
              className="mt-2 w-full py-1 text-center text-xs font-medium text-[#6B5A6E] hover:text-[#221A24]"
            >
              ← Back to credentials
            </button>
          </form>
        )}

        <div className="mt-7 border-t border-[#EEE6EC] pt-4 text-center text-[11px] text-[#7D6B80]">
          Provisioned via <code className="text-blush">python scripts/admin_cli.py provision</code>
        </div>
      </div>
    </div>
  );
}
