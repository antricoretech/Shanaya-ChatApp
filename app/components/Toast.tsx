'use client';

import { useShanaya } from '../../lib/app-context';

export function Toast() {
  const { toast } = useShanaya();
  if (!toast) return null;
  return <div key={toast.id} role="status" className="fixed bottom-24 left-1/2 z-[60] w-[max-content] max-w-[90vw] -translate-x-1/2 rounded-2xl border border-rose/30 bg-plum px-5 py-3 text-center text-sm shadow-2xl lg:bottom-8">{toast.message}</div>;
}
