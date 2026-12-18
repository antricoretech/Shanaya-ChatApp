'use client';

import { useCallback, useEffect, useState } from 'react';
import Link from 'next/link';
import {
  ArrowLeft,
  Bookmark,
  CheckCircle2,
  Film,
  Heart,
  Image as ImageIcon,
  Lock,
  MessageSquareHeart,
  RefreshCw,
} from 'lucide-react';
import { useAuth } from '../../../lib/auth-context';
import { MomentMediaItem, MomentMediaViewer } from '../../components/MomentMediaViewer';

interface GeneratedChatPhoto {
  conversation_id: string;
  conversation_title: string;
  filename: string;
  image_url: string;
  created_at: string;
}

export default function MomentsLibraryPage() {
  const { user, loading: authLoading, transport } = useAuth();
  const [tab, setTab] = useState<'saved' | 'unlocked' | 'chat'>('saved');
  const [kind, setKind] = useState<'all' | 'photo' | 'video'>('all');
  const [savedItems, setSavedItems] = useState<MomentMediaItem[]>([]);
  const [unlockedItems, setUnlockedItems] = useState<MomentMediaItem[]>([]);
  const [chatPhotos, setChatPhotos] = useState<GeneratedChatPhoto[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [viewerIndex, setViewerIndex] = useState<number | null>(null);

  const loadLibrary = useCallback(async () => {
    if (!user) {
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const kindQuery = kind === 'all' ? '' : `&kind=${kind}`;
      const [savedRes, unlockedRes, chatRes] = await Promise.all([
        transport.request<{ items: MomentMediaItem[] }>(`/moments/library/saved?limit=60${kindQuery}`),
        transport.request<{ items: MomentMediaItem[] }>(`/moments/library/unlocked?limit=60${kindQuery}`),
        transport.request<GeneratedChatPhoto[]>('/media/generated'),
      ]);
      setSavedItems(savedRes.items ?? []);
      setUnlockedItems(unlockedRes.items ?? []);
      setChatPhotos(chatRes ?? []);
    } catch {
      setError('Unable to load your library right now.');
    } finally {
      setLoading(false);
    }
  }, [kind, transport, user]);

  useEffect(() => {
    if (!authLoading) {
      void loadLibrary();
    }
  }, [authLoading, loadLibrary]);

  const activeMoments = tab === 'saved' ? savedItems : tab === 'unlocked' ? unlockedItems : [];

  const handleToggleFavorite = async (item: MomentMediaItem) => {
    if (!user) return;
    const nextFav = !Boolean(item.is_favorite);
    if (nextFav) {
      setSavedItems((prev) => (prev.some((m) => m.id === item.id) ? prev : [{ ...item, is_favorite: true }, ...prev]));
    } else {
      setSavedItems((prev) => prev.filter((m) => m.id !== item.id));
    }
    setUnlockedItems((prev) => prev.map((m) => (m.id === item.id ? { ...m, is_favorite: nextFav } : m)));
    try {
      await transport.request(`/media/${item.id}/favorite`, {
        method: nextFav ? 'POST' : 'DELETE',
      });
    } catch {
      void loadLibrary();
    }
  };

  return (
    <div className="mx-auto max-w-6xl space-y-6 pb-8">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link
          href="/moments"
          className="inline-flex min-h-[40px] items-center gap-2 rounded-full border border-[var(--border)] bg-[var(--surface)] px-4 py-2 text-xs font-medium text-[var(--text)] transition hover:border-[var(--accent)]"
        >
          <ArrowLeft size={14} />
          <span>Back to Moments</span>
        </Link>
        <Link
          href="/moments/search"
          className="inline-flex min-h-[40px] items-center gap-2 rounded-full border border-[var(--border)] bg-[var(--surface)] px-4 py-2 text-xs font-medium text-[var(--text)] hover:border-[var(--accent)]"
        >
          <span>Search Moments</span>
        </Link>
      </div>

      <div className="space-y-4 rounded-[26px] border border-[var(--border)] bg-[var(--surface)] p-5 shadow-sm">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <p className="text-[11px] font-medium uppercase tracking-[0.2em] text-[var(--accent)]">
              Personal Archive
            </p>
            <h1 className="font-serif text-2xl font-semibold text-[var(--text)] sm:text-3xl">
              My Library
            </h1>
            <p className="text-xs text-[var(--muted)]">
              Your saved Moments, unlocked collection items, and private chat photos.
            </p>
          </div>

          {user && tab !== 'chat' && (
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
          )}
        </div>

        <div role="tablist" aria-label="Library sections" className="flex flex-wrap gap-2">
          {([
            ['saved', `Saved (${savedItems.length})`, Bookmark],
            ['unlocked', `Unlocked (${unlockedItems.length})`, CheckCircle2],
            ['chat', `Chat Photos (${chatPhotos.length})`, MessageSquareHeart],
          ] as const).map(([key, label, Icon]) => (
            <button
              key={key}
              type="button"
              role="tab"
              aria-selected={tab === key}
              onClick={() => setTab(key)}
              className={`inline-flex items-center gap-1.5 rounded-full border px-4 py-2 text-xs font-medium transition ${
                tab === key
                  ? 'border-[var(--accent)] bg-[var(--accent)] text-[var(--accent-ink)]'
                  : 'border-[var(--border)] bg-[var(--raised)] text-[var(--text)]'
              }`}
            >
              <Icon size={13} />
              <span>{label}</span>
            </button>
          ))}
        </div>
      </div>

      {!authLoading && !user ? (
        <div className="flex flex-col items-center justify-center gap-3 rounded-[26px] border border-[var(--border)] bg-[var(--surface)] p-10 text-center">
          <Lock size={24} className="text-[var(--accent)]" />
          <p className="font-serif text-xl font-semibold text-[var(--text)]">Sign in to view My Library</p>
          <p className="max-w-sm text-xs text-[var(--muted)]">
            Your saved Moments, unlocked items, and private chat photos are tied securely to your account.
          </p>
          <Link
            href="/sign-in?next=/moments/library"
            className="rounded-full bg-[var(--accent)] px-5 py-2.5 text-xs font-semibold text-[var(--accent-ink)]"
          >
            Sign in
          </Link>
        </div>
      ) : loading ? (
        <div className="flex min-h-[220px] items-center justify-center rounded-[24px] border border-[var(--border)] bg-[var(--surface)]">
          <RefreshCw size={20} className="animate-spin text-[var(--accent)]" />
        </div>
      ) : error ? (
        <div className="rounded-[24px] border border-[var(--border)] bg-[var(--surface)] p-8 text-center text-xs text-[var(--text)]">
          {error}
        </div>
      ) : tab === 'chat' ? (
        chatPhotos.length === 0 ? (
          <div className="rounded-[24px] border border-[var(--border)] bg-[var(--surface)] p-10 text-center text-xs text-[var(--muted)]">
            No private chat photos generated yet. Request a photo in Chat with Shanaya.
          </div>
        ) : (
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
            {chatPhotos.map((photo) => (
              <Link
                key={`${photo.conversation_id}-${photo.filename}`}
                href={`/chat?c=${encodeURIComponent(photo.conversation_id)}`}
                className="group overflow-hidden rounded-[20px] border border-[var(--border)] bg-[var(--surface)] shadow-sm transition hover:border-[var(--accent)]"
              >
                <div className="aspect-[3/4] w-full overflow-hidden bg-black">
                  <img
                    src={photo.image_url}
                    alt={photo.conversation_title}
                    loading="lazy"
                    className="h-full w-full object-cover object-top transition duration-300 group-hover:scale-105"
                  />
                </div>
                <div className="p-3">
                  <p className="truncate font-serif text-sm font-semibold text-[var(--text)]">
                    {photo.conversation_title}
                  </p>
                  <p className="truncate text-[11px] text-[var(--muted)]">
                    Private Chat · {new Date(photo.created_at).toLocaleDateString()}
                  </p>
                </div>
              </Link>
            ))}
          </div>
        )
      ) : activeMoments.length === 0 ? (
        <div className="rounded-[24px] border border-[var(--border)] bg-[var(--surface)] p-10 text-center text-xs text-[var(--muted)]">
          {tab === 'saved'
            ? 'No saved Moments yet. Tap the heart on any Moment to save it here without spending credits.'
            : 'No unlocked Moments yet. Explore collections to unlock exclusive photos and videos.'}
        </div>
      ) : (
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
          {activeMoments.map((item, idx) => (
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
                  className="h-full w-full object-cover object-top transition duration-300 group-hover:scale-105"
                />
                <div className="pointer-events-none absolute inset-0 bg-gradient-to-t from-black/80 via-transparent to-black/25" />
                <span className="absolute left-2.5 top-2.5 inline-flex items-center gap-1 rounded-full bg-black/60 px-2 py-0.5 text-[10px] font-medium uppercase tracking-wider text-white backdrop-blur">
                  {item.kind === 'video' ? <Film size={10} /> : <ImageIcon size={10} />}
                  <span>{item.kind === 'video' ? item.duration || 'Video' : 'Photo'}</span>
                </span>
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
          ))}
        </div>
      )}

      {viewerIndex !== null && (
        <MomentMediaViewer
          items={activeMoments}
          index={viewerIndex}
          onClose={() => setViewerIndex(null)}
          onNavigate={setViewerIndex}
          onToggleFavorite={(item) => void handleToggleFavorite(item)}
          onUnlocked={(mediaId) => {
            setSavedItems((prev) => prev.map((m) => (m.id === mediaId ? { ...m, is_unlocked: true } : m)));
            setUnlockedItems((prev) => prev.map((m) => (m.id === mediaId ? { ...m, is_unlocked: true } : m)));
          }}
        />
      )}
    </div>
  );
}
