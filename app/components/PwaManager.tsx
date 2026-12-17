'use client';

import { useEffect, useState } from 'react';
import { Download, RefreshCw, WifiOff, X } from 'lucide-react';
import { useAuth } from '../../lib/auth-context';

interface BeforeInstallPromptEvent extends Event {
  prompt: () => Promise<void>;
  userChoice: Promise<{ outcome: 'accepted' | 'dismissed' }>;
}

const INSTALL_DISMISSED_KEY = 'shanaya.pwa.installDismissed';

export function PwaManager() {
  const { user } = useAuth();
  const [offline, setOffline] = useState(false);
  const [reconnectedNotice, setReconnectedNotice] = useState(false);
  const [installEvent, setInstallEvent] = useState<BeforeInstallPromptEvent | null>(null);
  const [iosInstallHint, setIosInstallHint] = useState(false);
  const [dismissed, setDismissed] = useState(true);

  useEffect(() => {
    if (typeof window === 'undefined') return;
    setOffline(!window.navigator.onLine);

    const onOffline = () => {
      setOffline(true);
      setReconnectedNotice(false);
    };
    const onOnline = () => {
      setOffline(false);
      setReconnectedNotice(true);
      window.setTimeout(() => setReconnectedNotice(false), 3500);
    };
    window.addEventListener('offline', onOffline);
    window.addEventListener('online', onOnline);

    // Register safe static-asset-only service worker (or retire if disabled via env)
    if ('serviceWorker' in window.navigator) {
      if (process.env.NEXT_PUBLIC_DISABLE_SW === 'true') {
        window.navigator.serviceWorker
          .getRegistrations()
          .then((regs) => Promise.all(regs.map((r) => r.unregister())))
          .catch(() => {});
        if ('caches' in window) {
          window.caches
            .keys()
            .then((keys) =>
              Promise.all(keys.filter((k) => k.startsWith('shanaya-')).map((k) => window.caches.delete(k)))
            )
            .catch(() => {});
        }
      } else if (process.env.NODE_ENV === 'production') {
        window.navigator.serviceWorker
          .register('/sw.js')
          .then((reg) => reg.update().catch(() => {}))
          .catch(() => {});
      }
    }

    // Detect installability only when not already running standalone
    const isStandalone =
      window.matchMedia('(display-mode: standalone)').matches ||
      Boolean((window.navigator as { standalone?: boolean }).standalone);
    const wasDismissed = window.localStorage.getItem(INSTALL_DISMISSED_KEY) === '1';
    setDismissed(wasDismissed || isStandalone);

    const onBeforeInstall = (e: Event) => {
      e.preventDefault();
      if (!isStandalone && !wasDismissed) {
        setInstallEvent(e as BeforeInstallPromptEvent);
        setDismissed(false);
      }
    };
    window.addEventListener('beforeinstallprompt', onBeforeInstall);

    const ua = window.navigator.userAgent;
    const isIos = /iPad|iPhone|iPod/.test(ua) && !(window as unknown as { MSStream?: unknown }).MSStream;
    const isSafari = /Safari/.test(ua) && !/CriOS|FxiOS|EdgiOS/.test(ua);
    if (isIos && isSafari && !isStandalone && !wasDismissed) {
      setIosInstallHint(true);
      setDismissed(false);
    }

    return () => {
      window.removeEventListener('offline', onOffline);
      window.removeEventListener('online', onOnline);
      window.removeEventListener('beforeinstallprompt', onBeforeInstall);
    };
  }, []);

  // Clear service worker static caches on sign-out for clean account switching
  useEffect(() => {
    if (user || typeof window === 'undefined' || !('serviceWorker' in window.navigator)) return;
    window.navigator.serviceWorker.controller?.postMessage('CLEAR_CACHES');
  }, [user]);

  const handleInstall = async () => {
    if (!installEvent) return;
    await installEvent.prompt();
    const choice = await installEvent.userChoice.catch(() => ({ outcome: 'dismissed' as const }));
    if (choice.outcome === 'accepted') {
      setInstallEvent(null);
      setDismissed(true);
    }
  };

  const dismissPrompt = () => {
    setDismissed(true);
    setInstallEvent(null);
    setIosInstallHint(false);
    if (typeof window !== 'undefined') {
      window.localStorage.setItem(INSTALL_DISMISSED_KEY, '1');
    }
  };

  return (
    <>
      {offline && (
        <div
          role="status"
          aria-live="polite"
          className="mb-4 flex items-center justify-between gap-3 rounded-2xl border border-amber-500/30 bg-amber-500/10 px-4 py-2.5 text-xs text-amber-800 dark:text-amber-200"
        >
          <span className="flex items-center gap-2">
            <WifiOff size={14} className="shrink-0" />
            <span>You are offline. Live chat, purchases, and account updates require a connection.</span>
          </span>
        </div>
      )}

      {reconnectedNotice && !offline && (
        <div
          role="status"
          aria-live="polite"
          className="mb-4 flex items-center gap-2 rounded-2xl border border-emerald-500/30 bg-emerald-500/10 px-4 py-2 text-xs text-emerald-700 dark:text-emerald-200"
        >
          <RefreshCw size={13} />
          <span>Connection restored.</span>
        </div>
      )}

      {!dismissed && (installEvent || iosInstallHint) && (
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-[var(--border)] bg-[var(--surface)] px-4 py-2.5 text-xs text-[var(--text)] shadow-sm">
          <div className="flex items-center gap-2">
            <Download size={14} className="shrink-0 text-[var(--accent)]" />
            {installEvent ? (
              <span>Add Shanaya to your home screen for a focused, full-screen experience.</span>
            ) : (
              <span>To install Shanaya on iOS, tap Share in Safari and choose &ldquo;Add to Home Screen.&rdquo;</span>
            )}
          </div>
          <div className="flex items-center gap-2">
            {installEvent && (
              <button
                type="button"
                onClick={() => void handleInstall()}
                className="rounded-full bg-[var(--accent)] px-3.5 py-1 text-xs font-semibold text-[var(--accent-ink)]"
              >
                Install App
              </button>
            )}
            <button
              type="button"
              onClick={dismissPrompt}
              aria-label="Dismiss install prompt"
              className="rounded-full p-1 text-[var(--muted)] hover:text-[var(--text)]"
            >
              <X size={14} />
            </button>
          </div>
        </div>
      )}
    </>
  );
}
