'use client';

import { useShanaya } from '../../lib/app-context';

export function Toast() {
  const { toast } = useShanaya();
  if (!toast) return null;
  return <div key={toast.id} role="status" aria-live="polite" className="fixed bottom-24 left-1/2 z-[60] w-[max-content] max-w-[90vw] -translate-x-1/2 rounded-2xl border border-accent/30 bg-surface px-5 py-3 text-center text-sm font-medium text-text shadow-2xl md:bottom-8">{toast.message}</div>;
}
