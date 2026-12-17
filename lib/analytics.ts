'use client';

declare global {
  interface Window {
    dataLayer?: Array<Record<string, unknown> | unknown[]>;
    gtag?: (...args: unknown[]) => void;
  }
}

export function isAdminRoute(pathname: string | null | undefined): boolean {
  return Boolean(pathname && pathname.startsWith('/admin'));
}

export function trackEvent(event: string, params: Record<string, string | number | boolean> = {}): void {
  if (typeof window === 'undefined') return;
  if (isAdminRoute(window.location.pathname)) return;
  try {
    window.dataLayer = window.dataLayer || [];
    window.dataLayer.push({ event, ...params });
    if (typeof window.gtag === 'function') {
      window.gtag('event', event, params);
    }
  } catch {
    // Ignore analytics errors so user flows never break
  }
}

export function trackPageView(url: string): void {
  if (typeof window === 'undefined') return;
  if (isAdminRoute(window.location.pathname)) return;
  try {
    window.dataLayer = window.dataLayer || [];
    window.dataLayer.push({
      event: 'page_view',
      page_path: url,
      page_location: window.location.href,
      page_title: document.title,
    });
    if (typeof window.gtag === 'function') {
      window.gtag('event', 'page_view', {
        page_path: url,
        page_location: window.location.href,
        page_title: document.title,
      });
    }
  } catch {
    // Ignore analytics errors
  }
}
