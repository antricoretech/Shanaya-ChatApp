'use client';

import React, { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import { Shield, KeyRound, Lock, ArrowRight, AlertCircle, RefreshCw } from 'lucide-react';
import { adminFetch } from '../../../lib/admin-client';

export default function AdminLoginPage() {
  const router = useRouter();
  const [step, setStep] = useState<'credentials' | 'mfa'>('credentials');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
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
    <div className="min-h-screen bg-[#130f1a] flex items-center justify-center p-4">
      <div className="pointer-events-none fixed inset-0 bg-[radial-gradient(ellipse_at_50%_20%,rgba(199,125,150,0.12),transparent_50%)]" />

      <div className="relative w-full max-w-md rounded-2xl bg-[#1d1527] border border-white/10 p-8 shadow-2xl backdrop-blur-xl">
        <div className="flex flex-col items-center text-center mb-6">
          <div className="p-3 rounded-2xl bg-gradient-to-br from-[#7e496a] to-[#35253f] border border-white/10 text-champagne mb-4 shadow-lg">
            <Shield size={28} />
          </div>
          <h1 className="font-serif text-2xl font-semibold text-ivory tracking-wide">
            Operator Console V1
          </h1>
          <p className="text-xs text-lavender mt-1">
            Isolated Local Administration & RBAC Portal
          </p>
        </div>

        {error && (
          <div role="alert" className="mb-5 p-3 rounded-xl bg-rose/10 border border-rose/30 text-blush text-xs flex items-start gap-2">
            <AlertCircle size={16} className="shrink-0 mt-0.5" />
            <span>{error}</span>
          </div>
        )}

        {step === 'credentials' ? (
          <form onSubmit={handleCredentialsSubmit} className="space-y-4">
            <div>
              <label className="block text-xs font-medium text-lavender mb-1.5">
                Administrator Email
              </label>
              <div className="relative">
                <input
                  type="text"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="admin"
                  className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-4 py-2.5 text-sm text-ivory placeholder-lavender/40 focus:outline-none focus:border-blush focus:ring-1 focus:ring-blush"
                />
              </div>
            </div>

            <div>
              <label className="block text-xs font-medium text-lavender mb-1.5">
                Password
              </label>
              <div className="relative">
                <input
                  type="password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••••••••••"
                  className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-4 py-2.5 text-sm text-ivory placeholder-lavender/40 focus:outline-none focus:border-blush focus:ring-1 focus:ring-blush"
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={loading}
              className="w-full py-2.5 rounded-xl bg-gradient-to-r from-[#7e496a] to-[#c77d96] text-ivory font-medium text-sm flex items-center justify-center gap-2 hover:opacity-90 transition-opacity disabled:opacity-50 mt-2"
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
            <div className="p-3 rounded-xl bg-white/5 border border-white/10 text-xs text-lavender text-center mb-2">
              Step 2: Enter the 6-digit TOTP code from your Authenticator app or an 8-character recovery code.
            </div>

            <div>
              <label className="block text-xs font-medium text-lavender mb-1.5">
                Authenticator / Recovery Code
              </label>
              <div className="relative">
                <input
                  type="text"
                  required
                  autoFocus
                  value={mfaCode}
                  onChange={(e) => setMfaCode(e.target.value)}
                  placeholder="123456 or ABCD-EFGH"
                  className="w-full rounded-xl bg-[#130f1a] border border-white/10 px-4 py-2.5 text-center font-mono text-lg tracking-widest text-ivory placeholder-lavender/30 focus:outline-none focus:border-blush focus:ring-1 focus:ring-blush"
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={loading}
              className="w-full py-2.5 rounded-xl bg-gradient-to-r from-[#7e496a] to-[#d5ae78] text-ivory font-medium text-sm flex items-center justify-center gap-2 hover:opacity-90 transition-opacity disabled:opacity-50 mt-2 shadow-md"
            >
              {loading ? (
                <>
                  <RefreshCw size={16} className="animate-spin" />
                  <span>Verifying Code…</span>
                </>
              ) : (
                <>
                  <KeyRound size={16} />
                  <span>Verify & Enter Console</span>
                </>
              )}
            </button>

            <button
              type="button"
              onClick={() => {
                setStep('credentials');
                setMfaCode('');
              }}
              className="w-full text-xs text-lavender hover:text-ivory text-center mt-2 py-1"
            >
              ← Back to credentials
            </button>
          </form>
        )}

        <div className="mt-8 pt-4 border-t border-white/5 text-center text-[11px] text-lavender/60">
          Provisioned via <code className="text-blush">python scripts/admin_cli.py provision</code>
        </div>
      </div>
    </div>
  );
}
