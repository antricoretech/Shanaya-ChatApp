'use client';

import { useEffect, useState } from 'react';
import { RefreshCw, WifiOff } from 'lucide-react';
import { useAuth } from '../../lib/auth-context';

export function PwaManager() {
  const { user } = useAuth();
  const [offline, setOffline] = useState(false);
  const [reconnectedNotice, setReconnectedNotice] = useState(false);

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

    return () => {
      window.removeEventListener('offline', onOffline);
      window.removeEventListener('online', onOnline);
    };
  }, []);

  // Clear service worker static caches on sign-out for clean account switching
  useEffect(() => {
    if (user || typeof window === 'undefined' || !('serviceWorker' in window.navigator)) return;
    window.navigator.serviceWorker.controller?.postMessage('CLEAR_CACHES');
  }, [user]);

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
    </>
  );
}
