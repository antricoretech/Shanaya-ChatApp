'use client';

import { use, useCallback, useEffect, useState } from 'react';
import Link from 'next/link';
import {
  ArrowLeft,
  Coins,
  Film,
  Heart,
  Image as ImageIcon,
  Lock,
  RefreshCw,
} from 'lucide-react';
import { useAuth } from '../../../../lib/auth-context';
import { MomentMediaItem, MomentMediaViewer } from '../../../components/MomentMediaViewer';
import { MomentCollectionSummary } from '../../../components/MomentsLanding';

export default function CollectionDetailPage({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = use(params);
  const { user, transport } = useAuth();
  const [collection, setCollection] = useState<MomentCollectionSummary | null>(null);
  const [items, setItems] = useState<MomentMediaItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [authNotice, setAuthNotice] = useState<string | null>(null);
  const [viewerIndex, setViewerIndex] = useState<number | null>(null);

  const loadCollection = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await transport.request<{ collection: MomentCollectionSummary; items: MomentMediaItem[] }>(
        `/moments/collections/${encodeURIComponent(slug)}`
      );
      setCollection(res.collection);
      setItems(res.items ?? []);
    } catch {
      setError('This collection could not be found or is unavailable.');
    } finally {
      setLoading(false);
    }
  }, [slug, transport]);

  useEffect(() => {
    void loadCollection();
  }, [loadCollection, user?.id]);

  const handleToggleFavorite = async (item: MomentMediaItem) => {
    if (!user) {
      setAuthNotice('Sign in to save Moments to your personal library.');
      return;
    }
    setAuthNotice(null);
    const nextFav = !Boolean(item.is_favorite);
    setItems((prev) => prev.map((m) => (m.id === item.id ? { ...m, is_favorite: nextFav } : m)));
    try {
      await transport.request(`/media/${item.id}/favorite`, {
        method: nextFav ? 'POST' : 'DELETE',
      });
    } catch {
      setItems((prev) => prev.map((m) => (m.id === item.id ? { ...m, is_favorite: item.is_favorite } : m)));
    }
  };

  const unlockedCount = items.filter(
    (m) => m.is_unlocked || (m.required_plan === 'Free' && (m.credit_price ?? 0) === 0)
  ).length;

  return (
    <div className="w-full space-y-6 pb-8">
      <div className="flex items-center justify-between gap-3">
        <Link
          href="/moments"
          className="inline-flex min-h-[40px] items-center gap-2 rounded-full border border-[var(--border)] bg-[var(--surface)] px-4 py-2 text-xs font-medium text-[var(--text)] transition hover:border-[var(--accent)]"
        >
          <ArrowLeft size={14} />
          <span>Back to Moments</span>
        </Link>
      </div>

      {authNotice && (
        <div className="flex items-center justify-between gap-3 rounded-2xl border border-[var(--border)] bg-[var(--surface)] px-4 py-3 text-xs text-[var(--text)]">
          <span>{authNotice}</span>
          <Link
            href={`/sign-in?next=/moments/collections/${encodeURIComponent(slug)}`}
            className="rounded-full bg-[var(--accent)] px-3.5 py-1.5 font-semibold text-[var(--accent-ink)]"
          >
            Sign in
          </Link>
        </div>
      )}

      {loading ? (
        <div className="flex min-h-[260px] flex-col items-center justify-center gap-3 rounded-[28px] border border-[var(--border)] bg-[var(--surface)] p-8">
          <RefreshCw size={22} className="animate-spin text-[var(--accent)]" />
          <p className="text-xs text-[var(--muted)]">Loading collection…</p>
        </div>
      ) : error || !collection ? (
        <div className="flex min-h-[240px] flex-col items-center justify-center gap-3 rounded-[28px] border border-[var(--border)] bg-[var(--surface)] p-8 text-center">
          <p className="text-sm font-medium text-[var(--text)]">{error || 'Collection not found.'}</p>
          <Link
            href="/moments"
            className="rounded-full bg-[var(--accent)] px-4 py-2 text-xs font-semibold text-[var(--accent-ink)]"
          >
            Return to Moments
          </Link>
        </div>
      ) : (
        <>
          <section className="overflow-hidden rounded-[28px] border border-[var(--border)] bg-[var(--surface)] shadow-sm">
            <div className="grid grid-cols-1 md:grid-cols-[320px_1fr]">
              <div className="aspect-[4/3] w-full bg-black md:aspect-auto md:min-h-[240px]">
                {collection.cover_image_url && (
                  <img
                    src={collection.cover_image_url}
                    alt={collection.title}
                    className="h-full w-full object-cover object-top"
                  />
                )}
              </div>
              <div className="flex flex-col justify-between gap-4 p-6">
                <div className="space-y-2">
                  <p className="text-[11px] font-medium uppercase tracking-[0.2em] text-[var(--accent)]">
                    Collection
                  </p>
                  <h1 className="font-serif text-3xl font-semibold text-[var(--text)]">{collection.title}</h1>
                  <p className="text-sm leading-relaxed text-[var(--muted)]">{collection.description}</p>
                </div>
                <div className="flex flex-wrap items-center gap-3 border-t border-[var(--border)] pt-3 text-xs text-[var(--muted)]">
                  <span className="inline-flex items-center gap-1">
                    <ImageIcon size={13} className="text-[var(--accent)]" />
                    {collection.photo_count} photos
                  </span>
                  <span className="inline-flex items-center gap-1">
                    <Film size={13} className="text-[var(--accent)]" />
                    {collection.video_count} videos
                  </span>
                  <span>·</span>
                  <span>
                    {unlockedCount} of {items.length} accessible on your account
                  </span>
                </div>
              </div>
            </div>
          </section>

          {items.length === 0 ? (
            <div className="rounded-[24px] border border-[var(--border)] bg-[var(--surface)] p-10 text-center text-xs text-[var(--muted)]">
              No published Moments in this collection yet.
            </div>
          ) : (
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
              {items.map((item, idx) => {
                const isFree = item.required_plan === 'Free' && (item.credit_price ?? 0) === 0;
                const unlocked = Boolean(item.is_unlocked || isFree);
                return (
                  <article
                    key={item.id}
                    className="group relative overflow-hidden rounded-[20px] border border-[var(--border)] bg-[var(--surface)] shadow-sm transition hover:border-[var(--accent)]"
                  >
                    <button
                      type="button"
                      onClick={() => setViewerIndex(idx)}
                      className="relative block aspect-[3/4] w-full overflow-hidden bg-black text-left"
                    >
                      <img
                        src={item.image_url}
                        alt={item.title}
                        loading="lazy"
                        className={`h-full w-full object-cover object-top transition duration-300 group-hover:scale-105 ${
                          !unlocked ? 'blur-lg scale-110 brightness-75' : ''
                        }`}
                      />
                      <div className="pointer-events-none absolute inset-0 bg-gradient-to-t from-black/80 via-transparent to-black/25" />
                      {!unlocked && (
                        <span className="pointer-events-none absolute inset-0 flex items-center justify-center">
                          <span className="grid h-10 w-10 place-items-center rounded-full border border-white/25 bg-black/55 text-amber-200 backdrop-blur">
                            {(item.credit_price ?? 0) > 0 ? <Coins size={16} /> : <Lock size={16} />}
                          </span>
                        </span>
                      )}
                      <span className="absolute left-2.5 top-2.5 inline-flex items-center gap-1 rounded-full bg-black/60 px-2 py-0.5 text-[10px] font-medium uppercase tracking-wider text-white backdrop-blur">
                        {item.kind === 'video' ? <Film size={10} /> : <ImageIcon size={10} />}
                        <span>{item.kind === 'video' ? item.duration || 'Video' : 'Photo'}</span>
                      </span>
                      {!unlocked && (
                        <span className="absolute bottom-2.5 left-2.5 inline-flex items-center gap-1 rounded-full bg-black/65 px-2.5 py-1 text-[10px] font-medium text-amber-200 backdrop-blur">
                          {(item.credit_price ?? 0) > 0 ? (
                            <>
                              <Coins size={10} />
                              <span>{item.credit_price} credits</span>
                            </>
                          ) : (
                            <>
                              <Lock size={10} />
                              <span>{item.required_plan}</span>
                            </>
                          )}
                        </span>
                      )}
                    </button>

                    <button
                      type="button"
                      onClick={() => void handleToggleFavorite(item)}
                      aria-label={item.is_favorite ? `Remove ${item.title} from saved` : `Save ${item.title}`}
                      aria-pressed={Boolean(item.is_favorite)}
                      className="absolute right-2.5 top-2.5 grid h-8 w-8 place-items-center rounded-full bg-black/55 text-white backdrop-blur"
                    >
                      <Heart
                        size={14}
                        className={item.is_favorite ? 'text-rose-400' : 'text-white'}
                        fill={item.is_favorite ? 'currentColor' : 'none'}
                      />
                    </button>

                    <div className="p-3">
                      <h3 className="truncate font-serif text-sm font-semibold text-[var(--text)]">
                        {item.title}
                      </h3>
                      <p className="truncate text-[11px] text-[var(--muted)]">{item.description}</p>
                    </div>
                  </article>
                );
              })}
            </div>
          )}
        </>
      )}

      {viewerIndex !== null && (
        <MomentMediaViewer
          items={items}
          index={viewerIndex}
          onClose={() => setViewerIndex(null)}
          onNavigate={setViewerIndex}
          onToggleFavorite={(item) => void handleToggleFavorite(item)}
          onUnlocked={(mediaId) =>
            setItems((prev) => prev.map((m) => (m.id === mediaId ? { ...m, is_unlocked: true } : m)))
          }
        />
      )}
    </div>
  );
}
