'use client';

import React, { useCallback, useEffect, useRef, useState } from 'react';
import { usePathname, useRouter } from 'next/navigation';
import { X } from 'lucide-react';

export interface EligiblePopup {
  id: string;
  offer_id: string | null;
  name: string;
  title: string;
  description: string;
  cta_label: string;
  cta_url: string;
  secondary_cta_label: string | null;
  secondary_cta_url: string | null;
  close_label: string;
  desktop_media_url: string | null;
  mobile_media_url: string | null;
  display_trigger: 'on_open' | 'after_delay' | 'on_navigation';
  delay_seconds: number;
  frequency: 'once_per_campaign' | 'once_per_session' | 'daily' | 'every_visit';
  priority: number;
}

function detectDevice(): 'desktop' | 'mobile' | 'tablet' {
  if (typeof window === 'undefined') return 'desktop';
  const w = window.innerWidth;
  if (w < 640) return 'mobile';
  if (w < 1024) return 'tablet';
  return 'desktop';
}

export function canShowPopupForFrequency(popup: EligiblePopup): boolean {
  if (typeof window === 'undefined') return false;
  const key = `shanaya_popup_seen_${popup.id}`;
  if (popup.frequency === 'every_visit') return true;
  if (popup.frequency === 'once_per_session') {
    return !window.sessionStorage.getItem(key);
  }
  if (popup.frequency === 'once_per_campaign') {
    return !window.localStorage.getItem(key);
  }
  if (popup.frequency === 'daily') {
    const raw = window.localStorage.getItem(key);
    if (!raw) return true;
    const today = new Date().toISOString().slice(0, 10);
    return raw !== today;
  }
  return true;
}

export function markPopupSeen(popup: EligiblePopup): void {
  if (typeof window === 'undefined') return;
  const key = `shanaya_popup_seen_${popup.id}`;
  if (popup.frequency === 'once_per_session') {
    window.sessionStorage.setItem(key, '1');
  } else if (popup.frequency === 'once_per_campaign') {
    window.localStorage.setItem(key, '1');
  } else if (popup.frequency === 'daily') {
    window.localStorage.setItem(key, new Date().toISOString().slice(0, 10));
  }
}

export function PopupDisplayEngine() {
  const pathname = usePathname() || '/home';
  const router = useRouter();
  const [activePopup, setActivePopup] = useState<EligiblePopup | null>(null);
  const [device, setDevice] = useState<'desktop' | 'mobile' | 'tablet'>('desktop');
  const shownInVisitRef = useRef<Set<string>>(new Set());
  const closeBtnRef = useRef<HTMLButtonElement | null>(null);

  const trackEvent = useCallback(
    async (popupId: string, eventType: 'impression' | 'click' | 'dismiss') => {
      try {
        await fetch('/api/v1/promotions/events', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            entity_type: 'popup',
            entity_id: popupId,
            event_type: eventType,
            device_type: detectDevice(),
            page_path: pathname,
          }),
        });
      } catch {
        // Fail gracefully when promotion analytics service is unavailable
      }
    },
    [pathname],
  );

  useEffect(() => {
    if (pathname.startsWith('/admin')) return;
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout> | null = null;
    const currentDevice = detectDevice();
    setDevice(currentDevice);

    const run = async () => {
      try {
        const res = await fetch(
          `/api/v1/promotions/popups/eligible?page=${encodeURIComponent(pathname)}&device=${currentDevice}`,
          { cache: 'no-store' },
        );
        if (!res.ok) return;
        const data = (await res.json()) as { items?: EligiblePopup[]; enabled?: boolean };
        if (cancelled || !data.enabled || !data.items?.length) return;

        // Pick highest-priority eligible popup not suppressed by frequency or current visit
        const candidate = data.items.find(
          (p) => !shownInVisitRef.current.has(p.id) && canShowPopupForFrequency(p),
        );
        if (!candidate) return;

        const delayMs = candidate.display_trigger === 'after_delay' ? Math.max(0, candidate.delay_seconds) * 1000 : 0;
        timer = setTimeout(() => {
          if (cancelled) return;
          // Do not disrupt active chat streaming
          if (pathname.startsWith('/chat') && document.querySelector('[data-streaming="true"], .animate-pulse')) {
            return;
          }
          shownInVisitRef.current.add(candidate.id);
          markPopupSeen(candidate);
          setActivePopup(candidate);
          void trackEvent(candidate.id, 'impression');
        }, delayMs);
      } catch {
        // Graceful fallback
      }
    };

    void run();
    return () => {
      cancelled = true;
      if (timer) clearTimeout(timer);
    };
  }, [pathname, trackEvent]);

  const handleDismiss = useCallback(() => {
    if (!activePopup) return;
    const id = activePopup.id;
    markPopupSeen(activePopup);
    setActivePopup(null);
    void trackEvent(id, 'dismiss');
  }, [activePopup, trackEvent]);

  useEffect(() => {
    if (!activePopup) return;
    closeBtnRef.current?.focus();
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') handleDismiss();
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [activePopup, handleDismiss]);

  if (!activePopup) return null;

  const desktopUrl = activePopup.desktop_media_url || activePopup.mobile_media_url;
  const mobileUrl = activePopup.mobile_media_url || activePopup.desktop_media_url;
  const mediaUrl = device === 'mobile' ? mobileUrl : desktopUrl;

  const navigateCta = (url: string) => {
    const id = activePopup.id;
    markPopupSeen(activePopup);
    setActivePopup(null);
    void trackEvent(id, 'click');
    if (url.startsWith('/')) {
      router.push(url);
    } else {
      window.open(url, '_blank', 'noopener,noreferrer');
    }
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="shanaya-promo-popup-title"
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-xs p-4"
    >
      <div className="relative w-full max-w-md sm:max-w-lg max-h-[90dvh] flex flex-col rounded-3xl border border-[var(--border)] bg-[var(--surface)] text-[var(--text)] shadow-2xl overflow-hidden">
        <button
          ref={closeBtnRef}
          type="button"
          onClick={handleDismiss}
          aria-label={activePopup.close_label || 'Close'}
          className="absolute right-3 top-3 z-10 flex h-8 w-8 items-center justify-center rounded-full bg-black/45 text-white hover:bg-black/70 focus:outline-none focus:ring-2 focus:ring-[var(--accent)]"
        >
          <X size={16} />
        </button>

        {mediaUrl && (
          <picture className="block w-full bg-[#17131E] shrink-0">
            {mobileUrl && <source media="(max-width: 767px)" srcSet={mobileUrl} />}
            <img
              src={desktopUrl || mediaUrl}
              alt={activePopup.title}
              className="block w-full h-auto max-h-[45dvh] sm:max-h-[52dvh] object-contain mx-auto"
            />
          </picture>
        )}

        <div className="p-5 sm:p-6 space-y-3 overflow-y-auto">
          <h2 id="shanaya-promo-popup-title" className="font-serif text-2xl font-semibold leading-snug">
            {activePopup.title}
          </h2>
          <p className="text-sm opacity-80 leading-relaxed">{activePopup.description}</p>
          <div className="flex flex-wrap items-center gap-2.5 pt-2">
            <button
              type="button"
              onClick={() => navigateCta(activePopup.cta_url)}
              className="rounded-full bg-[var(--accent)] px-5 py-2.5 text-xs font-semibold text-white transition hover:brightness-110 focus:outline-none focus:ring-2 focus:ring-[var(--accent)]"
            >
              {activePopup.cta_label}
            </button>
            {activePopup.secondary_cta_label && activePopup.secondary_cta_url && (
              <button
                type="button"
                onClick={() => navigateCta(activePopup.secondary_cta_url!)}
                className="rounded-full border border-[var(--border)] px-4 py-2.5 text-xs font-medium hover:border-[var(--accent)] focus:outline-none focus:ring-2 focus:ring-[var(--accent)]"
              >
                {activePopup.secondary_cta_label}
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
