'use client';

import { FormEvent, TouchEvent, useCallback, useEffect, useMemo, useRef, useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import {
  ArrowUpRight,
  Bookmark,
  Calendar,
  Check,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  ChevronUp,
  Copy,
  Heart,
  ImageOff,
  MessageCircle,
  RefreshCw,
  Send,
  Share2,
  Sparkles,
  Volume2,
  VolumeX,
} from 'lucide-react';
import { useAuth } from '../../lib/auth-context';
import { trackEvent } from '../../lib/analytics';
import { Modal } from './Modal';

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

const DISCOVER_CTA_POOL = [
  'Compliment me',
  'Whisper to me',
  'Flirt with me',
  'Tease me',
  'Text me now',
  'Come say hi',
  'Reply to me',
  'Tell me more',
  'Talk to me',
  'Make me blush',
  'Stay with me',
  'Write to me',
  'Pull me close',
  'Chat with me',
  'Catch my mood',
  'Tell me yours',
  'Be mine tonight',
  'Date me here',
] as const;

function resolveDailyCtaLabel(postId: string): string {
  const istDay = new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Kolkata' }).format(new Date());
  const seed = `${istDay}:${postId}`;
  let hash = 0;
  for (let i = 0; i < seed.length; i += 1) {
    hash = (hash * 31 + seed.charCodeAt(i)) >>> 0;
  }
  return DISCOVER_CTA_POOL[hash % DISCOVER_CTA_POOL.length];
}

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
  const [captionOverflow, setCaptionOverflow] = useState(false);
  const [heartBurst, setHeartBurst] = useState(false);
  const [copied, setCopied] = useState(false);
  const [shareOpen, setShareOpen] = useState(false);
  const [mediaFailed, setMediaFailed] = useState(false);
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const captionRef = useRef<HTMLParagraphElement | null>(null);
  const touchStartX = useRef<number | null>(null);
  const touchStartY = useRef<number | null>(null);

  const urls = post.media_urls.length ? post.media_urls : ['/shanaya-portrait.jpg'];
  const currentUrl = urls[slide % urls.length];

  useEffect(() => {
    setMediaFailed(false);
  }, [currentUrl]);

  useEffect(() => {
    const checkOverflow = () => {
      const el = captionRef.current;
      if (!el || captionExpanded) return;
      setCaptionOverflow(el.scrollHeight > el.clientHeight + 1);
    };
    checkOverflow();
    window.addEventListener('resize', checkOverflow);
    return () => window.removeEventListener('resize', checkOverflow);
  }, [post.caption, captionExpanded]);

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

  const shareUrl =
    typeof window !== 'undefined'
      ? `${window.location.origin}/discover/${encodeURIComponent(post.id)}`
      : `/discover/${encodeURIComponent(post.id)}`;
  const shareText = `${post.title} — Shanaya ✨`;

  const handleCopyShareLink = async () => {
    if (typeof navigator !== 'undefined' && navigator.clipboard && shareUrl) {
      try {
        await navigator.clipboard.writeText(shareUrl);
        setCopied(true);
        trackEvent('discover_post_shared', { post_id: post.id, kind: post.kind, channel: 'copy' });
        window.setTimeout(() => setCopied(false), 1800);
      } catch {}
    }
  };

  const handleNativeShare = async () => {
    if (typeof navigator !== 'undefined' && typeof navigator.share === 'function') {
      try {
        await navigator.share({
          title: `${post.title} — Shanaya`,
          text: shareText,
          url: shareUrl,
        });
        trackEvent('discover_post_shared', { post_id: post.id, kind: post.kind, channel: 'native' });
        setShareOpen(false);
      } catch {}
    }
  };

  const handleShare = () => {
    trackEvent('discover_post_shared', { post_id: post.id, kind: post.kind, channel: 'open_sheet' });
    setShareOpen(true);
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
      className="relative flex h-full w-full snap-start flex-col overflow-hidden rounded-[24px] border border-[var(--border)] bg-[var(--surface)] shadow-2xl select-none"
    >
      <div className="relative min-h-0 flex-1 overflow-hidden bg-black">
      {mediaFailed ? (
        <div className="flex h-full w-full flex-col items-center justify-center gap-2 bg-[var(--surface)] p-6 text-center">
          <ImageOff size={28} className="text-[var(--muted)]" />
          <p className="text-sm font-medium text-[var(--text)]">Media unavailable</p>
          <p className="text-xs text-[var(--muted)]">This item could not be loaded right now.</p>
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
          <div className="h-full w-full bg-[var(--surface)]" />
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
            className="animate-ping text-[var(--accent)] drop-shadow-[0_0_24px_rgba(199,125,150,0.85)]"
            fill="currentColor"
          />
        </div>
      )}

      {post.audio_url && isAdjacent && <audio ref={audioRef} src={post.audio_url} loop muted={muted} />}

      {/* Subtle top-only gradient for pill legibility */}
      <div className="pointer-events-none absolute inset-x-0 top-0 h-20 bg-gradient-to-b from-black/45 to-transparent" />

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
            className="absolute right-2.5 top-1/2 -translate-y-1/2 rounded-full bg-black/55 p-1.5 text-white backdrop-blur transition hover:bg-black/80"
          >
            <ChevronRight size={18} />
          </button>
        </>
      )}
      </div>

      {/* Unobstructed Horizontal Action Bar + Caption Below Media */}
      <div className="shrink-0 space-y-2 border-t border-[var(--border)] bg-[var(--surface)] px-3 py-2.5 text-[var(--text)] sm:px-3.5 sm:py-3">
        <div className="flex items-center justify-between gap-1.5">
          <div className="flex min-w-0 items-center gap-0.5 sm:gap-2">
            <button
              type="button"
              onClick={onLike}
              disabled={pendingLike}
              aria-pressed={Boolean(post.liked)}
              aria-label={post.liked ? 'Unlike post' : 'Like post'}
              className={`inline-flex min-h-[38px] items-center gap-1 rounded-full px-1.5 py-1 text-xs font-medium transition disabled:opacity-60 sm:px-2 ${
                post.liked ? 'text-rose-500' : 'text-[var(--text)] hover:text-[var(--accent)]'
              }`}
            >
              <Heart size={19} fill={post.liked ? 'currentColor' : 'none'} />
              {post.likes > 0 && <span>{post.likes}</span>}
            </button>

            <button
              type="button"
              onClick={onSave}
              disabled={pendingSave}
              aria-pressed={Boolean(post.saved)}
              aria-label={post.saved ? 'Remove from saved' : 'Save post'}
              className={`inline-flex min-h-[38px] items-center gap-1 rounded-full px-1.5 py-1 text-xs font-medium transition disabled:opacity-60 sm:px-2 ${
                post.saved ? 'text-amber-500' : 'text-[var(--text)] hover:text-[var(--accent)]'
              }`}
            >
              <Bookmark size={19} fill={post.saved ? 'currentColor' : 'none'} />
              <span>{post.saved ? 'Saved' : 'Save'}</span>
            </button>

            <button
              type="button"
              onClick={() => void handleShare()}
              aria-label="Share post"
              className="inline-flex min-h-[38px] items-center gap-1 rounded-full px-1.5 py-1 text-xs font-medium text-[var(--text)] transition hover:text-[var(--accent)] sm:px-2"
            >
              <Share2 size={17} />
              <span>{copied ? 'Copied' : 'Share'}</span>
            </button>
          </div>

          <Link
            href={chatHref}
            className="inline-flex min-h-[36px] shrink-0 items-center gap-1.5 whitespace-nowrap rounded-full bg-[var(--accent)] px-3.5 py-1.5 text-xs font-semibold text-[var(--accent-ink)] shadow-sm transition hover:brightness-110"
          >
            <MessageCircle size={13} />
            <span>{resolveDailyCtaLabel(post.id)}</span>
          </Link>
        </div>

        <div className="flex min-w-0 items-center gap-2.5">
          <img
            src="/shanaya-portrait.jpg"
            alt="Shanaya Mehra"
            className="h-9 w-9 shrink-0 rounded-full object-cover object-top ring-1 ring-[var(--accent)]/40"
          />
          <span className="truncate text-sm font-semibold text-[var(--text)]">{post.title}</span>
        </div>

        {post.caption && (
          <div>
            <p
              ref={captionRef}
              className={`${captionExpanded ? '' : 'line-clamp-2'} text-xs sm:text-sm leading-relaxed text-[var(--muted)]`}
            >
              {post.caption}
            </p>
            {(captionOverflow || captionExpanded) && (
              <button
                type="button"
                onClick={() => setCaptionExpanded((v) => !v)}
                className="mt-0.5 text-xs font-medium text-[var(--accent)]"
              >
                {captionExpanded ? 'Show less' : 'more'}
              </button>
            )}
          </div>
        )}
      </div>

      <Modal open={shareOpen} title="Share this look" onClose={() => setShareOpen(false)} className="max-w-sm p-5">
        <div className="space-y-4 pt-2">
          <div className="flex items-center gap-3">
            <img
              src={currentUrl}
              alt={post.title}
              className="h-12 w-12 shrink-0 rounded-xl border border-[var(--border)] object-cover object-top"
            />
            <div className="min-w-0">
              <p className="truncate font-serif text-lg font-semibold text-[var(--text)]">{post.title}</p>
              <p className="truncate text-xs text-[var(--muted)]">Share with friends</p>
            </div>
          </div>

          <div className="flex items-center gap-2 rounded-xl border border-[var(--border)] bg-[var(--raised)]/60 px-3 py-2">
            <span className="min-w-0 flex-1 truncate text-xs text-[var(--text)]">{shareUrl}</span>
            <button
              type="button"
              onClick={() => void handleCopyShareLink()}
              className="inline-flex shrink-0 items-center gap-1 rounded-full bg-[var(--accent)] px-3 py-1.5 text-xs font-semibold text-[var(--accent-ink)]"
            >
              {copied ? <Check size={13} /> : <Copy size={13} />}
              <span>{copied ? 'Copied' : 'Copy'}</span>
            </button>
          </div>

          <div className="grid grid-cols-2 gap-2 text-xs font-medium">
            <a
              href={`https://wa.me/?text=${encodeURIComponent(`${shareText} ${shareUrl}`)}`}
              target="_blank"
              rel="noopener noreferrer"
              onClick={() => trackEvent('discover_post_shared', { post_id: post.id, kind: post.kind, channel: 'whatsapp' })}
              className="flex min-h-[42px] items-center justify-center gap-2 rounded-xl border border-[var(--border)] bg-[var(--surface)] px-3 py-2 text-[var(--text)] transition hover:border-[var(--accent)]"
            >
              <span>WhatsApp</span>
            </a>
            <a
              href={`https://t.me/share/url?url=${encodeURIComponent(shareUrl)}&text=${encodeURIComponent(shareText)}`}
              target="_blank"
              rel="noopener noreferrer"
              onClick={() => trackEvent('discover_post_shared', { post_id: post.id, kind: post.kind, channel: 'telegram' })}
              className="flex min-h-[42px] items-center justify-center gap-2 rounded-xl border border-[var(--border)] bg-[var(--surface)] px-3 py-2 text-[var(--text)] transition hover:border-[var(--accent)]"
            >
              <span>Telegram</span>
            </a>
            <a
              href={`https://twitter.com/intent/tweet?text=${encodeURIComponent(shareText)}&url=${encodeURIComponent(shareUrl)}`}
              target="_blank"
              rel="noopener noreferrer"
              onClick={() => trackEvent('discover_post_shared', { post_id: post.id, kind: post.kind, channel: 'x' })}
              className="flex min-h-[42px] items-center justify-center gap-2 rounded-xl border border-[var(--border)] bg-[var(--surface)] px-3 py-2 text-[var(--text)] transition hover:border-[var(--accent)]"
            >
              <span>X / Twitter</span>
            </a>
            {typeof navigator !== 'undefined' && typeof navigator.share === 'function' && (
              <button
                type="button"
                onClick={() => void handleNativeShare()}
                className="flex min-h-[42px] items-center justify-center gap-2 rounded-xl border border-[var(--border)] bg-[var(--surface)] px-3 py-2 text-[var(--text)] transition hover:border-[var(--accent)]"
              >
                <Share2 size={14} />
                <span>More apps</span>
              </button>
            )}
          </div>
        </div>
      </Modal>
    </article>
  );
}

export function DiscoverReelsFeed({
  authenticated: authenticatedProp,
  initialPostId,
  initialPosts,
}: {
  authenticated?: boolean;
  initialPostId?: string;
  initialPosts?: DiscoverFeedPost[];
}) {
  const router = useRouter();
  const { user, transport } = useAuth();
  const authenticated = authenticatedProp ?? Boolean(user);

  const [posts, setPosts] = useState<DiscoverFeedPost[]>(initialPosts ?? []);
  const [relatedMoments, setRelatedMoments] = useState<RelatedMomentItem[]>([]);
  const [upcomingReleases, setUpcomingReleases] = useState<UpcomingReleaseItem[]>([]);
  const [loading, setLoading] = useState(!initialPosts || initialPosts.length === 0);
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
  const loopResetTimerRef = useRef<number | null>(null);

  const fetchFeed = useCallback(async () => {
    setLoadError(null);
    try {
      const data = await transport.request<{ items: DiscoverFeedPost[] }>('/discover/feed?limit=100');
      const items = data.items ?? [];
      if (initialPostId && items.length > 0) {
        const target = items.find((p) => p.id === initialPostId);
        setPosts(target ? [target, ...items.filter((p) => p.id !== initialPostId)] : items);
      } else {
        setPosts(items);
      }
    } catch {
      if (!initialPosts || initialPosts.length === 0) {
        setLoadError('Unable to load Discover feed right now.');
      }
    } finally {
      setLoading(false);
    }
  }, [transport, initialPostId, initialPosts]);

  useEffect(() => {
    void fetchFeed();
  }, [fetchFeed, user?.id]);

  useEffect(() => {
    if (!authNotice) return;
    const timer = window.setTimeout(() => setAuthNotice(null), 4000);
    return () => window.clearTimeout(timer);
  }, [authNotice]);

  useEffect(() => {
    let active = true;
    Promise.all([
      transport.request<RelatedMomentItem[]>('/media/public').catch(() => []),
      transport.request<{ items: UpcomingReleaseItem[] }>('/releases?upcoming_only=true').catch(() => ({ items: [] })),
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
    const targetId = initialPostId || queryPostId || savedPostId;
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
  }, [posts, initialPostId]);

  const hasReels = useMemo(() => posts.some((p) => p.kind === 'reel'), [posts]);

  const filtered = useMemo(() => {
    if (filter === 'all') return posts;
    if (filter === 'reel') return hasReels ? posts.filter((p) => p.kind === 'reel') : posts;
    if (filter === 'saved') return posts.filter((p) => Boolean(p.saved));
    return posts.filter((p) => p.kind === 'photo' || p.kind === 'carousel');
  }, [filter, hasReels, posts]);

  const activePost = filtered[Math.min(activeSlide, Math.max(0, filtered.length - 1))] ?? null;
  const savedPosts = useMemo(() => posts.filter((p) => Boolean(p.saved)), [posts]);

  useEffect(() => {
    if (typeof window !== 'undefined' && activePost?.id) {
      window.sessionStorage.setItem(SESSION_POST_KEY, activePost.id);
    }
  }, [activePost?.id]);

  const canLoop = filtered.length > 1;

  const jumpToSlide = (targetIndex: number) => {
    const el = feedRef.current;
    if (!el || filtered.length === 0) return;
    if (canLoop && targetIndex >= filtered.length) {
      // Scroll smoothly onto the cloned head slide; onScroll will silently reset scrollTop to 0
      setActiveSlide(0);
      el.scrollTo({ top: filtered.length * el.clientHeight, behavior: 'smooth' });
      return;
    }
    if (canLoop && targetIndex < 0) {
      const last = filtered.length - 1;
      setActiveSlide(last);
      el.scrollTo({ top: last * el.clientHeight, behavior: 'smooth' });
      return;
    }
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
      setAuthNotice('Please sign in to like this post.');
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
      setAuthNotice('Please sign in to save this post.');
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
          className="inline-flex items-center gap-1 rounded-full border border-[var(--border)] bg-[var(--surface)] p-1 shadow-sm"
        >
          {([
            ['all', 'All'],
            ...(hasReels ? ([['reel', 'Reels']] as const) : []),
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
                  ? 'bg-[var(--accent)] text-[var(--accent-ink)] shadow'
                  : 'text-[var(--muted)] hover:text-[var(--text)]'
              }`}
            >
              {label}
            </button>
          ))}
        </div>
      </div>

      {authNotice && (
        <div className="mx-auto flex max-w-md items-center justify-between gap-3 rounded-2xl border border-[var(--border)] bg-[var(--surface)] px-4 py-2.5 text-xs text-[var(--text)] shadow-sm">
          <span>{authNotice}</span>
          <Link
            href="/sign-in?next=/discover"
            className="shrink-0 rounded-full bg-[var(--accent)] px-3 py-1 font-semibold text-[var(--accent-ink)]"
          >
            Sign in
          </Link>
        </div>
      )}

      {/* Centered Portrait Media Feed */}
      <div className="flex w-full justify-center">

        {/* Center Portrait Media Feed + Desktop Up/Down Controls */}
        <div className="relative mx-auto flex w-full max-w-[490px] items-center justify-center gap-3">
          <div
            ref={feedRef}
            onScroll={(e) => {
              const el = e.currentTarget;
              if (el.clientHeight > 0) {
                const rawSlide = Math.round(el.scrollTop / el.clientHeight);
                const normalized =
                  canLoop && rawSlide >= filtered.length
                    ? 0
                    : Math.max(0, Math.min(Math.max(0, filtered.length - 1), rawSlide));
                setActiveSlide(normalized);
                if (loopResetTimerRef.current !== null) {
                  window.clearTimeout(loopResetTimerRef.current);
                  loopResetTimerRef.current = null;
                }
                if (canLoop && rawSlide >= filtered.length) {
                  loopResetTimerRef.current = window.setTimeout(() => {
                    const current = feedRef.current;
                    if (!current || current.clientHeight <= 0) return;
                    if (Math.round(current.scrollTop / current.clientHeight) >= filtered.length) {
                      current.scrollTo({ top: 0, behavior: 'instant' as ScrollBehavior });
                      setActiveSlide(0);
                    }
                  }, 180);
                }
              }
            }}
            className="no-scrollbar touch-pan-y h-[calc(100dvh-13.5rem)] min-h-[440px] max-h-[760px] w-full max-w-[430px] snap-y snap-mandatory space-y-4 overflow-y-auto rounded-[24px] md:h-[calc(100dvh-12rem)]"
          >
            {loading ? (
              <div className="flex h-full flex-col items-center justify-center gap-3 rounded-[24px] border border-[var(--border)] bg-[var(--surface)] p-8 text-center">
                <RefreshCw size={22} className="animate-spin text-[var(--accent)]" />
                <p className="text-xs text-[var(--muted)]">Loading Discover feed…</p>
              </div>
            ) : loadError ? (
              <div className="flex h-full flex-col items-center justify-center gap-3 rounded-[24px] border border-[var(--border)] bg-[var(--surface)] p-8 text-center">
                <p className="text-sm font-medium text-[var(--text)]">{loadError}</p>
                <button
                  type="button"
                  onClick={() => void fetchFeed()}
                  className="inline-flex items-center gap-1.5 rounded-full bg-[var(--accent)] px-4 py-2 text-xs font-semibold text-[var(--accent-ink)]"
                >
                  <RefreshCw size={13} />
                  <span>Retry</span>
                </button>
              </div>
            ) : filtered.length > 0 ? (
              <>
                {filtered.map((post, idx) => (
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
                ))}
                {canLoop && (
                  <DiscoverCard
                    key={`loop-head-${filtered[0].id}`}
                    post={filtered[0]}
                    isActive={activeSlide === 0}
                    isAdjacent={activeSlide === filtered.length - 1 || activeSlide === 0}
                    muted={muted}
                    onToggleMute={() => setMuted((m) => !m)}
                    onLike={() => void handleLike(filtered[0])}
                    onSave={() => void handleSave(filtered[0])}
                    pendingLike={Boolean(pendingLikes[filtered[0].id])}
                    pendingSave={Boolean(pendingSaves[filtered[0].id])}
                  />
                )}
              </>
            ) : (
              <div className="flex h-full flex-col items-center justify-center rounded-[24px] border border-[var(--border)] bg-[var(--surface)] p-8 text-center">
                <p className="text-sm text-[var(--muted)]">
                  {filter === 'saved'
                    ? 'No saved reels or photos yet. Tap Save on any look.'
                    : `No ${filter === 'reel' ? 'Reels' : filter === 'photo' ? 'Photos' : 'Discover posts'} available yet.`}
                </p>
                {filter !== 'all' && (
                  <button
                    type="button"
                    onClick={() => handleFilterChange('all')}
                    className="mt-3 text-xs font-medium text-[var(--accent)] underline"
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
                onClick={() => scrollByStep(-1)}
                className="grid h-10 w-10 place-items-center rounded-full border border-[var(--border)] bg-[var(--surface)] text-[var(--text)] shadow-sm transition hover:border-[var(--accent)]"
              >
                <ChevronUp size={18} />
              </button>
              <button
                type="button"
                aria-label="Next post"
                onClick={() => scrollByStep(1)}
                className="grid h-10 w-10 place-items-center rounded-full border border-[var(--border)] bg-[var(--surface)] text-[var(--text)] shadow-sm transition hover:border-[var(--accent)]"
              >
                <ChevronDown size={18} />
              </button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
