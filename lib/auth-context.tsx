'use client';

import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';
import { ApiFailure, AccountTransport, type AccountUser, type ApiModels } from './api/account-client';

interface AuthState {
  user: AccountUser | null;
  loading: boolean;
  revision: number;
  error: string | null;
  transport: AccountTransport;
  login: (email: string, password: string) => Promise<void>;
  accept: (result: ApiModels['AuthOutput']) => void;
  refresh: () => Promise<void>;
  logout: (all?: boolean) => Promise<void>;
  clear: (broadcast?: boolean) => void;
}
const Context = createContext<AuthState | null>(null);
const guestTransport = new AccountTransport(() => {});
const guest: AuthState = { user: null, loading: false, revision: 0, error: null, transport: guestTransport,
  login: async () => {}, accept: () => {}, refresh: async () => {}, logout: async () => {}, clear: () => {} };

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<AccountUser | null>(null);
  const [loading, setLoading] = useState(true);
  const [revision, setRevision] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const channel = useRef<BroadcastChannel | null>(null);
  const userId = useRef<string | null>(null);
  const refreshSequence = useRef(0);
  const transportRef = useRef<AccountTransport | null>(null);
  const clear = useCallback((broadcast = false) => { transportRef.current?.clear(); userId.current = null; setUser(null); setRevision(value => value + 1); if (broadcast) channel.current?.postMessage('changed'); }, []);
  if (!transportRef.current) transportRef.current = new AccountTransport(() => {
    // A public/pre-authentication 401 (especially the initial /me probe) must
    // not invalidate concurrent login or registration requests on this same
    // transport. Once an account exists, a 401 still revokes its browser state.
    if (userId.current) clear();
  });
  const transport = transportRef.current;
  const refresh = useCallback(async () => {
    const sequence = ++refreshSequence.current;
    try {
      const result = await transport.request<AccountUser>('/me');
      if (sequence !== refreshSequence.current) return;
      if (userId.current && userId.current !== result.id) { transport.clear(); setRevision(value => value + 1); }
      userId.current = result.id; setUser(result); setError(null);
    } catch (reason) { if (sequence === refreshSequence.current && !(reason instanceof DOMException && reason.name === 'AbortError')) {
      const unauthenticated = reason instanceof ApiFailure && reason.status === 401;
      if (!unauthenticated || userId.current) clear();
      setError(unauthenticated ? null : 'Account service unavailable. Account data has been hidden. Retry to reconnect. Guest data stays local.');
    } }
    finally { if (sequence === refreshSequence.current) setLoading(false); }
  }, [transport, clear]);
  useEffect(() => {
    void refresh();
    const onFocus = () => { void refresh(); };
    window.addEventListener('focus', onFocus);
    const onVisibility = () => { if (document.visibilityState === 'visible') void refresh(); };
    document.addEventListener('visibilitychange', onVisibility);
    if (typeof BroadcastChannel !== 'undefined') {
      channel.current = new BroadcastChannel('shanaya-account-change');
      channel.current.onmessage = () => { clear(); setLoading(true); void refresh(); };
    }
    return () => { window.removeEventListener('focus', onFocus); document.removeEventListener('visibilitychange', onVisibility); channel.current?.close(); transport.clear(); };
  }, [refresh, clear, transport]);
  const accept = (result: ApiModels['AuthOutput']) => {
    refreshSequence.current++; clear(); setError(null); transport.setCsrf(result.csrf_token); userId.current = result.user.id; setUser(result.user); setLoading(false);
    channel.current?.postMessage('changed');
  };
  const login = useCallback(async (email: string, password: string) => {
    setLoading(true);
    setError(null);
    try {
      const result = await transport.request<ApiModels['AuthOutput']>('/auth/login', {
        method: 'POST',
        body: { email, password } satisfies ApiModels['LoginInput'],
      });
      accept(result);
    } catch (err: any) {
      setError(err.message || 'Login failed.');
      throw err;
    } finally {
      setLoading(false);
    }
  }, [transport]);
  const logout = async (all = false) => {
    await transport.request<void>(all ? '/auth/logout-all' : '/auth/logout', { method: 'POST' });
    clear(); channel.current?.postMessage('changed');
  };
  return <Context.Provider value={{ user, loading, revision, error, transport, login, accept, refresh, logout, clear }}>{children}</Context.Provider>;
}

export function useAuth() { return useContext(Context) ?? guest; }
