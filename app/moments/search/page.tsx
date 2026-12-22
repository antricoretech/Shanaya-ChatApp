'use client';

import { useCallback, useEffect, useState } from 'react';
import Link from 'next/link';
import { ArrowLeft, Coins, Film, Heart, Image as ImageIcon, Lock, RefreshCw, Search } from 'lucide-react';
import { useAuth } from '../../../lib/auth-context';
import { MomentMediaItem, MomentMediaViewer } from '../../components/MomentMediaViewer';

export default function MomentsSearchPage() {
  const { user, transport } = useAuth();
  const [query, setQuery] = useState('');
  const [kind, setKind] = useState<'all' | 'photo' | 'video'>('all');
  const [sort, setSort] = useState<'latest' | 'oldest' | 'title'>('latest');
  const [items, setItems] = useState<MomentMediaItem[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [authNotice, setAuthNotice] = useState<string | null>(null);
  const [viewerIndex, setViewerIndex] = useState<number | null>(null);

  const runSearch = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params = new URLSearchParams({ sort, limit: '48' });
      if (query.trim()) params.set('q', query.trim());
      if (kind !== 'all') params.set('kind', kind);
      const res = await transport.request<{ items: MomentMediaItem[]; total: number }>(
        `/moments/search?${params.toString()}`
      );
      setItems(res.items ?? []);
      setTotal(res.total ?? 0);
    } catch {
      setError('Unable to search Moments right now.');
    } finally {
      setLoading(false);
    }
  }, [kind, query, sort, transport]);

  useEffect(() => {
    const t = window.setTimeout(() => void runSearch(), 180);
    return () => window.clearTimeout(t);
  }, [runSearch, user?.id]);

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

  return (
    <div className="w-full space-y-6 pb-8">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link
          href="/moments"
          className="inline-flex min-h-[40px] items-center gap-2 rounded-full border border-[var(--border)] bg-[var(--surface)] px-4 py-2 text-xs font-medium text-[var(--text)] transition hover:border-[var(--accent)]"
        >
          <ArrowLeft size={14} />
          <span>Back to Moments</span>
        </Link>
        <Link
          href="/moments/library"
          className="inline-flex min-h-[40px] items-center gap-2 rounded-full border border-[var(--border)] bg-[var(--surface)] px-4 py-2 text-xs font-medium text-[var(--text)] hover:border-[var(--accent)]"
        >
          <span>My Library</span>
        </Link>
      </div>

      <div className="space-y-4 rounded-[26px] border border-[var(--border)] bg-[var(--surface)] p-5 shadow-sm">
        <div>
          <h1 className="font-serif text-2xl font-semibold text-[var(--text)] sm:text-3xl">
            Search Moments
          </h1>
          <p className="text-xs text-[var(--muted)]">
            Find photos and videos by title, collection, or mood.
          </p>
        </div>

        <div className="flex flex-col gap-3 sm:flex-row">
          <div className="relative flex-1">
            <Search size={15} className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-[var(--muted)]" />
            <input
              type="search"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search titles, collections, or descriptions…"
              aria-label="Search Moments"
              className="w-full rounded-full border border-[var(--border)] bg-[var(--raised)] py-2.5 pl-10 pr-4 text-xs text-[var(--text)] outline-none focus:border-[var(--accent)]"
            />
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <div className="inline-flex rounded-full border border-[var(--border)] bg-[var(--raised)] p-1">
              {([
                ['all', 'All'],
                ['photo', 'Photos'],
                ['video', 'Videos'],
              ] as const).map(([k, label]) => (
                <button
                  key={k}
                  type="button"
                  onClick={() => setKind(k)}
                  className={`rounded-full px-3 py-1 text-xs font-medium transition ${
                    kind === k
                      ? 'bg-[var(--accent)] text-[var(--accent-ink)]'
                      : 'text-[var(--muted)]'
                  }`}
                >
                  {label}
                </button>
              ))}
            </div>

            <select
              aria-label="Sort Moments"
              value={sort}
              onChange={(e) => setSort(e.target.value as 'latest' | 'oldest' | 'title')}
              className="rounded-full border border-[var(--border)] bg-[var(--raised)] px-3.5 py-2 text-xs text-[var(--text)] outline-none"
            >
              <option value="latest">Latest first</option>
              <option value="oldest">Oldest first</option>
              <option value="title">Title (A–Z)</option>
            </select>
          </div>
        </div>
      </div>

      {authNotice && (
        <div className="flex items-center justify-between gap-3 rounded-2xl border border-[var(--border)] bg-[var(--surface)] px-4 py-3 text-xs text-[var(--text)]">
          <span>{authNotice}</span>
          <Link
            href="/sign-in?next=/moments/search"
            className="rounded-full bg-[var(--accent)] px-3.5 py-1.5 font-semibold text-[var(--accent-ink)]"
          >
            Sign in
          </Link>
        </div>
      )}

      {loading ? (
        <div className="flex min-h-[220px] items-center justify-center rounded-[24px] border border-[var(--border)] bg-[var(--surface)]">
          <RefreshCw size={20} className="animate-spin text-[var(--accent)]" />
        </div>
      ) : error ? (
        <div className="rounded-[24px] border border-[var(--border)] bg-[var(--surface)] p-8 text-center text-xs text-[var(--text)]">
          {error}
        </div>
      ) : items.length === 0 ? (
        <div className="rounded-[24px] border border-[var(--border)] bg-[var(--surface)] p-10 text-center text-xs text-[var(--muted)]">
          No Moments matched &ldquo;{query}&rdquo;.
        </div>
      ) : (
        <div className="space-y-3">
          <p className="text-xs text-[var(--muted)]">{total} results</p>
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
                        {(item.credit_price ?? 0) > 0 ? <Coins size={10} /> : <Lock size={10} />}
                        <span>{(item.credit_price ?? 0) > 0 ? `${item.credit_price} credits` : item.required_plan}</span>
                      </span>
                    )}
                  </button>
                  <button
                    type="button"
                    onClick={() => void handleToggleFavorite(item)}
                    aria-label={item.is_favorite ? `Remove ${item.title} from saved` : `Save ${item.title}`}
                    className="absolute right-2.5 top-2.5 grid h-8 w-8 place-items-center rounded-full bg-black/55 text-white backdrop-blur"
                  >
                    <Heart size={14} className={item.is_favorite ? 'text-rose-400' : 'text-white'} fill={item.is_favorite ? 'currentColor' : 'none'} />
                  </button>
                  <div className="p-3">
                    <h3 className="truncate font-serif text-sm font-semibold text-[var(--text)]">{item.title}</h3>
                    <p className="truncate text-[11px] text-[var(--muted)]">{item.collection}</p>
                  </div>
                </article>
              );
            })}
          </div>
        </div>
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
