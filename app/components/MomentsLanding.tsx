'use client';

import { useCallback, useEffect, useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import {
  ArrowRight,
  Bell,
  Bookmark,
  Calendar,
  Coins,
  Film,
  FolderHeart,
  Heart,
  Image as ImageIcon,
  Lock,
  RefreshCw,
  Search,
  Sparkles,
} from 'lucide-react';
import { useAuth } from '../../lib/auth-context';
import { useShanaya } from '../../lib/app-context';
import { MomentMediaItem, MomentMediaViewer } from './MomentMediaViewer';

export interface MomentCollectionSummary {
  id: string;
  slug: string;
  title: string;
  description: string;
  cover_image_url?: string | null;
  featured: boolean;
  photo_count: number;
  video_count: number;
  total_count: number;
}

interface ReleaseItem {
  id: string;
  title: string;
  kind: string;
  category: string;
  release_at: string;
  required_plan: string;
  description: string;
  image_url?: string | null;
  status?: string;
  reminded?: boolean;
}

const MOMENTS_SCROLL_KEY = 'shanaya.moments.scrollY';

export function MomentsLanding() {
  const router = useRouter();
  const { user, transport } = useAuth();
  const { showToast } = useShanaya();
  const [collections, setCollections] = useState<MomentCollectionSummary[]>([]);
  const [latest, setLatest] = useState<MomentMediaItem[]>([]);
  const [releases, setReleases] = useState<ReleaseItem[]>([]);
  const [reminderBusyId, setReminderBusyId] = useState<string | null>(null);
  const [kindFilter, setKindFilter] = useState<'all' | 'photo' | 'video'>('all');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [authNotice, setAuthNotice] = useState<string | null>(null);
  const [viewerIndex, setViewerIndex] = useState<number | null>(null);

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const kindQuery = kindFilter === 'all' ? '' : `&kind=${kindFilter}`;
      const [cols, latestPage, relPage] = await Promise.all([
        transport.request<MomentCollectionSummary[]>('/moments/collections'),
        transport.request<{ items: MomentMediaItem[] }>(`/moments/latest?limit=24${kindQuery}`),
        transport.request<{ items: ReleaseItem[] }>('/releases?upcoming_only=true').catch(() => ({ items: [] })),
      ]);
      setCollections(cols ?? []);
      setLatest(latestPage?.items ?? []);
      setReleases(relPage?.items ?? []);
    } catch {
      setError('Unable to load Moments right now.');
    } finally {
      setLoading(false);
    }
  }, [kindFilter, transport]);

  useEffect(() => {
    void loadAll();
  }, [loadAll, user?.id]);

  // Restore scroll position when returning from a collection detail page
  useEffect(() => {
    if (loading || typeof window === 'undefined') return;
    const savedY = window.sessionStorage.getItem(MOMENTS_SCROLL_KEY);
    if (savedY) {
      window.sessionStorage.removeItem(MOMENTS_SCROLL_KEY);
      const y = Number(savedY);
      if (!Number.isNaN(y) && y > 0) {
        window.requestAnimationFrame(() => window.scrollTo({ top: y, behavior: 'auto' }));
      }
    }
  }, [loading]);

  const rememberScroll = () => {
    if (typeof window !== 'undefined') {
      window.sessionStorage.setItem(MOMENTS_SCROLL_KEY, String(window.scrollY));
    }
  };

  const handleToggleFavorite = async (item: MomentMediaItem) => {
    if (!user) {
      setAuthNotice('Sign in to save Moments to your personal library.');
      return;
    }
    setAuthNotice(null);
    const nextFav = !Boolean(item.is_favorite);
    setLatest((prev) => prev.map((m) => (m.id === item.id ? { ...m, is_favorite: nextFav } : m)));
    try {
      await transport.request(`/media/${item.id}/favorite`, {
        method: nextFav ? 'POST' : 'DELETE',
      });
    } catch {
      setLatest((prev) => prev.map((m) => (m.id === item.id ? { ...m, is_favorite: item.is_favorite } : m)));
    }
  };

  const handleUnlocked = (mediaId: string) => {
    setLatest((prev) => prev.map((m) => (m.id === mediaId ? { ...m, is_unlocked: true } : m)));
  };

  const handleToggleReleaseReminder = async (rel: ReleaseItem) => {
    if (!user) {
      showToast('Sign in to get an email notification when this Moment rolls out.');
      router.push('/sign-in');
      return;
    }
    if (reminderBusyId === rel.id) return;
    const nextReminded = !Boolean(rel.reminded);
    setReminderBusyId(rel.id);
    setReleases((prev) => prev.map((item) => (item.id === rel.id ? { ...item, reminded: nextReminded } : item)));
    try {
      await transport.request(`/releases/${rel.id}/reminder`, {
        method: nextReminded ? 'POST' : 'DELETE',
      });
      showToast(nextReminded ? 'Reminder saved! We will notify you when this Moment rolls out.' : 'Reminder removed.');
    } catch {
      setReleases((prev) => prev.map((item) => (item.id === rel.id ? { ...item, reminded: rel.reminded } : item)));
      showToast('Could not update reminder right now.');
    } finally {
      setReminderBusyId(null);
    }
  };

  const featuredCollection = collections.find((c) => c.featured) ?? collections[0] ?? null;
  const shelfCollections = collections.filter((c) => !featuredCollection || c.id !== featuredCollection.id);

  return (
    <div className="w-full space-y-8 pb-8">
      {/* Compact Editorial Header + Search & Library Entry */}
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div className="space-y-1">
          <p className="text-xs font-medium uppercase tracking-[0.18em] text-[var(--accent)]">
            Curated Gallery
          </p>
          <h1 className="font-serif text-3xl font-semibold text-[var(--text)] sm:text-4xl">
            Moments
          </h1>
          <p className="text-sm text-[var(--muted)]">
            Editorial photo &amp; video collections from Shanaya&apos;s world.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <Link
            href="/moments/search"
            onClick={rememberScroll}
            className="inline-flex min-h-[44px] items-center gap-2 rounded-full border border-[var(--border)] bg-[var(--surface)] px-4 py-2 text-xs sm:text-sm font-medium text-[var(--text)] shadow-sm transition hover:border-[var(--accent)]"
          >
            <Search size={15} className="text-[var(--accent)]" />
            <span>Search</span>
          </Link>
          <Link
            href="/moments/library"
            onClick={rememberScroll}
            className="inline-flex min-h-[44px] items-center gap-2 rounded-full bg-[var(--accent)] px-4 py-2 text-xs sm:text-sm font-semibold text-[var(--accent-ink)] shadow-sm transition hover:brightness-110"
          >
            <Bookmark size={14} />
            <span>My Library</span>
          </Link>
        </div>
      </div>

      {authNotice && (
        <div className="flex items-center justify-between gap-3 rounded-2xl border border-[var(--border)] bg-[var(--surface)] px-4 py-3 text-xs text-[var(--text)] shadow-sm">
          <span>{authNotice}</span>
          <Link
            href="/sign-in?next=/moments"
            className="shrink-0 rounded-full bg-[var(--accent)] px-3.5 py-1.5 font-semibold text-[var(--accent-ink)]"
          >
            Sign in
          </Link>
        </div>
      )}

      {loading ? (
        <div className="space-y-8" aria-label="Loading Moments & collections" aria-busy="true">
          <div className="overflow-hidden rounded-[28px] border border-[var(--border)] bg-[var(--surface)] shadow-sm">
            <div className="grid grid-cols-1 md:grid-cols-[1.1fr_1fr]">
              <div className="aspect-[4/3] w-full animate-pulse bg-[var(--raised)] md:aspect-auto md:min-h-[320px]" />
              <div className="space-y-4 p-6 sm:p-8">
                <div className="h-7 w-48 animate-pulse rounded bg-[var(--raised)]" />
                <div className="h-4 w-full animate-pulse rounded bg-[var(--raised)]" />
                <div className="h-4 w-3/4 animate-pulse rounded bg-[var(--raised)]" />
                <div className="mt-6 h-10 w-36 animate-pulse rounded-full bg-[var(--raised)]" />
              </div>
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
            {[0, 1, 2, 3].map((idx) => (
              <div
                key={idx}
                className="aspect-[4/5] animate-pulse rounded-[22px] border border-[var(--border)] bg-[var(--surface)]"
              />
            ))}
          </div>
        </div>
      ) : error ? (
        <div className="flex min-h-[260px] flex-col items-center justify-center gap-3 rounded-[28px] border border-[var(--border)] bg-[var(--surface)] p-8 text-center">
          <p className="text-sm font-medium text-[var(--text)]">{error}</p>
          <button
            type="button"
            onClick={() => void loadAll()}
            className="inline-flex items-center gap-1.5 rounded-full bg-[var(--accent)] px-4 py-2 text-xs font-semibold text-[var(--accent-ink)]"
          >
            <RefreshCw size={13} />
            <span>Retry</span>
          </button>
        </div>
      ) : (
        <>
          {/* Featured Collection Hero */}
          {featuredCollection && (
            <section aria-label="Featured collection" className="overflow-hidden rounded-[26px] border border-[var(--border)] bg-gradient-to-br from-[var(--surface)] via-[var(--surface)] to-[var(--raised)]/60 shadow-sm">
              <div className="grid grid-cols-1 md:grid-cols-[0.95fr_1.05fr]">
                <div className="relative aspect-[4/3] w-full overflow-hidden bg-[var(--raised)] md:aspect-auto md:h-[340px] lg:h-[360px]">
                  {featuredCollection.cover_image_url ? (
                    <img
                      src={featuredCollection.cover_image_url}
                      alt={featuredCollection.title}
                      className="h-full w-full object-cover object-[50%_16%]"
                    />
                  ) : (
                    <div className="grid h-full w-full place-items-center bg-[var(--raised)] text-[var(--muted)]">
                      <FolderHeart size={36} />
                    </div>
                  )}
                  <span className="absolute left-4 top-4 inline-flex items-center gap-1 rounded-full bg-[#17131E]/75 px-3 py-1 text-xs font-semibold uppercase tracking-wider text-amber-200 backdrop-blur-sm">
                    <Sparkles size={12} />
                    <span>Featured Collection</span>
                  </span>
                </div>

                <div className="flex flex-col justify-between gap-4 p-5 sm:p-6 lg:p-7">
                  <div className="space-y-2.5">
                    <p className="text-xs font-semibold uppercase tracking-[0.16em] text-[var(--accent)]">
                      Curated Vault &middot; Editorial Drop
                    </p>
                    <h2 className="font-serif text-2xl font-semibold text-[var(--text)] sm:text-3xl">
                      {featuredCollection.title}
                    </h2>
                    <p className="text-sm leading-relaxed text-[var(--muted)]">
                      {featuredCollection.description}
                    </p>
                    <div className="flex flex-wrap items-center gap-2 pt-1 text-xs font-medium text-[var(--text)]">
                      <span className="inline-flex items-center gap-1.5 rounded-full border border-[var(--border)] bg-[var(--bg)]/70 px-3 py-1">
                        <ImageIcon size={12} className="text-[var(--accent)]" />
                        {featuredCollection.photo_count} photos
                      </span>
                      <span className="inline-flex items-center gap-1.5 rounded-full border border-[var(--border)] bg-[var(--bg)]/70 px-3 py-1">
                        <Film size={12} className="text-[var(--accent)]" />
                        {featuredCollection.video_count} videos
                      </span>
                      <span className="inline-flex items-center gap-1.5 rounded-full border border-[var(--border)] bg-[var(--bg)]/70 px-3 py-1 text-[var(--muted)]">
                        Permanent Vault Access
                      </span>
                    </div>
                  </div>

                  {latest.length > 0 && (
                    <div className="space-y-1.5">
                      <p className="text-xs font-semibold uppercase tracking-[0.14em] text-[var(--muted)]">
                        Latest highlights
                      </p>
                      <div className="grid grid-cols-3 gap-2">
                        {latest.slice(0, 3).map((preview, idx) => {
                          const previewFree = preview.required_plan === 'Free' && (preview.credit_price ?? 0) === 0;
                          const previewUnlocked = Boolean(preview.is_unlocked || previewFree);
                          return (
                            <button
                              key={preview.id}
                              type="button"
                              onClick={() => setViewerIndex(idx)}
                              className="group/thumb relative aspect-[4/3] overflow-hidden rounded-xl border border-[var(--border)] bg-[var(--raised)]"
                            >
                              <img
                                src={preview.image_url}
                                alt={preview.title}
                                className={`h-full w-full object-cover object-[50%_18%] transition duration-300 group-hover/thumb:scale-105 ${
                                  !previewUnlocked ? 'blur-md scale-110 brightness-75' : ''
                                }`}
                              />
                              {!previewUnlocked && (
                                <span className="pointer-events-none absolute inset-0 grid place-items-center bg-black/20">
                                  <span className="grid h-7 w-7 place-items-center rounded-full bg-black/60 text-amber-200 backdrop-blur">
                                    <Lock size={12} />
                                  </span>
                                </span>
                              )}
                            </button>
                          );
                        })}
                      </div>
                    </div>
                  )}

                  <div className="flex flex-wrap items-center gap-2.5 pt-1">
                    <Link
                      href={`/moments/collections/${encodeURIComponent(featuredCollection.slug)}`}
                      onClick={rememberScroll}
                      className="inline-flex items-center gap-2 rounded-full bg-[var(--accent)] px-5 py-2.5 text-xs font-semibold text-[var(--accent-ink)] shadow transition hover:brightness-110"
                    >
                      <span>Explore collection</span>
                      <ArrowRight size={14} />
                    </Link>
                    <Link
                      href="/chat"
                      className="inline-flex items-center gap-1.5 rounded-full border border-[var(--border)] bg-[var(--bg)] px-4 py-2.5 text-xs font-medium text-[var(--text)] transition hover:border-[var(--accent)]"
                    >
                      <span>Ask Shanaya</span>
                    </Link>
                  </div>
                </div>
              </div>
            </section>
          )}

          {/* Curated Collection Shelves */}
          {shelfCollections.length > 0 && (
            <section className="space-y-3">
              <div className="flex items-center justify-between">
                <h2 className="font-serif text-xl font-semibold text-[var(--text)] sm:text-2xl">
                  Curated Collections
                </h2>
                <span className="text-xs text-[var(--muted)]">
                  {collections.length} collections
                </span>
              </div>
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
                {shelfCollections.map((col) => (
                  <Link
                    key={col.id}
                    href={`/moments/collections/${encodeURIComponent(col.slug)}`}
                    onClick={rememberScroll}
                    className="group overflow-hidden rounded-[22px] border border-[var(--border)] bg-[var(--surface)] shadow-sm transition hover:border-[var(--accent)]"
                  >
                    <div className="relative aspect-[5/4] w-full overflow-hidden bg-[var(--raised)]">
                      {col.cover_image_url ? (
                        <img
                          src={col.cover_image_url}
                          alt={col.title}
                          loading="lazy"
                          className="h-full w-full object-cover object-[50%_18%] transition duration-300 group-hover:scale-105"
                        />
                      ) : (
                        <div className="grid h-full w-full place-items-center bg-[var(--raised)] text-[var(--muted)]">
                          <FolderHeart size={28} />
                        </div>
                      )}
                    </div>
                    <div className="space-y-1.5 p-4">
                      <div className="flex items-center justify-between gap-2">
                        <h3 className="truncate font-serif text-lg font-semibold text-[var(--text)]">
                          {col.title}
                        </h3>
                        <ArrowRight size={14} className="shrink-0 text-[var(--accent)] transition group-hover:translate-x-0.5" />
                      </div>
                      <p className="line-clamp-2 text-sm text-[var(--muted)]">{col.description}</p>
                      <p className="pt-1 text-xs font-medium text-[var(--muted)]">
                        {col.photo_count} photos · {col.video_count} videos
                      </p>
                    </div>
                  </Link>
                ))}
              </div>
            </section>
          )}

          {/* Latest Moments Gallery */}
          <section className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h2 className="font-serif text-xl font-semibold text-[var(--text)] sm:text-2xl">
                Latest Moments
              </h2>
              <div
                role="tablist"
                aria-label="Media type"
                className="inline-flex items-center gap-1 rounded-full border border-[var(--border)] bg-[var(--surface)] p-1"
              >
                {([
                  ['all', 'All'],
                  ['photo', 'Photos'],
                  ['video', 'Videos'],
                ] as const).map(([key, label]) => (
                  <button
                    key={key}
                    type="button"
                    role="tab"
                    aria-selected={kindFilter === key}
                    onClick={() => setKindFilter(key)}
                    className={`rounded-full px-3.5 py-1 text-xs font-medium transition ${
                      kindFilter === key
                        ? 'bg-[var(--accent)] text-[var(--accent-ink)]'
                        : 'text-[var(--muted)] hover:text-[var(--text)]'
                    }`}
                  >
                    {label}
                  </button>
                ))}
              </div>
            </div>

            {latest.length === 0 ? (
              <div className="rounded-[24px] border border-[var(--border)] bg-[var(--surface)] p-10 text-center text-xs text-[var(--muted)]">
                No Moments match this view yet.
              </div>
            ) : (
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
                {latest.map((item, idx) => {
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

                        <span className="absolute left-2.5 top-2.5 inline-flex items-center gap-1 rounded-full bg-black/60 px-2.5 py-0.5 text-xs font-medium uppercase tracking-wider text-white backdrop-blur">
                          {item.kind === 'video' ? <Film size={11} /> : <ImageIcon size={11} />}
                          <span>{item.kind === 'video' ? item.duration || 'Video' : 'Photo'}</span>
                        </span>

                        {!unlocked && (
                          <span className="absolute bottom-2.5 left-2.5 inline-flex items-center gap-1 rounded-full bg-black/65 px-2.5 py-1 text-xs font-medium text-amber-200 backdrop-blur">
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
                        className="absolute right-2.5 top-2.5 grid h-8 w-8 place-items-center rounded-full bg-black/55 text-white backdrop-blur transition hover:bg-black/80"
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
                        <p className="truncate text-[11px] text-[var(--muted)]">{item.collection}</p>
                      </div>
                    </article>
                  );
                })}
              </div>
            )}
          </section>

          {/* Upcoming Scheduled Releases */}
          {(() => {
            const nowMs = Date.now();
            const upcomingList = releases
              .filter((r) => r.status !== 'published' && new Date(r.release_at).getTime() >= nowMs)
              .slice(0, 3);
            if (upcomingList.length === 0) return null;
            return (
              <section className="space-y-3">
                <h2 className="font-serif text-xl font-semibold text-[var(--text)]">Coming Soon</h2>
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
                  {upcomingList.map((rel) => (
                    <div
                      key={rel.id}
                      className="flex items-center justify-between gap-3 rounded-[20px] border border-[var(--border)] bg-[var(--surface)] p-4"
                    >
                      <div className="min-w-0">
                        <p className="truncate font-serif text-base font-semibold text-[var(--text)]">
                          {rel.title}
                        </p>
                        <p className="mt-0.5 flex items-center gap-1.5 text-[11px] text-[var(--muted)]">
                          <Calendar size={12} className="text-[var(--accent)]" />
                          <span>
                            {new Date(rel.release_at).toLocaleDateString()} · {rel.required_plan}
                          </span>
                        </p>
                      </div>
                      <button
                        type="button"
                        disabled={reminderBusyId === rel.id}
                        aria-label={rel.reminded ? `Remove reminder for ${rel.title}` : `Remind me when ${rel.title} rolls out`}
                        aria-pressed={Boolean(rel.reminded)}
                        title={user ? (rel.reminded ? 'Reminder saved — click to remove' : 'Notify me when this Moment rolls out') : 'Sign in to set release reminder'}
                        onClick={() => void handleToggleReleaseReminder(rel)}
                        className={`grid h-9 w-9 shrink-0 place-items-center rounded-full border transition ${
                          rel.reminded
                            ? 'border-[var(--accent)] bg-[var(--accent)] text-[var(--accent-ink)]'
                            : 'border-[var(--border)] bg-[var(--raised)] text-[var(--accent)] hover:border-[var(--accent)]'
                        }`}
                      >
                        <Bell size={15} fill={rel.reminded ? 'currentColor' : 'none'} />
                      </button>
                    </div>
                  ))}
                </div>
              </section>
            );
          })()}
        </>
      )}

      {viewerIndex !== null && (
        <MomentMediaViewer
          items={latest}
          index={viewerIndex}
          onClose={() => setViewerIndex(null)}
          onNavigate={setViewerIndex}
          onToggleFavorite={(item) => void handleToggleFavorite(item)}
          onUnlocked={handleUnlocked}
        />
      )}
    </div>
  );
}
