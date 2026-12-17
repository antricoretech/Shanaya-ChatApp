'use client';

import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';
import { useAuth } from './auth-context';

export type ThemeName = 'atelier' | 'rose-midnight';

const STORAGE_KEY = 'shanaya:theme';
const COOKIE_NAME = 'shanaya_theme';
const VALID_THEMES = new Set<ThemeName>(['atelier', 'rose-midnight']);

export function normalizeTheme(value: unknown): ThemeName {
  return typeof value === 'string' && VALID_THEMES.has(value as ThemeName) ? (value as ThemeName) : 'atelier';
}

function readLocalTheme(): ThemeName {
  if (typeof window === 'undefined') return 'atelier';
  try {
    const match = document.cookie.match(/(?:^|;\s*)shanaya_theme=(atelier|rose-midnight)/);
    if (match) return normalizeTheme(match[1]);
    return normalizeTheme(window.localStorage.getItem(STORAGE_KEY));
  } catch {
    return 'atelier';
  }
}

export function applyThemeToDocument(theme: ThemeName): void {
  if (typeof document === 'undefined') return;
  const root = document.documentElement;
  root.dataset.theme = theme;
  root.style.colorScheme = theme === 'rose-midnight' ? 'dark' : 'light';
  const meta = document.querySelector('meta[name="theme-color"]');
  if (meta) {
    meta.setAttribute('content', theme === 'rose-midnight' ? '#17141D' : '#FAF7F4');
  }
  try {
    window.localStorage.setItem(STORAGE_KEY, theme);
    document.cookie = `${COOKIE_NAME}=${theme}; Path=/; Max-Age=31536000; SameSite=Lax`;
  } catch {}
}

function clearThemeHint(): void {
  if (typeof document === 'undefined') return;
  try {
    window.localStorage.removeItem(STORAGE_KEY);
    document.cookie = `${COOKIE_NAME}=; Path=/; Max-Age=0; SameSite=Lax`;
  } catch {}
}

type ThemeContextValue = {
  theme: ThemeName;
  source: 'default' | 'local' | 'account';
  saving: boolean;
  error: string;
  setTheme: (next: ThemeName) => void;
  retrySync: () => void;
};

const ThemeContext = createContext<ThemeContextValue>({
  theme: 'atelier',
  source: 'default',
  saving: false,
  error: '',
  setTheme: () => {},
  retrySync: () => {},
});

export function ThemeProvider({ children }: { children: React.ReactNode }) {
  const { user, transport } = useAuth();
  const [theme, setThemeState] = useState<ThemeName>('atelier');
  const [source, setSource] = useState<'default' | 'local' | 'account'>('default');
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const seqRef = useRef(0);
  const pendingThemeRef = useRef<ThemeName | null>(null);
  const prevUserIdRef = useRef<string | null>(null);

  // Hydrate from pre-paint local hint on mount
  useEffect(() => {
    const local = readLocalTheme();
    setThemeState(local);
    applyThemeToDocument(local);
    setSource(local === 'atelier' ? 'default' : 'local');
  }, []);

  // Sync authoritative account theme on login / user transition
  useEffect(() => {
    const currentId = user?.id ?? null;
    if (prevUserIdRef.current && prevUserIdRef.current !== currentId) {
      // Account switched or logged out: clear prior account's local hint
      clearThemeHint();
      if (!currentId) {
        setThemeState('atelier');
        applyThemeToDocument('atelier');
        setSource('default');
        setError('');
      }
    }
    prevUserIdRef.current = currentId;

    if (!currentId) return;
    let active = true;
    const mySeq = ++seqRef.current;
    void transport
      .request<{ theme: ThemeName; source: 'account' | 'default' }>('/me/appearance')
      .then((res) => {
        if (!active || mySeq !== seqRef.current) return;
        const resolved = normalizeTheme(res.theme);
        setThemeState(resolved);
        applyThemeToDocument(resolved);
        setSource(res.source === 'account' ? 'account' : 'default');
        setError('');
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [user?.id, transport]);

  const persistTheme = useCallback(
    (next: ThemeName) => {
      if (!user) return;
      const mySeq = ++seqRef.current;
      pendingThemeRef.current = next;
      setSaving(true);
      setError('');
      void transport
        .request<{ theme: ThemeName; source: 'account' | 'default' }>('/me/appearance', {
          method: 'PATCH',
          body: JSON.stringify({ theme: next }),
        })
        .then((res) => {
          if (mySeq !== seqRef.current) return;
          const confirmed = normalizeTheme(res.theme);
          setThemeState(confirmed);
          applyThemeToDocument(confirmed);
          setSource('account');
          pendingThemeRef.current = null;
        })
        .catch(() => {
          if (mySeq !== seqRef.current) return;
          setError('Could not save appearance to your account. Retry to sync.');
        })
        .finally(() => {
          if (mySeq === seqRef.current) setSaving(false);
        });
    },
    [user, transport],
  );

  const setTheme = useCallback(
    (next: ThemeName) => {
      const normalized = normalizeTheme(next);
      setThemeState(normalized);
      applyThemeToDocument(normalized);
      setSource(user ? 'account' : 'local');
      if (user) {
        persistTheme(normalized);
      }
    },
    [user, persistTheme],
  );

  const retrySync = useCallback(() => {
    persistTheme(pendingThemeRef.current ?? theme);
  }, [persistTheme, theme]);

  return (
    <ThemeContext.Provider value={{ theme, source, saving, error, setTheme, retrySync }}>
      {children}
    </ThemeContext.Provider>
  );
}

export function useTheme(): ThemeContextValue {
  return useContext(ThemeContext);
}
