'use client';
import { FormEvent, useEffect, useState } from 'react';
import { useAuth } from '../../../lib/auth-context';
import type { ApiModels, AccountUser } from '../../../lib/api/account-client';
import { AccountPrivateMemory } from './AccountPrivateMemory';

export function AccountProfile() {
  const { user, transport, refresh, logout, clear } = useAuth();
  const [name, setName] = useState(user?.display_name ?? '');
  const [sessions, setSessions] = useState<ApiModels['SessionOutput'][]>([]);
  const [notifications, setNotifications] = useState(false);
  const [defaultMode, setDefaultMode] = useState<ApiModels['PreferencesOutput']['default_conversation_mode']>('auto');
  const [languagePreference, setLanguagePreference] = useState<ApiModels['PreferencesOutput']['language_preference']>('auto');
  const [adultOptIn, setAdultOptIn] = useState(false);
  const [password, setPassword] = useState('');
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');
  const perform = async (work: () => Promise<void>) => {
    setBusy(true); setError(''); setMessage('');
    try { await work(); } catch (reason) { if (!(reason instanceof DOMException && reason.name === 'AbortError')) setError(reason instanceof Error ? reason.message : 'Please try again.'); }
    finally { setBusy(false); }
  };
  useEffect(() => {
    let active = true;
    void Promise.all([transport.request<ApiModels['SessionOutput'][]>('/auth/sessions'), transport.request<ApiModels['PreferencesOutput']>('/me/preferences')])
      .then(([items, prefs]) => { if (active) { setSessions(items); setNotifications(prefs.release_notifications); setDefaultMode(prefs.default_conversation_mode); setLanguagePreference(prefs.language_preference); setAdultOptIn(Boolean(prefs.adult_intimacy_opt_in)); } })
      .catch(reason => { if (active && !(reason instanceof DOMException && reason.name === 'AbortError')) setError('Account controls could not be loaded. Refresh and try again.'); });
    return () => { active = false; };
  }, [transport]);
  if (!user) return null;
  const save = (event: FormEvent) => { event.preventDefault(); void perform(async () => {
    await transport.request<AccountUser>('/me', { method: 'PATCH', body: { display_name: name } satisfies ApiModels['ProfileInput'] });
    await refresh(); setMessage('Profile saved.');
  }); };
  const disable = (deletion: boolean) => void perform(async () => {
    if (!window.confirm(deletion ? 'Request permanent deletion? Primary data is targeted for removal within 24 hours while the worker is running. Backup limitations apply.' : 'Deactivate this account and revoke all sessions? Your data will be retained for reactivation.')) return;
    const result = await transport.request<ApiModels['AuthOutput']>('/auth/reauthenticate', { method: 'POST', body: { password } satisfies ApiModels['PasswordInput'] });
    // Rotate first, then execute the sensitive action with the fresh CSRF.
    transport.setCsrf(result.csrf_token);
    if (deletion) await transport.request<ApiModels['DeletionStatusOutput']>('/me', { method: 'DELETE' });
    else await transport.request<void>('/me/deactivate', { method: 'POST' });
    setPassword(''); clear(true);

  });
  const updatePreferences = (patch: Partial<ApiModels['PreferencesOutput']>) => void perform(async () => {
    const result = await transport.request<ApiModels['PreferencesOutput']>('/me/preferences', {
      method: 'PATCH', body: { release_notifications: notifications, default_conversation_mode: defaultMode,
        language_preference: languagePreference, adult_intimacy_opt_in: adultOptIn, ...patch },
    });
    setNotifications(result.release_notifications); setDefaultMode(result.default_conversation_mode);
    setLanguagePreference(result.language_preference); setAdultOptIn(Boolean(result.adult_intimacy_opt_in)); setMessage('Preference saved.');
  });
  const downloadExport = () => void perform(async () => {
    if (!password) throw new Error('Enter your current password to confirm the export.');
    const auth = await transport.request<ApiModels['AuthOutput']>('/auth/reauthenticate', { method: 'POST', body: { password } });
    transport.setCsrf(auth.csrf_token);
    const payload = await transport.request<Record<string, unknown>>('/me/export');
    const href = URL.createObjectURL(new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' }));
    const anchor = document.createElement('a'); anchor.href = href;
    anchor.download = `shanaya-account-export-${new Date().toISOString().slice(0, 10)}.json`;
    anchor.click(); URL.revokeObjectURL(href); setMessage('Your account export has been downloaded.');
  });
  return <div className="mx-auto max-w-4xl space-y-6"><div className="panel p-6"><h2 className="font-serif text-4xl">Your private corner</h2><p className="muted mt-2 text-sm">{user.email} · Email verified · Eligibility self-attested, not age verified</p></div>
    <div className="grid gap-5 md:grid-cols-2"><form onSubmit={save} className="panel space-y-4 p-6"><h3 className="font-semibold">Personal details</h3><label className="block text-sm">Display name<input className="input mt-2" maxLength={30} required value={name} onChange={e => setName(e.target.value)}/></label><button className="btn btn-primary" disabled={busy}>Save profile</button><p className="muted text-xs">Saved to your account. Demo preferences are never uploaded.</p></form>
      <section className="panel space-y-4 p-6"><h3 className="font-semibold">Conversation preferences</h3>
        <label className="block text-sm">Default conversation mode<select className="input mt-2" value={defaultMode} disabled={busy} onChange={e => updatePreferences({ default_conversation_mode: e.target.value as ApiModels['PreferencesOutput']['default_conversation_mode'] })}><option value="auto">Auto</option><option value="romantic">Romantic</option><option value="sensual_romance">Sensual Romance</option><option value="adult_intimacy" disabled={!adultOptIn}>Adult Intimacy (18+){!adultOptIn ? ' — Opt-in required below' : ''}</option><option value="playful">Playful</option><option value="deep_connection">Deep Connection</option></select></label>
        <label className="block text-sm">Preferred language<select className="input mt-2" value={languagePreference} disabled={busy} onChange={e => updatePreferences({ language_preference: e.target.value as ApiModels['PreferencesOutput']['language_preference'] })}><option value="auto">Follow the conversation</option><option value="english">English</option><option value="hindi">Hindi</option><option value="hinglish">Hinglish</option><option value="gujarati">Gujarati</option><option value="marathi">Marathi</option><option value="punjabi">Punjabi</option><option value="bengali">Bengali</option><option value="tamil">Tamil</option><option value="telugu">Telugu</option><option value="urdu">Urdu</option><option value="spanish">Spanish</option><option value="french">French</option><option value="german">German</option><option value="portuguese">Portuguese</option><option value="arabic">Arabic</option></select></label>
        <label className="flex items-start gap-3 text-sm rounded-xl border border-white/10 p-3 bg-charcoal/50"><input type="checkbox" checked={adultOptIn} disabled={busy} onChange={e => updatePreferences({ adult_intimacy_opt_in: e.target.checked, ...(e.target.checked ? {} : defaultMode === 'adult_intimacy' ? { default_conversation_mode: 'auto' } : {}) })} className="mt-1"/><div><span className="font-medium text-ivory">Adult Intimacy Mode (18+)</span><p className="muted text-xs leading-5 mt-1">Permits consensual adult relationship and intimacy discussions within creative companion roleplay. Strictly non-graphic and adheres to adult safety boundaries; respects stop requests immediately. Can be turned off at any time.</p></div></label>
        <label className="flex items-start gap-3 text-sm"><input type="checkbox" checked={notifications} disabled={busy} onChange={e => updatePreferences({ release_notifications: e.target.checked })}/><span>Release notifications</span></label><p className="muted text-xs leading-5">Your preferred language is a fallback when the current message is unclear; clear conversational language and explicit requests take precedence. Selecting a release reminder schedules local email through Mailpit; turning notifications off removes reminders. Push delivery is not configured.</p></section>
      <section className="panel space-y-4 p-6"><h3 className="font-semibold">Account sessions</h3>{sessions.map(session => <div key={session.id} className="flex items-center justify-between gap-3 text-xs"><p>{session.is_current ? 'This session' : 'Other session'}<span className="muted block">Started {new Date(session.created_at).toLocaleString()}</span></p>{!session.is_current && <button className="text-blush" disabled={busy} onClick={() => void perform(async () => { await transport.request<void>(`/auth/sessions/${session.id}`, { method: 'DELETE' }); setSessions(previous => previous.filter(item => item.id !== session.id)); })}>Revoke session</button>}</div>)}<div className="flex flex-wrap gap-3"><button className="btn btn-outline" disabled={busy} onClick={() => void perform(() => logout())}>Sign out</button><button className="text-xs text-blush" disabled={busy} onClick={() => void perform(() => logout(true))}>Sign out all sessions</button></div></section>
      <AccountPrivateMemory />
      <section className="panel space-y-4 p-6"><h3 className="font-semibold">Privacy & account controls</h3><p className="muted text-xs leading-6">Deactivation retains your data and permits email reactivation. Deletion revokes access immediately; the worker targets primary-data removal within 24 hours and provides status monitoring on this device while the worker is running. Local operator backups are separate files and are not changed by account deletion. Security metadata retention is provisionally 30 days; final launch policies are pending review.</p><label className="block text-sm">Confirm current password<input className="input mt-2" type="password" autoComplete="current-password" value={password} onChange={e => setPassword(e.target.value)} maxLength={128}/></label><div className="flex flex-wrap gap-4"><button className="btn btn-outline" disabled={busy || !password} onClick={() => void downloadExport()}>Download my data</button><button disabled={busy || !password} className="text-sm text-blush" onClick={() => disable(false)}>Deactivate account</button><button disabled={busy || !password} className="text-sm text-[#f2a6ad]" onClick={() => disable(true)}>Delete account</button></div><p className="muted text-xs">Exports include profile and privacy preferences, acknowledgements, conversations, messages, private memory notes, membership, unlocks, favourites, and reminder records. Credentials and session secrets are excluded.</p></section>
    </div>{message && <p role="status" className="text-sm text-blush">{message}</p>}{error && <p role="alert" className="text-sm text-[#f2a6ad]">{error}</p>}
  </div>;
}
