import React from 'react';
import { redirect } from 'next/navigation';
import { LaunchExperience, type LaunchStatusPayload } from '../components/launch/LaunchExperience';

export const dynamic = 'force-dynamic';

const FALLBACK_STATUS: LaunchStatusPayload = {
  launchAt: '2026-12-25T12:30:00Z',
  serverNow: new Date().toISOString(),
  displayTimezone: 'Asia/Kolkata',
  launched: false,
  publicAvailable: false,
  status: 'prelaunch_active',
  countdownEnabled: true,
  automaticRedirectEnabled: true,
  headline: 'Something special is coming… ♡',
  subtitle: 'Bas thoda sa intezaar… 6 baje milte hain! ❤️',
  secondaryText: 'Your private world is almost here.',
  launchTimeLabel: 'GOING LIVE ON 25 DEC 2026 AT 6:00 PM IST',
  textAlignment: 'center',
  overlayOpacity: 0.45,
  focalPointX: 50,
  focalPointY: 50,
  imageUrl: null,
  imageVariants: {},
  blurDataUrl: null,
};

async function fetchLaunchStatus(): Promise<LaunchStatusPayload> {
  const upstreamBase = (process.env.SHANAYA_API_URL ?? 'http://127.0.0.1:8000').replace(/\/+$/, '');
  try {
    const res = await fetch(`${upstreamBase}/v1/public/launch-status`, {
      cache: 'no-store',
      headers: { Accept: 'application/json' },
    });
    if (res.ok) {
      return (await res.json()) as LaunchStatusPayload;
    }
  } catch {
    // Fallback if backend is restarting
  }
  return FALLBACK_STATUS;
}

export default async function LaunchPage({
  searchParams,
}: {
  searchParams: Promise<{ next?: string }>;
}) {
  const params = await searchParams;
  const status = await fetchLaunchStatus();
  if (status.publicAvailable) {
    const next = params?.next;
    const safeNext =
      next && next.startsWith('/') && !next.startsWith('//') && !next.startsWith('/launch')
        ? next
        : '/home';
    redirect(safeNext);
  }
  return <LaunchExperience initialData={status} nextPath={params?.next ?? null} />;
}
