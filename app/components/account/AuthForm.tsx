'use client';

import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { FormEvent, useEffect, useState } from 'react';
import { useAuth } from '../../../lib/auth-context';
import type { ApiModels } from '../../../lib/api/account-client';

export type AuthScreen = 'sign-in' | 'register' | 'verify-email' | 'forgot-password' | 'reset-password' | 'reactivate';
const titles: Record<AuthScreen, string> = { 'sign-in': 'Welcome back', register: 'Your story begins', 'verify-email': 'Make this space yours', 'forgot-password': 'Find your way back', 'reset-password': 'A fresh beginning', reactivate: 'Return to your space' };
const policy = process.env.NEXT_PUBLIC_POLICY_VERSION ?? 'development-v1';

export function AuthForm({ screen }: { screen: AuthScreen }) {
  const { accept, transport, clear } = useAuth();
  const router = useRouter();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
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
    // Tokens arrive in a fragment, never in an HTTP URL or analytics event.
    const consumeFragment = () => {
      const value = new URLSearchParams(window.location.hash.slice(1)).get('token');
      if (value) { setToken(value); setMessage(''); setError(''); window.history.replaceState(window.history.state, '', window.location.pathname); }
    };
    consumeFragment();
    setInteractive(true);
    setIsLocalhost(window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1');
    window.addEventListener('hashchange', consumeFragment);
    return () => window.removeEventListener('hashchange', consumeFragment);
  }, []);
  const submit = async (event: FormEvent) => {
    event.preventDefault(); setBusy(true); setError(''); setMessage('');
    try {
      if (screen === 'sign-in') {
        const result = await transport.request<ApiModels['AuthOutput']>('/auth/login', { method: 'POST', body: { email, password } satisfies ApiModels['LoginInput'] });
        accept(result); router.push('/chat');
      } else if (screen === 'verify-email') {
        if (!adult || !acknowledged) throw new Error('Confirm eligibility and review the development notices.');
        const body: ApiModels['VerificationInput'] = { token, password, display_name: name, adult_attested: true, terms_version: policy, privacy_version: policy, ai_disclosure_version: policy };
        accept(await transport.request<ApiModels['AuthOutput']>('/auth/email/verify', { method: 'POST', body })); router.push('/chat');
      } else if (screen === 'reset-password') {
        const result = await transport.request<ApiModels['Accepted']>('/auth/password/reset/confirm', { method: 'POST', body: { token, new_password: password } satisfies ApiModels['ResetInput'] });
        clear(true); setPassword(''); setToken(''); setMessage(result.message);
      } else if (screen === 'reactivate' && token) {
        accept(await transport.request<ApiModels['AuthOutput']>('/auth/reactivation/confirm', { method: 'POST', body: { token, password } satisfies ApiModels['ReactivateInput'] })); router.push('/chat');
      } else {
        const path = screen === 'register' ? '/auth/register' : screen === 'reactivate' ? '/auth/reactivation/request' : '/auth/password/reset/request';
        const result = await transport.request<ApiModels['Accepted']>(path, { method: 'POST', body: { email } satisfies ApiModels['EmailInput'] });
        setMessage(result.message);
      }
    } catch (reason) { if (!(reason instanceof DOMException && reason.name === 'AbortError')) setError(reason instanceof Error ? reason.message : 'Please try again.'); }
    finally { setBusy(false); }
  };
  const hasPassword = screen === 'sign-in' || screen === 'verify-email' || screen === 'reset-password' || (screen === 'reactivate' && !!token);
  const linkScreen = screen === 'verify-email' || screen === 'reset-password';
  return <section className="panel mx-auto max-w-lg space-y-5 p-6 sm:p-9"><p className="text-xs tracking-widest text-rose">SHANAYA · ACCOUNT</p><h2 className="font-serif text-4xl">{titles[screen]}</h2><p className="muted text-sm leading-6">A private space for adults 18+. Sign in to continue your conversations and saved Moments with Shanaya.</p>
    {screen === 'register' && <p className="text-xs text-lavender">Already have an account? <Link href="/sign-in" className="underline text-champagne font-medium">Sign in with your password</Link>.</p>}
    {screen === 'sign-in' && <p className="text-xs text-lavender">Don&apos;t have an account yet? <Link href="/register" className="underline text-champagne font-medium">Create an account</Link>.</p>}
    <form onSubmit={submit} className="space-y-4">
      {!linkScreen && !(screen === 'reactivate' && token) && <label className="block text-sm">Email<input className="input mt-2" type="email" autoComplete="email" value={email} onChange={e => setEmail(e.target.value)} required maxLength={320}/></label>}
      {screen === 'verify-email' && <label className="block text-sm">Display name<input className="input mt-2" value={name} autoComplete="nickname" onChange={e => setName(e.target.value)} required maxLength={30}/></label>}
      {hasPassword && <label className="block text-sm">Password<input className="input mt-2" aria-label="Password" type="password" value={password} onChange={e => setPassword(e.target.value)} autoComplete={screen === 'sign-in' || screen === 'reactivate' ? 'current-password' : 'new-password'} minLength={screen === 'sign-in' || screen === 'reactivate' ? 1 : 15} maxLength={128} required/><span className="muted mt-2 block text-xs">Use at least 15 characters when choosing a new password.</span></label>}
      {linkScreen && !token && !message && <p role="status" className="text-sm text-champagne">Open the link in your email to continue. <Link href={screen === 'verify-email' ? '/register' : '/forgot-password'} className="underline">Request a new link</Link>.</p>}
      {screen === 'verify-email' && <div className="space-y-4 rounded-2xl border border-white/10 p-4 text-sm"><p className="muted leading-6">Development notices ({policy}): account, conversation, and generated reply history are saved on the server. Private memory and ordinary-account retrieval are off. These notices are provisional, not final launch terms or a completed compliance review.</p><label className="flex items-start gap-3"><input type="checkbox" checked={adult} onChange={e => setAdult(e.target.checked)} required className="mt-1"/><span>I attest that I am at least 18 years old. This is a self-declaration, not age verification.</span></label><label className="flex items-start gap-3"><input type="checkbox" checked={acknowledged} onChange={e => setAcknowledged(e.target.checked)} required className="mt-1"/><span>I acknowledge the development terms, privacy notice, and AI-companion disclosure above.</span></label></div>}
      <button className="btn btn-primary w-full" disabled={!interactive || busy || (linkScreen && !token)}>{busy ? 'Please wait…' : hasPassword ? 'Continue' : 'Send email link'}</button>
    </form>
    {error && <p role="alert" className="text-sm text-[#f2a6ad]">{error}</p>}
    {message && (
      <div className="space-y-2 rounded-xl bg-plum/40 p-3 text-sm text-blush">
        <p role="status">{message}</p>
        {isLocalhost && (
          <p className="text-xs text-lavender">
            Local testing note: Open <a href="http://127.0.0.1:19050" target="_blank" rel="noreferrer" className="underline text-champagne font-medium">Mailpit Web UI (port 19050)</a> to view your verification message and link.
          </p>
        )}
      </div>
    )}
    <nav className="flex flex-wrap gap-4 text-xs text-blush" aria-label="Account navigation"><Link href="/sign-in">Sign in</Link><Link href="/register">Create account</Link><Link href="/forgot-password">Reset password</Link><Link href="/reactivate">Reactivate account</Link><Link href="/chat">Guest demo</Link></nav>
  </section>;
}
