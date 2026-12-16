'use client';

import { useEffect, useState } from 'react';
import type { ApiModels } from '../../../lib/api/account-client';

export function DeletionMonitor() {
  const [status, setStatus] = useState<ApiModels['DeletionStatusOutput'] | null>(null);
  const [unavailable, setUnavailable] = useState(false);
  useEffect(() => {
    let active = true;
    let timer: ReturnType<typeof setTimeout> | undefined;
    const refresh = async () => {
      try {
        const response = await fetch('/api/v1/me/deletion-status', { cache: 'no-store', credentials: 'same-origin' });
        if (response.status === 404) { if (active) setUnavailable(false); return; }
        if (!response.ok) throw new Error('Deletion status unavailable');
        const value = await response.json() as ApiModels['DeletionStatusOutput'];
        if (active) {
          setStatus(value); setUnavailable(false);
          if (value.status === 'pending') timer = setTimeout(() => void refresh(), 3000);
        }
      } catch { if (active) { setUnavailable(true); timer = setTimeout(() => void refresh(), 5000); } }
    };
    void refresh();
    return () => { active = false; if (timer) clearTimeout(timer); };
  }, []);
  if (!status && !unavailable) return null;
  if (!status) return <p className="panel muted p-5 text-sm" role="status">Checking account deletion status. The local service is temporarily unavailable; this page will retry automatically.</p>;
  return <section className="panel space-y-2 border border-rose/30 p-5" aria-live="polite">
    <h3 className="font-semibold">Account deletion {status.status === 'completed' ? 'complete' : 'in progress'}</h3>
    <p className="muted text-sm">{status.status === 'completed'
      ? 'Primary account data has been removed. Local operator backups are separate files and are not changed by account deletion.'
      : 'Your account is disabled and queued for deletion. This page checks the local cleanup worker every few seconds.'}</p>
    <p className="muted text-xs">Requested {new Date(status.requested_at).toLocaleString()}{status.completed_at ? ` · Completed ${new Date(status.completed_at).toLocaleString()}` : ''}</p>
  </section>;
}
