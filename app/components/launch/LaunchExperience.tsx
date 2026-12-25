'use client';

import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useRouter } from 'next/navigation';
import { SocialLinks } from '../SocialLinks';

export interface LaunchStatusPayload {
  launchAt: string;
  serverNow: string;
  displayTimezone: string;
  launched: boolean;
  publicAvailable: boolean;
  status: string;
  countdownEnabled: boolean;
  automaticRedirectEnabled: boolean;
  headline: string;
  subtitle: string;
  secondaryText: string;
  launchTimeLabel: string;
  textAlignment: 'center' | 'left' | 'right' | string;
  overlayOpacity: number;
  focalPointX: number;
  focalPointY: number;
  imageUrl: string | null;
  imageVariants: Record<string, string>;
  imageWidth?: number | null;
  imageHeight?: number | null;
  blurDataUrl?: string | null;
  publishedVersion?: number;
}

interface LaunchExperienceProps {
  initialData: LaunchStatusPayload;
  previewMode?: boolean;
  previewDevice?: 'mobile' | 'tablet' | 'desktop' | 'fullscreen';
  nextPath?: string | null;
}

function pad2(n: number): string {
  return String(Math.max(0, Math.floor(n))).padStart(2, '0');
}

function computeParts(remainingMs: number) {
  const totalSec = Math.max(0, Math.floor(remainingMs / 1000));
  const days = Math.floor(totalSec / 86400);
  const hours = Math.floor((totalSec % 86400) / 3600);
  const minutes = Math.floor((totalSec % 3600) / 60);
  const seconds = totalSec % 60;
  return { totalSec, days, hours, minutes, seconds };
}

function safeNextTarget(nextPath: string | null | undefined): string {
  if (!nextPath) return '/home';
  if (!nextPath.startsWith('/') || nextPath.startsWith('//') || nextPath.startsWith('/launch')) {
    return '/home';
  }
  return nextPath;
}

export function LaunchExperience({
  initialData,
  previewMode = false,
  previewDevice = 'desktop',
  nextPath = null,
}: LaunchExperienceProps) {
  const router = useRouter();
  const [data, setData] = useState<LaunchStatusPayload>(initialData);
  const [imgFailed, setImgFailed] = useState(false);
  const [releasing, setReleasing] = useState(false);
  const [recoveryMsg, setRecoveryMsg] = useState<string | null>(null);

  useEffect(() => {
    setData(initialData);
    setImgFailed(false);
  }, [initialData]);

  // Server-authoritative time offset so client clock skew cannot break countdown
  const serverOffsetMsRef = useRef<number>(
    Date.parse(initialData.serverNow) - Date.now(),
  );

  useEffect(() => {
    const parsed = Date.parse(data.serverNow);
    if (!Number.isNaN(parsed)) {
      serverOffsetMsRef.current = parsed - Date.now();
    }
  }, [data.serverNow]);

  const computeRemaining = useCallback(() => {
    const targetMs = Date.parse(data.launchAt);
    if (Number.isNaN(targetMs)) return 0;
    const estimatedServerNow = Date.now() + serverOffsetMsRef.current;
    return Math.max(0, targetMs - estimatedServerNow);
  }, [data.launchAt]);

  const [remainingMs, setRemainingMs] = useState<number>(() => computeRemaining());
  const retryDelayRef = useRef<number>(2000);
  const releasedRef = useRef<boolean>(false);

  const checkLaunchAndNavigate = useCallback(async () => {
    if (previewMode || releasedRef.current) return;
    setReleasing(true);
    try {
      const res = await fetch('/api/v1/public/launch-status', { cache: 'no-store' });
      if (!res.ok) throw new Error('status_unavailable');
      const next = (await res.json()) as LaunchStatusPayload;
      setData(next);
      setRecoveryMsg(null);
      retryDelayRef.current = 2000;
      if (next.publicAvailable) {
        releasedRef.current = true;
        if (next.automaticRedirectEnabled) {
          const dest = safeNextTarget(nextPath);
          router.replace(dest);
          // Fallback hard navigation if App Router transition is delayed
          setTimeout(() => {
            if (
              typeof window !== 'undefined' &&
              (window.location.pathname === '/launch' || window.location.pathname === '/')
            ) {
              window.location.assign(dest);
            }
          }, 1200);
        }
        return;
      }
      setReleasing(false);
    } catch {
      setRecoveryMsg('Opening Shanaya’s private world… reconnecting');
      const delay = retryDelayRef.current;
      retryDelayRef.current = Math.min(15000, delay * 2);
      setTimeout(() => {
        void checkLaunchAndNavigate();
      }, delay);
    }
  }, [nextPath, previewMode, router]);

  // 1-second drift-free tick + visibilitychange recalculation
  useEffect(() => {
    setRemainingMs(computeRemaining());
    const tick = () => {
      const nextMs = computeRemaining();
      setRemainingMs(nextMs);
      if (!previewMode && nextMs <= 0 && !releasedRef.current) {
        void checkLaunchAndNavigate();
      }
    };
    const interval = setInterval(tick, 1000);
    const onVisible = () => {
      if (document.visibilityState === 'visible') {
        tick();
        if (!previewMode) {
          void fetch('/api/v1/public/launch-status', { cache: 'no-store' })
            .then((r) => (r.ok ? r.json() : null))
            .then((fresh: LaunchStatusPayload | null) => {
              if (!fresh) return;
              setData(fresh);
              if (fresh.publicAvailable && fresh.automaticRedirectEnabled && !releasedRef.current) {
                releasedRef.current = true;
                router.replace(safeNextTarget(nextPath));
              }
            })
            .catch(() => {});
        }
      }
    };
    document.addEventListener('visibilitychange', onVisible);
    window.addEventListener('focus', onVisible);
    return () => {
      clearInterval(interval);
      document.removeEventListener('visibilitychange', onVisible);
      window.removeEventListener('focus', onVisible);
    };
  }, [checkLaunchAndNavigate, computeRemaining, nextPath, previewMode, router]);

  // Periodic background sync (every 30s) in case admin edits schedule or opens emergency gate
  useEffect(() => {
    if (previewMode) return;
    const poll = setInterval(() => {
      void fetch('/api/v1/public/launch-status', { cache: 'no-store' })
        .then((r) => (r.ok ? r.json() : null))
        .then((fresh: LaunchStatusPayload | null) => {
          if (!fresh) return;
          setData(fresh);
          if (fresh.publicAvailable && fresh.automaticRedirectEnabled && !releasedRef.current) {
            releasedRef.current = true;
            router.replace(safeNextTarget(nextPath));
          }
        })
        .catch(() => {});
    }, 30000);
    return () => clearInterval(poll);
  }, [nextPath, previewMode, router]);

  const parts = useMemo(() => computeParts(remainingMs), [remainingMs]);
  const srcSet = useMemo(() => {
    const entries = Object.entries(data.imageVariants || {})
      .map(([w, url]) => [Number(w), url] as const)
      .filter(([w, url]) => Number.isFinite(w) && Boolean(url))
      .sort((a, b) => a[0] - b[0]);
    if (!entries.length) return undefined;
    return entries.map(([w, url]) => `${url} ${w}w`).join(', ');
  }, [data.imageVariants]);

  const alignClass =
    data.textAlignment === 'left'
      ? 'items-start text-left'
      : data.textAlignment === 'right'
        ? 'items-end text-right'
        : 'items-center text-center';

  const isCompactPreview = previewMode && previewDevice === 'mobile';
  const isTabletPreview = previewMode && previewDevice === 'tablet';
  const overlayAlpha = Math.max(0.15, Math.min(0.95, Number(data.overlayOpacity ?? 0.45)));
  const bgUrl = data.blurDataUrl || data.imageUrl;
  const showImage = Boolean(data.imageUrl) && !imgFailed;

  return (
    <div
      className={`relative w-full overflow-x-hidden overflow-y-auto bg-[#17131E] text-[#F2EDE9] select-none ${
        previewMode ? 'min-h-full h-full' : 'min-h-[100dvh]'
      }`}
      style={{
        paddingTop: 'env(safe-area-inset-top)',
        paddingBottom: 'env(safe-area-inset-bottom)',
      }}
    >
      {/* Blurred full-bleed background extension (overscaled so blur never clips at edges) */}
      {bgUrl && !imgFailed ? (
        <div className="pointer-events-none fixed inset-0 overflow-hidden" style={previewMode ? { position: 'absolute' } : undefined}>
          <img
            src={bgUrl}
            alt=""
            aria-hidden="true"
            className="h-full w-full scale-125 object-cover blur-3xl opacity-55 motion-reduce:scale-110"
            style={{ objectPosition: `${data.focalPointX}% ${data.focalPointY}%` }}
          />
          <div
            className="absolute inset-0"
            style={{
              background: `radial-gradient(circle at 50% 35%, rgba(53, 37, 63, ${Math.max(0.25, overlayAlpha - 0.15)}), rgba(23, 19, 30, ${Math.min(0.96, overlayAlpha + 0.38)}))`,
            }}
          />
        </div>
      ) : (
        <div
          className="pointer-events-none absolute inset-0"
          style={{
            background:
              'radial-gradient(ellipse at 50% 25%, rgba(199, 125, 150, 0.22), rgba(53, 37, 63, 0.65) 45%, #17131E 85%)',
          }}
        />
      )}

      {/* Main responsive composition */}
      <div
        className={`relative z-10 mx-auto flex min-h-full w-full max-w-6xl flex-col justify-center px-4 py-6 sm:px-8 sm:py-10 ${
          !previewMode ? 'min-h-[100dvh]' : ''
        }`}
      >
        <div
          className={`flex flex-col gap-6 ${
            isCompactPreview
              ? 'items-center'
              : isTabletPreview
                ? 'items-center gap-6'
                : 'lg:grid lg:grid-cols-12 lg:items-center lg:gap-10'
          }`}
        >
          {/* Foreground image: strictly object-contain, never cropped or stretched */}
          {showImage && (
            <div
              className={`flex justify-center ${
                isCompactPreview || isTabletPreview ? 'w-full' : 'lg:col-span-6'
              }`}
            >
              <div className="relative flex w-full max-w-[min(88vw,520px)] items-center justify-center rounded-3xl border border-[#D5AE78]/25 bg-[#17131E]/45 p-2 shadow-[0_24px_80px_rgba(0,0,0,0.55)] backdrop-blur-md">
                <img
                  src={data.imageUrl!}
                  srcSet={srcSet}
                  sizes={
                    isCompactPreview
                      ? '90vw'
                      : '(max-width: 640px) 90vw, (max-width: 1024px) 70vw, 520px'
                  }
                  width={data.imageWidth || undefined}
                  height={data.imageHeight || undefined}
                  alt={data.headline || 'Shanaya Launch'}
                  decoding="async"
                  fetchPriority="high"
                  onError={() => setImgFailed(true)}
                  className={`w-full rounded-2xl object-contain ${
                    isCompactPreview
                      ? 'max-h-[34vh]'
                      : isTabletPreview
                        ? 'max-h-[42vh]'
                        : 'max-h-[44dvh] sm:max-h-[54dvh] lg:max-h-[74dvh]'
                  }`}
                  style={{ objectPosition: `${data.focalPointX}% ${data.focalPointY}%` }}
                />
              </div>
            </div>
          )}

          {/* Editorial copy & countdown */}
          <div
            className={`flex flex-col ${alignClass} ${
              showImage && !isCompactPreview && !isTabletPreview
                ? 'lg:col-span-6'
                : 'mx-auto max-w-2xl'
            }`}
          >
            {/* Brand mark */}
            <div className="mb-4 inline-flex items-center gap-2.5">
              <img src="/logo.svg" alt="Shanaya" className="h-7 w-7 rounded-lg" />
              <span className="font-serif text-lg tracking-[0.22em] text-[#D5AE78] uppercase">
                Shanaya
              </span>
            </div>

            {/* Schedule pill */}
            {data.launchTimeLabel && (
              <div className="mb-4 inline-flex items-center gap-2 rounded-full border border-[#D5AE78]/35 bg-[#35253F]/75 px-3.5 py-1.5 text-[11px] font-semibold tracking-[0.12em] text-[#D5AE78] uppercase backdrop-blur-sm">
                <span className="h-1.5 w-1.5 rounded-full bg-[#C77D96]" aria-hidden="true" />
                {data.launchTimeLabel}
              </div>
            )}

            <h1
              className={`font-serif font-semibold leading-[1.12] text-[#F2EDE9] ${
                isCompactPreview
                  ? 'text-2xl'
                  : 'text-[clamp(1.75rem,4vw,3.35rem)]'
              }`}
            >
              {data.headline}
            </h1>

            {data.subtitle && (
              <p
                className={`mt-3 text-[#F2EDE9]/90 leading-relaxed ${
                  isCompactPreview ? 'text-sm' : 'text-base sm:text-lg'
                }`}
              >
                {data.subtitle}
              </p>
            )}

            {data.secondaryText && (
              <p className="mt-2 text-xs sm:text-sm text-[#C77D96] tracking-wide">
                {data.secondaryText}
              </p>
            )}

            {/* Server-synchronized Countdown */}
            {data.countdownEnabled && data.status !== 'emergency_closed' && (
              <div
                className="mt-6 w-full max-w-md"
                role="timer"
                aria-label={`Launch countdown: ${parts.days > 0 ? `${parts.days} days, ` : ''}${parts.hours} hours, ${parts.minutes} minutes, ${parts.seconds} seconds`}
              >
                <div
                  className={`grid gap-2 sm:gap-3 ${
                    parts.days > 0 ? 'grid-cols-4' : 'grid-cols-3'
                  }`}
                >
                  {parts.days > 0 && (
                    <div className="rounded-2xl border border-[#C77D96]/25 bg-[#35253F]/70 px-2 py-3 text-center backdrop-blur-md">
                      <div className="font-serif text-2xl sm:text-4xl font-semibold tabular-nums text-[#F2EDE9]">
                        {pad2(parts.days)}
                      </div>
                      <div className="mt-1 text-[10px] tracking-[0.16em] text-[#D5AE78] uppercase">
                        Days
                      </div>
                    </div>
                  )}
                  <div className="rounded-2xl border border-[#C77D96]/25 bg-[#35253F]/70 px-2 py-3 text-center backdrop-blur-md">
                    <div className="font-serif text-2xl sm:text-4xl font-semibold tabular-nums text-[#F2EDE9]">
                      {pad2(parts.hours)}
                    </div>
                    <div className="mt-1 text-[10px] tracking-[0.16em] text-[#D5AE78] uppercase">
                      Hours
                    </div>
                  </div>
                  <div className="rounded-2xl border border-[#C77D96]/25 bg-[#35253F]/70 px-2 py-3 text-center backdrop-blur-md">
                    <div className="font-serif text-2xl sm:text-4xl font-semibold tabular-nums text-[#F2EDE9]">
                      {pad2(parts.minutes)}
                    </div>
                    <div className="mt-1 text-[10px] tracking-[0.16em] text-[#D5AE78] uppercase">
                      Minutes
                    </div>
                  </div>
                  <div className="rounded-2xl border border-[#C77D96]/25 bg-[#35253F]/70 px-2 py-3 text-center backdrop-blur-md">
                    <div className="font-serif text-2xl sm:text-4xl font-semibold tabular-nums text-[#F2EDE9]">
                      {pad2(parts.seconds)}
                    </div>
                    <div className="mt-1 text-[10px] tracking-[0.16em] text-[#D5AE78] uppercase">
                      Seconds
                    </div>
                  </div>
                </div>
              </div>
            )}

            {data.status === 'emergency_closed' && (
              <div className="mt-6 rounded-2xl border border-[#D5AE78]/35 bg-[#35253F]/80 px-4 py-3 text-xs sm:text-sm text-[#F2EDE9]/90">
                Shanaya is temporarily closed for maintenance. We will be back shortly.
              </div>
            )}

            {(releasing || recoveryMsg) && (
              <p
                role="status"
                aria-live="polite"
                className="mt-4 text-xs sm:text-sm font-medium text-[#D5AE78]"
              >
                {recoveryMsg || 'Entering Shanaya’s private world…'}
              </p>
            )}

            {/* Follow Shanaya social links below countdown */}
            <div className="mt-6 flex flex-col items-center gap-2">
              <span className="text-[10px] font-semibold tracking-[0.18em] text-[#D5AE78]/85 uppercase">
                Follow Shanaya
              </span>
              <SocialLinks compact={isCompactPreview} />
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
