'use client';

import { FormEvent, TouchEvent, useCallback, useEffect, useMemo, useRef, useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import {
  ArrowUpRight,
  Bookmark,
  Calendar,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  ChevronUp,
  Heart,
  ImageOff,
  MessageCircle,
  Music2,
  RefreshCw,
  Send,
  Share2,
  Sparkles,
  Volume2,
  VolumeX,
} from 'lucide-react';
import { useAuth } from '../../lib/auth-context';
import { trackEvent } from '../../lib/analytics';

export interface DiscoverFeedPost {
  id: string;
  title: string;
  caption: string;
  kind: 'reel' | 'photo' | 'carousel';
  media_urls: string[];
  poster_url?: string | null;
  alt_text?: string | null;
  audio_url?: string | null;
  audio_label?: string | null;
  chat_prompt?: string | null;
  likes: number;
  liked?: boolean;
  saved?: boolean;
  status?: string;
  created_at?: string | null;
}

interface RelatedMomentItem {
  id: string;
  title: string;
  kind: string;
  required_plan: string;
  image_url: string;
}

interface UpcomingReleaseItem {
  id: string;
  title: string;
  kind: string;
  release_at: string;
  required_plan: string;
}

const SESSION_POST_KEY = 'shanaya.discover.activePostId';

function DiscoverCard({
  post,
  isActive,
  isAdjacent,
  muted,
  onToggleMute,
  onLike,
  onSave,
  pendingLike,
  pendingSave,
}: {
  post: DiscoverFeedPost;
  isActive: boolean;
  isAdjacent: boolean;
  muted: boolean;
  onToggleMute: () => void;
  onLike: () => void;
  onSave: () => void;
  pendingLike: boolean;
  pendingSave: boolean;
}) {
  const [slide, setSlide] = useState(0);
  const [captionExpanded, setCaptionExpanded] = useState(false);
  const [heartBurst, setHeartBurst] = useState(false);
  const [copied, setCopied] = useState(false);
  const [mediaFailed, setMediaFailed] = useState(false);
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const touchStartX = useRef<number | null>(null);
  const touchStartY = useRef<number | null>(null);

  const urls = post.media_urls.length ? post.media_urls : ['/shanaya-portrait.jpg'];
  const currentUrl = urls[slide % urls.length];

  useEffect(() => {
    setMediaFailed(false);
  }, [currentUrl]);

  const syncPlayback = useCallback(() => {
    const visible = typeof document === 'undefined' ? true : document.visibilityState === 'visible';
    const shouldPlay = isActive && visible && !mediaFailed;
    if (videoRef.current) {
      videoRef.current.muted = muted;
      if (shouldPlay) {
        void videoRef.current.play().catch(() => {});
      } else {
        videoRef.current.pause();
      }
    }
    if (audioRef.current) {
      audioRef.current.muted = muted;
      if (shouldPlay && !muted) {
        void audioRef.current.play().catch(() => {});
      } else {
        audioRef.current.pause();
      }
    }
  }, [isActive, mediaFailed, muted]);

  useEffect(() => {
    syncPlayback();
  }, [syncPlayback]);

  useEffect(() => {
    const onVisibility = () => syncPlayback();
    document.addEventListener('visibilitychange', onVisibility);
    return () => document.removeEventListener('visibilitychange', onVisibility);
  }, [syncPlayback]);

  const handleDoubleTap = () => {
    if (!post.liked && !pendingLike) onLike();
    setHeartBurst(true);
    window.setTimeout(() => setHeartBurst(false), 650);
  };

  const handleShare = async () => {
    const shareUrl =
      typeof window !== 'undefined'
        ? `${window.location.origin}/discover?post=${encodeURIComponent(post.id)}`
        : '';
    trackEvent('discover_post_shared', { post_id: post.id, kind: post.kind });
    if (typeof navigator !== 'undefined' && typeof navigator.share === 'function') {
      try {
        await navigator.share({
          title: `${post.title} — Shanaya`,
          text: post.caption || 'Explore this look on Shanaya.',
          url: shareUrl,
        });
        return;
      } catch {
        // Fallback to clipboard
      }
    }
    if (typeof navigator !== 'undefined' && navigator.clipboard && shareUrl) {
      try {
        await navigator.clipboard.writeText(shareUrl);
        setCopied(true);
        window.setTimeout(() => setCopied(false), 1800);
      } catch {}
    }
  };

  const handleTouchStart = (e: TouchEvent<HTMLElement>) => {
    if (urls.length <= 1) return;
    touchStartX.current = e.touches[0]?.clientX ?? null;
    touchStartY.current = e.touches[0]?.clientY ?? null;
  };

  const handleTouchEnd = (e: TouchEvent<HTMLElement>) => {
    if (urls.length <= 1 || touchStartX.current === null || touchStartY.current === null) return;
    const dx = (e.changedTouches[0]?.clientX ?? touchStartX.current) - touchStartX.current;
    const dy = (e.changedTouches[0]?.clientY ?? touchStartY.current) - touchStartY.current;
    touchStartX.current = null;
    touchStartY.current = null;
    if (Math.abs(dx) > 42 && Math.abs(dx) > Math.abs(dy) * 1.4) {
      e.stopPropagation();
      if (dx < 0) setSlide((s) => (s + 1) % urls.length);
      else setSlide((s) => (s - 1 + urls.length) % urls.length);
    }
  };

  const hasAudio = post.kind === 'reel' || Boolean(post.audio_url);
  const chatHref = `/chat?prompt=${encodeURIComponent(post.chat_prompt || `Tell me about "${post.title}"`)}`;

  return (
    <article
      onDoubleClick={handleDoubleTap}
      onTouchStart={handleTouchStart}
      onTouchEnd={handleTouchEnd}
      aria-label={post.title}
      className="relative h-full w-full snap-start overflow-hidden rounded-[24px] border border-[var(--color-border)] bg-black shadow-2xl select-none"
    >
      {mediaFailed ? (
        <div className="flex h-full w-full flex-col items-center justify-center gap-2 bg-[var(--color-surface)] p-6 text-center">
          <ImageOff size={28} className="text-[var(--color-text-muted)]" />
          <p className="text-sm font-medium text-[var(--color-text)]">Media unavailable</p>
          <p className="text-xs text-[var(--color-text-muted)]">This item could not be loaded right now.</p>
        </div>
      ) : post.kind === 'reel' ? (
        isAdjacent ? (
          <video
            ref={videoRef}
            src={currentUrl}
            poster={post.poster_url || undefined}
            className="h-full w-full object-cover"
            loop
            playsInline
            muted={muted}
            preload={isActive ? 'auto' : 'metadata'}
            onError={() => setMediaFailed(true)}
          />
        ) : post.poster_url ? (
          <img
            src={post.poster_url}
            alt={post.alt_text || post.title}
            className="h-full w-full object-cover"
          />
        ) : (
          <div className="h-full w-full bg-[var(--color-surface)]" />
        )
      ) : (
        <img
          src={currentUrl}
          alt={post.alt_text || post.title}
          loading={isAdjacent ? 'eager' : 'lazy'}
          onError={() => setMediaFailed(true)}
          className="h-full w-full object-cover"
        />
      )}

      {heartBurst && (
        <div className="pointer-events-none absolute inset-0 z-20 grid place-items-center">
          <Heart
            size={84}
            className="animate-ping text-[var(--color-accent)] drop-shadow-[0_0_24px_rgba(199,125,150,0.85)]"
            fill="currentColor"
          />
        </div>
      )}

      {post.audio_url && isAdjacent && <audio ref={audioRef} src={post.audio_url} loop muted={muted} />}

      {/* Readability gradient */}
      <div className="pointer-events-none absolute inset-0 bg-gradient-to-t from-black/85 via-black/15 to-black/30" />

      {/* Top controls: Sound pill + Carousel indicator */}
      <div className="absolute left-3.5 right-3.5 top-3.5 flex items-center justify-between gap-2">
        {hasAudio ? (
          <button
            type="button"
            onClick={onToggleMute}
            aria-label={muted ? 'Unmute audio' : 'Mute audio'}
            className="inline-flex items-center gap-1.5 rounded-full bg-black/60 px-3 py-1.5 text-xs font-medium text-white backdrop-blur transition hover:bg-black/80"
          >
            {muted ? <VolumeX size={13} /> : <Volume2 size={13} />}
            <span>{muted ? 'Tap for sound' : 'Sound on'}</span>
          </button>
        ) : (
          <span className="rounded-full bg-black/55 px-2.5 py-1 text-[10px] uppercase tracking-wider text-amber-200 backdrop-blur">
            {post.kind === 'carousel' ? `Carousel · ${slide + 1}/${urls.length}` : 'Photo'}
          </span>
        )}

        {urls.length > 1 && (
          <div className="flex items-center gap-1">
            {urls.map((_, i) => (
              <button
                key={i}
                type="button"
                aria-label={`Slide ${i + 1}`}
                onClick={() => setSlide(i)}
                className={`h-1.5 rounded-full transition-all ${i === slide ? 'w-4 bg-white' : 'w-1.5 bg-white/45'}`}
              />
            ))}
          </div>
        )}
      </div>

      {/* Carousel Left/Right Arrows */}
      {urls.length > 1 && (
        <>
          <button
            type="button"
            aria-label="Previous slide"
            onClick={() => setSlide((slide - 1 + urls.length) % urls.length)}
            className="absolute left-2.5 top-1/2 -translate-y-1/2 rounded-full bg-black/55 p-1.5 text-white backdrop-blur transition hover:bg-black/80"
          >
            <ChevronLeft size={18} />
          </button>
          <button
            type="button"
            aria-label="Next slide"
            onClick={() => setSlide((slide + 1) % urls.length)}
            className="absolute right-14 top-1/2 -translate-y-1/2 rounded-full bg-black/55 p-1.5 text-white backdrop-blur transition hover:bg-black/80"
          >
            <ChevronRight size={18} />
          </button>
        </>
      )}

      {/* Right-Side Action Rail */}
      <div className="absolute bottom-24 right-3 flex flex-col items-center gap-3.5 text-white">
        <button
          type="button"
          onClick={onLike}
          disabled={pendingLike}
          aria-pressed={Boolean(post.liked)}
          aria-label={post.liked ? 'Unlike post' : 'Like post'}
          className="flex flex-col items-center gap-1 disabled:opacity-60"
        >
          <span
            className={`grid h-10 w-10 place-items-center rounded-full bg-black/55 backdrop-blur transition ${
              post.liked ? 'scale-110 text-rose-400' : 'hover:bg-black/75'
            }`}
          >
            <Heart size={20} fill={post.liked ? 'currentColor' : 'none'} />
          </span>
          <span className="text-[11px] font-medium drop-shadow">{post.likes}</span>
        </button>

        <Link href={chatHref} aria-label="Chat about this look" className="flex flex-col items-center gap-1">
          <span className="grid h-10 w-10 place-items-center rounded-full bg-black/55 backdrop-blur transition hover:bg-black/75">
            <MessageCircle size={20} />
          </span>
          <span className="text-[11px] font-medium drop-shadow">Chat</span>
        </Link>

        <button
          type="button"
          onClick={onSave}
          disabled={pendingSave}
          aria-pressed={Boolean(post.saved)}
          aria-label={post.saved ? 'Remove from saved' : 'Save post'}
          className="flex flex-col items-center gap-1 disabled:opacity-60"
        >
          <span
            className={`grid h-10 w-10 place-items-center rounded-full bg-black/55 backdrop-blur transition ${
              post.saved ? 'text-amber-300' : 'hover:bg-black/75'
            }`}
          >
            <Bookmark size={20} fill={post.saved ? 'currentColor' : 'none'} />
          </span>
          <span className="text-[11px] font-medium drop-shadow">{post.saved ? 'Saved' : 'Save'}</span>
        </button>

        <button
          type="button"
          onClick={() => void handleShare()}
          aria-label="Share post"
          className="flex flex-col items-center gap-1"
        >
          <span className="grid h-10 w-10 place-items-center rounded-full bg-black/55 backdrop-blur transition hover:bg-black/75">
            <Share2 size={18} />
          </span>
          <span className="text-[11px] font-medium drop-shadow">{copied ? 'Copied' : 'Share'}</span>
        </button>

        {hasAudio && (
          <button
            type="button"
            onClick={onToggleMute}
            aria-label={muted ? 'Unmute audio' : 'Mute audio'}
            className="flex flex-col items-center gap-1"
          >
            <span className="grid h-10 w-10 place-items-center rounded-full bg-black/55 backdrop-blur transition hover:bg-black/75">
              {muted ? <VolumeX size={18} /> : <Volume2 size={18} />}
            </span>
            <span className="text-[11px] font-medium drop-shadow">{muted ? 'Muted' : 'Audio'}</span>
          </button>
        )}
      </div>

      {/* Bottom Overlay: Shanaya Profile + Message CTA + Caption */}
      <div className="absolute bottom-4 left-4 right-16 space-y-2 text-white">
        <div className="flex items-center gap-2.5">
          <img
            src="/shanaya-portrait.jpg"
            alt="Shanaya Mehra"
            className="h-9 w-9 shrink-0 rounded-full border border-white/30 object-cover"
          />
          <span className="text-sm font-semibold drop-shadow">Shanaya Mehra</span>
          <Link
            href={chatHref}
            className="rounded-full bg-[var(--color-accent)] px-3 py-1 text-xs font-semibold text-[var(--color-accent-ink)] shadow transition hover:brightness-110"
          >
            Message
          </Link>
        </div>

        <div>
          <h3 className="text-sm font-bold leading-snug drop-shadow">{post.title}</h3>
          {post.caption && (
            <button
              type="button"
              onClick={() => setCaptionExpanded((v) => !v)}
              className="mt-0.5 block text-left"
            >
              <p className={`${captionExpanded ? '' : 'line-clamp-2'} text-xs leading-relaxed text-white/90 drop-shadow`}>
                {post.caption}
              </p>
              <span className="text-[10px] font-medium text-amber-200/95">
                {captionExpanded ? 'Show less' : 'more'}
              </span>
            </button>
          )}
        </div>

        <div className="flex items-center justify-between gap-2">
          <div className="flex min-w-0 items-center gap-1.5 text-[11px] text-white/80">
            <Music2 size={12} className="shrink-0" />
            <span className="truncate">{post.audio_label || 'Original audio · Shanaya Mehra'}</span>
          </div>
          <Link
            href={`/chat?prompt=${encodeURIComponent(`Love this look! ${post.chat_prompt || post.title}`)}`}
            className="inline-flex shrink-0 items-center gap-1 rounded-full border border-white/25 bg-black/50 px-2.5 py-1 text-[10px] font-medium text-white backdrop-blur transition hover:bg-black/75"
          >
            <Sparkles size={11} className="text-amber-200" />
            <span>React</span>
          </Link>
        </div>
      </div>
    </article>
  );
}

export function DiscoverReelsFeed({ authenticated: authenticatedProp }: { authenticated?: boolean }) {
  const router = useRouter();
  const { user, transport } = useAuth();
  const authenticated = authenticatedProp ?? Boolean(user);

  const [posts, setPosts] = useState<DiscoverFeedPost[]>([]);
  const [relatedMoments, setRelatedMoments] = useState<RelatedMomentItem[]>([]);
  const [upcomingReleases, setUpcomingReleases] = useState<UpcomingReleaseItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [authNotice, setAuthNotice] = useState<string | null>(null);
  const [filter, setFilter] = useState<'all' | 'reel' | 'photo' | 'saved'>('all');
  const [muted, setMuted] = useState(true);
  const [activeSlide, setActiveSlide] = useState(0);
  const [quickNote, setQuickNote] = useState('');
  const [pendingLikes, setPendingLikes] = useState<Record<string, boolean>>({});
  const [pendingSaves, setPendingSaves] = useState<Record<string, boolean>>({});
  const feedRef = useRef<HTMLDivElement | null>(null);
  const restoredPositionRef = useRef(false);

  const fetchFeed = useCallback(async () => {
    setLoading(true);
    setLoadError(null);
    try {
      const data = await transport.request<{ items: DiscoverFeedPost[] }>('/discover/feed?limit=100');
      setPosts(data.items ?? []);
    } catch {
      setLoadError('Unable to load Discover feed right now.');
    } finally {
      setLoading(false);
    }
  }, [transport]);

  useEffect(() => {
    void fetchFeed();
  }, [fetchFeed, user?.id]);

  useEffect(() => {
    let active = true;
    Promise.all([
      transport.request<RelatedMomentItem[]>('/media/public').catch(() => []),
      transport.request<{ items: UpcomingReleaseItem[] }>('/releases').catch(() => ({ items: [] })),
    ]).then(([mediaItems, relPage]) => {
      if (!active) return;
      setRelatedMoments((mediaItems ?? []).slice(0, 3));
      setUpcomingReleases((relPage?.items ?? []).slice(0, 2));
    });
    return () => {
      active = false;
    };
  }, [transport]);

  // Restore ?post= deep link or saved sessionStorage position once posts arrive
  useEffect(() => {
    if (typeof window === 'undefined' || posts.length === 0 || restoredPositionRef.current) return;
    const queryPostId = new URLSearchParams(window.location.search).get('post');
    const savedPostId = window.sessionStorage.getItem(SESSION_POST_KEY);
    const targetId = queryPostId || savedPostId;
    restoredPositionRef.current = true;
    if (!targetId) return;
    const idx = posts.findIndex((p) => p.id === targetId);
    if (idx >= 0) {
      setFilter('all');
      setActiveSlide(idx);
      const el = feedRef.current;
      if (el) {
        window.requestAnimationFrame(() => {
          el.scrollTo({ top: idx * el.clientHeight, behavior: 'auto' });
        });
      }
    }
  }, [posts]);

  const filtered = useMemo(() => {
    if (filter === 'all') return posts;
    if (filter === 'reel') return posts.filter((p) => p.kind === 'reel');
    if (filter === 'saved') return posts.filter((p) => Boolean(p.saved));
    return posts.filter((p) => p.kind === 'photo' || p.kind === 'carousel');
  }, [filter, posts]);

  const activePost = filtered[Math.min(activeSlide, Math.max(0, filtered.length - 1))] ?? null;
  const savedPosts = useMemo(() => posts.filter((p) => Boolean(p.saved)), [posts]);

  useEffect(() => {
    if (typeof window !== 'undefined' && activePost?.id) {
      window.sessionStorage.setItem(SESSION_POST_KEY, activePost.id);
    }
  }, [activePost?.id]);

  const jumpToSlide = (targetIndex: number) => {
    const el = feedRef.current;
    if (!el || filtered.length === 0) return;
    const clamped = Math.max(0, Math.min(filtered.length - 1, targetIndex));
    setActiveSlide(clamped);
    el.scrollTo({ top: clamped * el.clientHeight, behavior: 'smooth' });
  };

  const scrollByStep = (delta: number) => {
    jumpToSlide(activeSlide + delta);
  };

  const sendQuickReply = (e: FormEvent) => {
    e.preventDefault();
    const text = quickNote.trim();
    if (!text || !activePost) return;
    const prompt = `About "${activePost.title}": ${text}`;
    trackEvent('discover_chat_clicked', { post_id: activePost.id, kind: activePost.kind });
    router.push(`/chat?prompt=${encodeURIComponent(prompt)}`);
  };

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const tag = (e.target as HTMLElement | null)?.tagName;
      if (tag === 'INPUT' || tag === 'TEXTAREA') return;
      if (e.key === 'ArrowDown') {
        e.preventDefault();
        scrollByStep(1);
      } else if (e.key === 'ArrowUp') {
        e.preventDefault();
        scrollByStep(-1);
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeSlide, filtered.length]);

  const handleLike = async (post: DiscoverFeedPost) => {
    if (!authenticated) {
      setAuthNotice('Sign in to like Discover posts and sync across devices.');
      return;
    }
    if (pendingLikes[post.id]) return;
    setAuthNotice(null);
    const nextLiked = !Boolean(post.liked);
    const optimisticLikes = Math.max(0, post.likes + (nextLiked ? 1 : -1));

    setPendingLikes((prev) => ({ ...prev, [post.id]: true }));
    setPosts((prev) =>
      prev.map((p) => (p.id === post.id ? { ...p, liked: nextLiked, likes: optimisticLikes } : p))
    );
    if (nextLiked) {
      trackEvent('discover_post_liked', { post_id: post.id });
    }

    try {
      const res = await transport.request<{ id: string; liked: boolean; saved: boolean; likes: number }>(
        `/discover/feed/${encodeURIComponent(post.id)}/like`,
        { method: nextLiked ? 'PUT' : 'DELETE' }
      );
      setPosts((prev) =>
        prev.map((p) =>
          p.id === post.id ? { ...p, liked: res.liked, saved: res.saved, likes: res.likes } : p
        )
      );
    } catch {
      setPosts((prev) =>
        prev.map((p) => (p.id === post.id ? { ...p, liked: post.liked, likes: post.likes } : p))
      );
    } finally {
      setPendingLikes((prev) => ({ ...prev, [post.id]: false }));
    }
  };

  const handleSave = async (post: DiscoverFeedPost) => {
    if (!authenticated) {
      setAuthNotice('Sign in to save Discover looks to your collection.');
      return;
    }
    if (pendingSaves[post.id]) return;
    setAuthNotice(null);
    const nextSaved = !Boolean(post.saved);

    setPendingSaves((prev) => ({ ...prev, [post.id]: true }));
    setPosts((prev) => prev.map((p) => (p.id === post.id ? { ...p, saved: nextSaved } : p)));

    try {
      const res = await transport.request<{ id: string; liked: boolean; saved: boolean; likes: number }>(
        `/discover/feed/${encodeURIComponent(post.id)}/save`,
        { method: nextSaved ? 'PUT' : 'DELETE' }
      );
      setPosts((prev) =>
        prev.map((p) =>
          p.id === post.id ? { ...p, liked: res.liked, saved: res.saved, likes: res.likes } : p
        )
      );
    } catch {
      setPosts((prev) => prev.map((p) => (p.id === post.id ? { ...p, saved: post.saved } : p)));
    } finally {
      setPendingSaves((prev) => ({ ...prev, [post.id]: false }));
    }
  };

  const handleFilterChange = (key: 'all' | 'reel' | 'photo' | 'saved') => {
    if (key === 'saved' && !authenticated) {
      setAuthNotice('Sign in to view your saved Discover looks.');
      return;
    }
    setAuthNotice(null);
    setFilter(key);
    setActiveSlide(0);
    if (feedRef.current) feedRef.current.scrollTo({ top: 0, behavior: 'auto' });
  };

  return (
    <div className="space-y-3 pb-4 md:pb-0">
      {/* Top Centered Pill Filter: All | Reels | Photos | Saved */}
      <div className="flex flex-wrap items-center justify-center gap-3">
        <div
          role="tablist"
          aria-label="Discover filter"
          className="inline-flex items-center gap-1 rounded-full border border-[var(--color-border)] bg-[var(--color-surface)] p-1 shadow-sm"
        >
          {([
            ['all', 'All'],
            ['reel', 'Reels'],
            ['photo', 'Photos'],
            ['saved', `Saved${savedPosts.length ? ` (${savedPosts.length})` : ''}`],
          ] as const).map(([key, label]) => (
            <button
              key={key}
              type="button"
              role="tab"
              aria-selected={filter === key}
              onClick={() => handleFilterChange(key)}
              className={`rounded-full px-4 py-1.5 text-xs font-medium transition ${
                filter === key
                  ? 'bg-[var(--color-accent)] text-[var(--color-accent-ink)] shadow'
                  : 'text-[var(--color-text-muted)] hover:text-[var(--color-text)]'
              }`}
            >
              {label}
            </button>
          ))}
        </div>
        {filtered.length > 0 && (
          <span className="hidden rounded-full border border-[var(--color-border)] bg-[var(--color-surface)] px-3 py-1 text-[11px] font-medium text-[var(--color-text-muted)] md:inline-flex">
            {Math.min(activeSlide + 1, filtered.length)} / {filtered.length}
          </span>
        )}
      </div>

      {authNotice && (
        <div className="mx-auto flex max-w-md items-center justify-between gap-3 rounded-2xl border border-[var(--color-border)] bg-[var(--color-surface)] px-4 py-2.5 text-xs text-[var(--color-text)] shadow-sm">
          <span>{authNotice}</span>
          <Link
            href="/sign-in?next=/discover"
            className="shrink-0 rounded-full bg-[var(--color-accent)] px-3 py-1 font-semibold text-[var(--color-accent-ink)]"
          >
            Sign in
          </Link>
        </div>
      )}

      {/* Adaptive Discover Layout: Mobile single-card snap | Tablet 2-col | Desktop 3-col */}
      <div className="mx-auto grid w-full max-w-[1220px] grid-cols-1 items-start gap-5 md:grid-cols-[minmax(0,460px)_290px] md:justify-center lg:grid-cols-[270px_minmax(0,460px)_310px]">
        {/* Left Lookbook Queue Rail (Desktop only) */}
        <aside className="hidden h-[calc(100dvh-12rem)] min-h-[500px] max-h-[760px] flex-col rounded-[24px] border border-[var(--color-border)] bg-[var(--color-surface)] p-3.5 shadow-sm lg:flex">
          <div className="mb-3 flex items-center justify-between px-1">
            <span className="text-xs font-semibold tracking-wide text-[var(--color-text)]">Up Next · Lookbook</span>
            <span className="rounded-full bg-[var(--color-surface-elevated)] px-2 py-0.5 text-[10px] text-[var(--color-text-muted)]">
              {filtered.length} looks
            </span>
          </div>
          <div className="scrollbar flex-1 space-y-2 overflow-y-auto pr-1">
            {filtered.map((item, idx) => {
              const thumb = item.poster_url || item.media_urls[0] || '/shanaya-portrait.jpg';
              const isVideoThumb = !item.poster_url && (item.kind === 'reel' || /\.(mp4|webm|mov)$/i.test(thumb));
              const isSelected = idx === activeSlide;
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => jumpToSlide(idx)}
                  className={`flex w-full items-center gap-2.5 rounded-2xl border p-2 text-left transition ${
                    isSelected
                      ? 'border-[var(--color-accent)] bg-[var(--color-surface-elevated)] shadow-sm'
                      : 'border-[var(--color-border)] bg-transparent hover:bg-[var(--color-surface-elevated)]/60'
                  }`}
                >
                  <div className="relative h-14 w-11 shrink-0 overflow-hidden rounded-lg border border-[var(--color-border)] bg-black">
                    {isVideoThumb ? (
                      <video src={thumb} muted playsInline preload="metadata" className="h-full w-full object-cover" />
                    ) : (
                      <img src={thumb} alt={item.alt_text || item.title} className="h-full w-full object-cover" />
                    )}
                  </div>
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-xs font-medium text-[var(--color-text)]">{item.title}</p>
                    <p className="mt-0.5 truncate text-[10px] text-[var(--color-text-muted)]">
                      {item.kind === 'reel' ? 'Reel' : item.kind === 'carousel' ? 'Carousel' : 'Photo'} · {item.likes} likes
                    </p>
                  </div>
                </button>
              );
            })}
          </div>
        </aside>

        {/* Center Portrait Media Feed + Desktop Up/Down Controls */}
        <div className="relative mx-auto flex w-full max-w-[490px] items-center justify-center gap-3">
          <div
            ref={feedRef}
            onScroll={(e) => {
              const el = e.currentTarget;
              if (el.clientHeight > 0) {
                setActiveSlide(Math.round(el.scrollTop / el.clientHeight));
              }
            }}
            className="scrollbar touch-pan-y h-[calc(100dvh-13.5rem)] min-h-[440px] max-h-[760px] w-full max-w-[430px] snap-y snap-mandatory space-y-4 overflow-y-auto rounded-[24px] pr-0.5 md:h-[calc(100dvh-12rem)]"
          >
            {loading ? (
              <div className="flex h-full flex-col items-center justify-center gap-3 rounded-[24px] border border-[var(--color-border)] bg-[var(--color-surface)] p-8 text-center">
                <RefreshCw size={22} className="animate-spin text-[var(--color-accent)]" />
                <p className="text-xs text-[var(--color-text-muted)]">Loading Discover feed…</p>
              </div>
            ) : loadError ? (
              <div className="flex h-full flex-col items-center justify-center gap-3 rounded-[24px] border border-[var(--color-border)] bg-[var(--color-surface)] p-8 text-center">
                <p className="text-sm font-medium text-[var(--color-text)]">{loadError}</p>
                <button
                  type="button"
                  onClick={() => void fetchFeed()}
                  className="inline-flex items-center gap-1.5 rounded-full bg-[var(--color-accent)] px-4 py-2 text-xs font-semibold text-[var(--color-accent-ink)]"
                >
                  <RefreshCw size={13} />
                  <span>Retry</span>
                </button>
              </div>
            ) : filtered.length > 0 ? (
              filtered.map((post, idx) => (
                <DiscoverCard
                  key={post.id}
                  post={post}
                  isActive={idx === activeSlide}
                  isAdjacent={Math.abs(idx - activeSlide) <= 1}
                  muted={muted}
                  onToggleMute={() => setMuted((m) => !m)}
                  onLike={() => void handleLike(post)}
                  onSave={() => void handleSave(post)}
                  pendingLike={Boolean(pendingLikes[post.id])}
                  pendingSave={Boolean(pendingSaves[post.id])}
                />
              ))
            ) : (
              <div className="flex h-full flex-col items-center justify-center rounded-[24px] border border-[var(--color-border)] bg-[var(--color-surface)] p-8 text-center">
                <p className="text-sm text-[var(--color-text-muted)]">
                  {filter === 'saved'
                    ? 'No saved reels or photos yet. Tap Save on any look.'
                    : `No ${filter === 'reel' ? 'Reels' : filter === 'photo' ? 'Photos' : 'Discover posts'} available yet.`}
                </p>
                {filter !== 'all' && (
                  <button
                    type="button"
                    onClick={() => handleFilterChange('all')}
                    className="mt-3 text-xs font-medium text-[var(--color-accent)] underline"
                  >
                    Show all posts
                  </button>
                )}
              </div>
            )}
          </div>

          {filtered.length > 1 && (
            <div className="hidden flex-col gap-2 md:flex">
              <button
                type="button"
                aria-label="Previous post"
                disabled={activeSlide <= 0}
                onClick={() => scrollByStep(-1)}
                className="grid h-10 w-10 place-items-center rounded-full border border-[var(--color-border)] bg-[var(--color-surface)] text-[var(--color-text)] shadow-sm transition hover:border-[var(--color-accent)] disabled:opacity-30"
              >
                <ChevronUp size={18} />
              </button>
              <button
                type="button"
                aria-label="Next post"
                disabled={activeSlide >= filtered.length - 1}
                onClick={() => scrollByStep(1)}
                className="grid h-10 w-10 place-items-center rounded-full border border-[var(--color-border)] bg-[var(--color-surface)] text-[var(--color-text)] shadow-sm transition hover:border-[var(--color-accent)] disabled:opacity-30"
              >
                <ChevronDown size={18} />
              </button>
            </div>
          )}
        </div>

        {/* Right Companion Context, Quick Reply, Related Moments & Releases Rail (Tablet & Desktop) */}
        <aside className="hidden h-[calc(100dvh-12rem)] min-h-[500px] max-h-[760px] flex-col justify-between gap-4 overflow-y-auto scrollbar rounded-[24px] border border-[var(--color-border)] bg-[var(--color-surface)] p-4 shadow-sm md:flex">
          {activePost ? (
            <div className="space-y-3.5">
              <div className="flex items-center justify-between gap-2">
                <div className="flex min-w-0 items-center gap-2.5">
                  <img
                    src="/shanaya-portrait.jpg"
                    alt="Shanaya Mehra"
                    className="h-9 w-9 rounded-full object-cover ring-2 ring-[var(--color-accent)]/40"
                  />
                  <div className="min-w-0">
                    <p className="truncate text-xs font-semibold text-[var(--color-text)]">Shanaya Mehra</p>
                    <p className="truncate text-[10px] text-[var(--color-text-muted)]">AI Companion · Visual Journal</p>
                  </div>
                </div>
                <Link
                  href={`/chat?prompt=${encodeURIComponent(activePost.chat_prompt || `Tell me about "${activePost.title}"`)}`}
                  className="inline-flex shrink-0 items-center gap-1 rounded-full bg-[var(--color-accent)] px-2.5 py-1 text-[11px] font-semibold text-[var(--color-accent-ink)] transition hover:brightness-110"
                >
                  <span>Chat</span>
                  <ArrowUpRight size={12} />
                </Link>
              </div>

              <div className="space-y-1.5 border-t border-[var(--color-border)] pt-3">
                <div className="flex items-center justify-between gap-2">
                  <h3 className="font-serif text-lg leading-snug text-[var(--color-text)]">{activePost.title}</h3>
                  <span className="shrink-0 rounded-full border border-[var(--color-border)] bg-[var(--color-surface-elevated)] px-2 py-0.5 text-[10px] text-[var(--color-accent)]">
                    {activePost.likes} ♥
                  </span>
                </div>
                <p className="text-xs leading-relaxed text-[var(--color-text-muted)]">{activePost.caption}</p>
                <p className="flex items-center gap-1.5 pt-1 text-[11px] text-[var(--color-text-muted)]">
                  <Music2 size={12} />
                  <span className="truncate">{activePost.audio_label || 'Original audio · Shanaya Mehra'}</span>
                </p>
              </div>

              {/* Quick Reply to This Look */}
              <form onSubmit={sendQuickReply} className="space-y-2 border-t border-[var(--color-border)] pt-3">
                <label className="block text-[11px] font-medium text-[var(--color-text-muted)]">
                  Message Shanaya about this look
                </label>
                <div className="flex items-center gap-1.5 rounded-xl border border-[var(--color-border)] bg-[var(--color-surface-elevated)] px-2.5 py-1.5 focus-within:border-[var(--color-accent)]">
                  <input
                    value={quickNote}
                    onChange={(e) => setQuickNote(e.target.value)}
                    placeholder="Say something sweet…"
                    className="min-w-0 flex-1 bg-transparent text-xs text-[var(--color-text)] outline-none placeholder:text-[var(--color-text-muted)]/60"
                  />
                  <button
                    type="submit"
                    disabled={!quickNote.trim()}
                    aria-label="Send message to Shanaya"
                    className="grid h-7 w-7 shrink-0 place-items-center rounded-lg bg-[var(--color-accent)] text-[var(--color-accent-ink)] transition hover:brightness-110 disabled:opacity-35"
                  >
                    <Send size={12} />
                  </button>
                </div>
              </form>

              {/* Related Moments */}
              {relatedMoments.length > 0 && (
                <div className="space-y-2 border-t border-[var(--color-border)] pt-3">
                  <div className="flex items-center justify-between">
                    <span className="text-[11px] font-semibold uppercase tracking-wider text-[var(--color-text-muted)]">
                      Related Moments
                    </span>
                    <Link href="/moments" className="text-[11px] text-[var(--color-accent)] hover:underline">
                      View all
                    </Link>
                  </div>
                  <div className="grid grid-cols-3 gap-2">
                    {relatedMoments.map((m) => (
                      <Link
                        key={m.id}
                        href="/moments"
                        className="group relative aspect-[3/4] overflow-hidden rounded-xl border border-[var(--color-border)] bg-black"
                      >
                        <img
                          src={m.image_url}
                          alt={m.title}
                          className="h-full w-full object-cover transition duration-300 group-hover:scale-105"
                        />
                        <div className="absolute inset-x-0 bottom-0 bg-gradient-to-t from-black/80 to-transparent p-1.5">
                          <p className="truncate text-[10px] font-medium text-white">{m.title}</p>
                        </div>
                      </Link>
                    ))}
                  </div>
                </div>
              )}

              {/* Upcoming Releases */}
              {upcomingReleases.length > 0 && (
                <div className="space-y-2 border-t border-[var(--color-border)] pt-3">
                  <div className="flex items-center justify-between">
                    <span className="text-[11px] font-semibold uppercase tracking-wider text-[var(--color-text-muted)]">
                      Coming Soon
                    </span>
                    <Link href="/moments" className="text-[11px] text-[var(--color-accent)] hover:underline">
                      Moments
                    </Link>
                  </div>
                  {upcomingReleases.map((rel) => (
                    <Link
                      key={rel.id}
                      href="/moments"
                      className="flex items-center justify-between gap-2 rounded-xl border border-[var(--color-border)] bg-[var(--color-surface-elevated)] px-2.5 py-2 text-xs transition hover:border-[var(--color-accent)]"
                    >
                      <div className="min-w-0">
                        <p className="truncate font-medium text-[var(--color-text)]">{rel.title}</p>
                        <p className="text-[10px] text-[var(--color-text-muted)]">{rel.kind} · {rel.required_plan}</p>
                      </div>
                      <Calendar size={13} className="shrink-0 text-[var(--color-accent)]" />
                    </Link>
                  ))}
                </div>
              )}
            </div>
          ) : (
            <div className="text-xs text-[var(--color-text-muted)]">Select a Discover post to view details.</div>
          )}

          {/* Saved Vault Summary */}
          <div className="space-y-2 border-t border-[var(--color-border)] pt-3">
            <div className="flex items-center justify-between text-xs">
              <span className="font-medium text-[var(--color-text)]">Saved Looks</span>
              <span className="rounded-full bg-[var(--color-surface-elevated)] px-2 py-0.5 text-[10px] text-[var(--color-accent)]">
                {savedPosts.length} saved
              </span>
            </div>
            {savedPosts.length > 0 ? (
              <div className="grid grid-cols-3 gap-1.5">
                {savedPosts.slice(0, 3).map((sp) => (
                  <button
                    key={sp.id}
                    type="button"
                    onClick={() => handleFilterChange('saved')}
                    className="aspect-[3/4] overflow-hidden rounded-lg border border-[var(--color-border)] bg-black"
                  >
                    <img
                      src={sp.poster_url || sp.media_urls[0] || '/shanaya-portrait.jpg'}
                      alt={sp.alt_text || sp.title}
                      className="h-full w-full object-cover"
                    />
                  </button>
                ))}
              </div>
            ) : (
              <p className="text-[11px] leading-relaxed text-[var(--color-text-muted)]">
                Tap Bookmark on any look to save it here across sessions.
              </p>
            )}
          </div>
        </aside>
      </div>
    </div>
  );
}
