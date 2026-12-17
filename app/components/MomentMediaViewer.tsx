'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import {
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Coins,
  Crown,
  Heart,
  Lock,
  Play,
  Sparkles,
  X,
  ZoomIn,
  ZoomOut,
} from 'lucide-react';
import { useAuth } from '../../lib/auth-context';

export interface MomentMediaItem {
  id: string;
  title: string;
  kind: 'photo' | 'video' | string;
  collection: string;
  required_plan: string;
  credit_price?: number;
  category: string;
  description: string;
  duration?: string | null;
  image_url: string;
  is_favorite?: boolean;
  is_unlocked?: boolean;
}

export function MomentMediaViewer({
  items,
  index,
  onClose,
  onNavigate,
  onToggleFavorite,
  onUnlocked,
}: {
  items: MomentMediaItem[];
  index: number;
  onClose: () => void;
  onNavigate: (nextIndex: number) => void;
  onToggleFavorite: (item: MomentMediaItem) => void;
  onUnlocked: (mediaId: string) => void;
}) {
  const { user, transport } = useAuth();
  const item = items[index];
  const [zoomed, setZoomed] = useState(false);
  const [unlocking, setUnlocking] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [mediaError, setMediaError] = useState(false);

  useEffect(() => {
    setZoomed(false);
    setError(null);
    setMediaError(false);
  }, [item?.id]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
      else if (e.key === 'ArrowLeft' && index > 0) onNavigate(index - 1);
      else if (e.key === 'ArrowRight' && index < items.length - 1) onNavigate(index + 1);
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [index, items.length, onClose, onNavigate]);

  if (!item) return null;

  const isFree = item.required_plan === 'Free' && (item.credit_price ?? 0) === 0;
  const canViewFull = Boolean(item.is_unlocked || isFree);
  const fullUrl = item.image_url.replace('variant=preview', 'variant=full');
  const displayUrl = canViewFull ? fullUrl : item.image_url;

  const handleUnlock = async () => {
    if (!user) {
      setError('Sign in to unlock this Moment.');
      return;
    }
    if (unlocking || item.is_unlocked) return;
    setUnlocking(true);
    setError(null);
    try {
      await transport.request(`/credits/unlock-media/${item.id}`, {
        method: 'POST',
        body: { idempotency_key: crypto.randomUUID() },
      });
      onUnlocked(item.id);
    } catch (err: any) {
      setError(err?.message || 'Unable to unlock this Moment right now.');
    } finally {
      setUnlocking(false);
    }
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label={item.title}
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/85 backdrop-blur-md md:p-6"
    >
      <div className="relative flex h-full w-full flex-col overflow-hidden bg-[var(--surface)] text-[var(--text)] md:h-auto md:max-h-[90vh] md:max-w-5xl md:flex-row md:rounded-[28px] md:border md:border-[var(--border)] md:shadow-2xl">
        {/* Top bar (Mobile) / Close button */}
        <button
          type="button"
          onClick={onClose}
          aria-label="Close viewer"
          className="absolute right-3 top-3 z-20 grid h-10 w-10 place-items-center rounded-full bg-black/60 text-white backdrop-blur transition hover:bg-black/80"
        >
          <X size={18} />
        </button>

        {/* Media Viewport */}
        <div className="relative flex min-h-[52vh] flex-1 items-center justify-center overflow-hidden bg-black md:min-h-[560px]">
          {mediaError ? (
            <div className="p-6 text-center text-white/80">
              <p className="text-sm font-medium">Media unavailable</p>
              <p className="mt-1 text-xs text-white/60">This asset could not be loaded.</p>
            </div>
          ) : item.kind === 'video' && canViewFull ? (
            <video
              key={displayUrl}
              src={displayUrl}
              poster={item.image_url}
              controls
              playsInline
              className="max-h-full max-w-full object-contain"
              onError={() => setMediaError(true)}
            />
          ) : (
            <img
              src={displayUrl}
              alt={item.title}
              onClick={() => item.kind === 'photo' && canViewFull && setZoomed((z) => !z)}
              onError={() => setMediaError(true)}
              className={`max-h-full max-w-full object-contain transition-transform duration-300 ${
                zoomed ? 'scale-150 cursor-zoom-out' : item.kind === 'photo' && canViewFull ? 'cursor-zoom-in' : ''
              } ${!canViewFull ? 'blur-md scale-105 opacity-70' : ''}`}
            />
          )}

          {/* Prev / Next Navigation */}
          {index > 0 && (
            <button
              type="button"
              onClick={() => onNavigate(index - 1)}
              aria-label="Previous Moment"
              className="absolute left-3 top-1/2 z-10 grid h-10 w-10 -translate-y-1/2 place-items-center rounded-full bg-black/55 text-white backdrop-blur transition hover:bg-black/80"
            >
              <ChevronLeft size={20} />
            </button>
          )}
          {index < items.length - 1 && (
            <button
              type="button"
              onClick={() => onNavigate(index + 1)}
              aria-label="Next Moment"
              className="absolute right-3 top-1/2 z-10 grid h-10 w-10 -translate-y-1/2 place-items-center rounded-full bg-black/55 text-white backdrop-blur transition hover:bg-black/80"
            >
              <ChevronRight size={20} />
            </button>
          )}

          {/* Zoom toggle for unlocked photos */}
          {item.kind === 'photo' && canViewFull && !mediaError && (
            <button
              type="button"
              onClick={() => setZoomed((z) => !z)}
              aria-label={zoomed ? 'Zoom out' : 'Zoom in'}
              className="absolute bottom-3 right-3 z-10 inline-flex items-center gap-1.5 rounded-full bg-black/60 px-3 py-1.5 text-xs text-white backdrop-blur hover:bg-black/80"
            >
              {zoomed ? <ZoomOut size={14} /> : <ZoomIn size={14} />}
              <span>{zoomed ? '1x' : 'Zoom'}</span>
            </button>
          )}

          {/* Locked Overlay */}
          {!canViewFull && (
            <div className="absolute inset-0 z-10 flex flex-col items-center justify-center bg-black/55 p-6 text-center text-white">
              <div className="mb-3 grid h-12 w-12 place-items-center rounded-full bg-white/15 backdrop-blur">
                {item.kind === 'video' ? <Play size={20} /> : <Lock size={20} />}
              </div>
              <p className="font-serif text-xl font-semibold">{item.title}</p>
              <p className="mt-1 max-w-xs text-xs text-white/80">
                {(item.credit_price ?? 0) > 0
                  ? `Unlock permanently for ${item.credit_price} credits or access via ${item.required_plan}.`
                  : `Included with ${item.required_plan} membership.`}
              </p>
            </div>
          )}
        </div>

        {/* Details & Actions Panel */}
        <div className="flex w-full flex-col justify-between gap-4 border-t border-[var(--border)] p-5 md:w-80 md:border-l md:border-t-0">
          <div className="space-y-3">
            <div className="flex flex-wrap items-center gap-2 text-[11px] font-medium uppercase tracking-wider text-[var(--muted)]">
              <span>{item.collection}</span>
              <span>·</span>
              <span>{item.kind === 'video' ? `Video${item.duration ? ` · ${item.duration}` : ''}` : 'Photo'}</span>
            </div>
            <h2 className="font-serif text-2xl font-semibold leading-snug text-[var(--text)]">{item.title}</h2>
            <p className="text-xs leading-relaxed text-[var(--muted)]">{item.description}</p>

            <div className="flex flex-wrap items-center gap-2 pt-1">
              {canViewFull ? (
                <span className="inline-flex items-center gap-1 rounded-full bg-emerald-500/15 px-2.5 py-1 text-[11px] font-medium text-emerald-600 dark:text-emerald-300">
                  <CheckCircle2 size={12} />
                  <span>{item.is_unlocked ? 'Unlocked on your account' : 'Free Moment'}</span>
                </span>
              ) : (
                <span className="inline-flex items-center gap-1 rounded-full border border-[var(--border)] bg-[var(--raised)] px-2.5 py-1 text-[11px] font-medium text-[var(--accent)]">
                  <Crown size={12} />
                  <span>{item.required_plan}</span>
                </span>
              )}
              {(item.credit_price ?? 0) > 0 && !item.is_unlocked && (
                <span className="inline-flex items-center gap-1 rounded-full border border-[var(--border)] bg-[var(--raised)] px-2.5 py-1 text-[11px] font-medium text-[var(--text)]">
                  <Coins size={12} />
                  <span>{item.credit_price} credits</span>
                </span>
              )}
            </div>

            {error && (
              <div className="rounded-xl border border-rose-500/30 bg-rose-500/10 p-2.5 text-xs text-rose-500 dark:text-rose-200">
                <p>{error}</p>
                <div className="mt-1.5 flex gap-3">
                  {!user ? (
                    <Link href="/sign-in?next=/moments" className="font-semibold underline">
                      Sign in
                    </Link>
                  ) : (
                    <>
                      <Link href="/credits" className="font-semibold underline">
                        Get credits
                      </Link>
                      <Link href="/membership" className="font-semibold underline">
                        View plans
                      </Link>
                    </>
                  )}
                </div>
              </div>
            )}
          </div>

          <div className="space-y-2.5 border-t border-[var(--border)] pt-4">
            {!canViewFull && (
              <>
                {(item.credit_price ?? 0) > 0 ? (
                  <button
                    type="button"
                    disabled={unlocking}
                    onClick={() => void handleUnlock()}
                    className="flex w-full items-center justify-center gap-2 rounded-full bg-[var(--accent)] px-4 py-2.5 text-xs font-semibold text-[var(--accent-ink)] shadow transition hover:brightness-110 disabled:opacity-50"
                  >
                    <Coins size={14} />
                    <span>{unlocking ? 'Unlocking…' : `Unlock for ${item.credit_price} credits`}</span>
                  </button>
                ) : (
                  <Link
                    href="/membership"
                    className="flex w-full items-center justify-center gap-2 rounded-full bg-[var(--accent)] px-4 py-2.5 text-xs font-semibold text-[var(--accent-ink)] shadow transition hover:brightness-110"
                  >
                    <Crown size={14} />
                    <span>Unlock with {item.required_plan}</span>
                  </Link>
                )}
              </>
            )}

            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => onToggleFavorite(item)}
                aria-pressed={Boolean(item.is_favorite)}
                className={`flex flex-1 items-center justify-center gap-1.5 rounded-full border px-3 py-2 text-xs font-medium transition ${
                  item.is_favorite
                    ? 'border-[var(--accent)] bg-[var(--accent)]/15 text-[var(--accent)]'
                    : 'border-[var(--border)] bg-[var(--raised)] text-[var(--text)]'
                }`}
              >
                <Heart size={14} fill={item.is_favorite ? 'currentColor' : 'none'} />
                <span>{item.is_favorite ? 'Saved' : 'Save'}</span>
              </button>
              <Link
                href={`/chat?prompt=${encodeURIComponent(`Tell me the story behind "${item.title}" from ${item.collection}.`)}`}
                className="flex flex-1 items-center justify-center gap-1.5 rounded-full border border-[var(--border)] bg-[var(--raised)] px-3 py-2 text-xs font-medium text-[var(--text)] transition hover:border-[var(--accent)]"
              >
                <Sparkles size={14} className="text-[var(--accent)]" />
                <span>Ask Shanaya</span>
              </Link>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
