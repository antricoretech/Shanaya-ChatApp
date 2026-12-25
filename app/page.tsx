import React from 'react';
import type { Metadata } from 'next';
import { redirect } from 'next/navigation';
import { LaunchExperience, type LaunchStatusPayload } from './components/launch/LaunchExperience';

export const dynamic = 'force-dynamic';

async function fetchLaunchStatus(): Promise<LaunchStatusPayload | null> {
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
    // Fallback to normal /home redirect if API is unreachable
  }
  return null;
}

export async function generateMetadata(): Promise<Metadata> {
  const status = await fetchLaunchStatus();
  if (status && !status.publicAvailable) {
    const title = status.headline || status.launchTimeLabel || 'Going Live Today';
    const description =
      status.subtitle ||
      "Shanaya Mehra's private world is launching soon. Step inside for late-night Hinglish chat, exclusive Moments, and luxury resort lookbooks.";
    return {
      title: status.launchTimeLabel || 'Going Live Today',
      description,
      openGraph: {
        title: `${title} | Shanaya`,
        description,
        images: status.imageUrl ? [{ url: status.imageUrl }] : undefined,
      },
      twitter: {
        card: 'summary_large_image',
        title: `${title} | Shanaya`,
        description,
        images: status.imageUrl ? [status.imageUrl] : undefined,
      },
    };
  }
  return {};
}

export default async function IndexPage({
  searchParams,
}: {
  searchParams: Promise<{ next?: string }>;
}) {
  const status = await fetchLaunchStatus();
  if (status && !status.publicAvailable) {
    const params = await searchParams;
    return <LaunchExperience initialData={status} nextPath={params?.next ?? null} />;
  }
  redirect('/home');
}
