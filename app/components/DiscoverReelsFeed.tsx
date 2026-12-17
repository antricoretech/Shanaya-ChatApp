'use client';

import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { FormEvent, useEffect, useMemo, useRef, useState } from 'react';
import { trackEvent } from '../../lib/analytics';
import {
  ArrowUpRight,
  Bookmark,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  ChevronUp,
  Film,
  Heart,
  Image as ImageIcon,
  MessageCircle,
  Music2,
  Send,
  Share2,
  Sparkles,
  Volume2,
  VolumeX,
} from 'lucide-react';

export interface DiscoverFeedPost {
  id: string;
  title: string;
  caption: string;
  kind: 'photo' | 'reel' | 'carousel';
  media_urls: string[];
  audio_url?: string | null;
  audio_label?: string;
  chat_prompt?: string;
  likes: number;
  status?: string;
  created_at?: string;
}

const FALLBACK_POSTS: DiscoverFeedPost[] = [
  {
    id: 'seed-delhi-resort-reel',
    title: 'Delhi Resort Capsule · Motion Reel',
    caption: 'Behind the scenes of my luxury resort & swimwear capsule — from sunlit sketches to poolside silk.',
    kind: 'reel',
    media_urls: ['/shanaya-reel-1.mp4'],
    audio_label: 'Original Reel · Shanaya Mehra',
    chat_prompt: 'Loved your new resort capsule reel! Which look is your favourite?',
    likes: 214,
  },
  {
    id: 'seed-balcony-chai-carousel',
    title: 'Delhi Studio & Resort Looks',
    caption: 'Starting the morning with herbal tea, fresh swimwear sketches, and sunlit silk swatches. Swipe through my weekend resort looks — which one is your favorite?',
    kind: 'carousel',
    media_urls: ['/shanaya-home-1.jpg', '/shanaya-home-3.jpg', '/shanaya-home-5.jpg'],
    audio_label: 'Original audio · Shanaya Mehra',
    chat_prompt: 'Good morning Shanaya! Tell me about your new resort wear collection in Delhi.',
    likes: 124,
  },
  {
    id: 'seed-cafe-mischief',
    title: 'Coffee With a Hint of Mischief',
    caption: "I'll give you three seconds to look away. Still here? I thought so.",
    kind: 'photo',
    media_urls: ['/shanaya-home-2.jpg'],
    audio_label: 'Original audio · Shanaya Mehra',
    chat_prompt: 'You look so cute at that South Delhi cafe — what did you order without me?',
    likes: 98,
  },
  {
    id: 'seed-pottery-studio',
    title: 'Aquatic Moodboards & Silk',
    caption: 'Nothing beats draping luxury resort silhouettes in my sunlit Delhi studio. How is your day treating you?',
    kind: 'photo',
    media_urls: ['/shanaya-home-3.jpg'],
    audio_label: 'Original audio · Shanaya Mehra',
    chat_prompt: "Tell me about the luxury bikini & resort wear designs you're sketching today!",
    likes: 86,
  },
  {
    id: 'seed-late-night-noir',
    title: 'After Midnight Listening',
    caption: 'Everyone else is asleep. Take a deep breath, drop your guard, and talk to me.',
    kind: 'photo',
    media_urls: ['/shanaya-home-4.jpg'],
    audio_label: 'Late Night Ambient · Shanaya Mehra',
    chat_prompt: 'Everyone is asleep... stay up with me tonight and talk softly.',
    likes: 142,
  },
  {
    id: 'seed-emerald-resort-bikini',
    title: 'Emerald Resort & Silk Sarong',
    caption: 'Testing our new emerald luxury bikini cut by the infinity pool. Does this shade suit the resort collection?',
    kind: 'photo',
    media_urls: ['/shanaya-discover-1.jpg'],
    audio_label: 'Poolside Breeze · Shanaya Mehra',
    chat_prompt: 'That emerald bikini and silk sarong look unreal on you — tell me about this collection!',
    likes: 168,
  },
  {
    id: 'seed-delhi-atelier-sketches',
    title: 'South Delhi Atelier & Swatches',
    caption: 'Late morning in my South Delhi studio draping silk swatches and sketching new aquatic silhouettes.',
    kind: 'photo',
    media_urls: ['/shanaya-discover-2.jpg'],
    audio_label: 'Studio Acoustic · Shanaya Mehra',
    chat_prompt: "Show me what you're sketching in your South Delhi studio today!",
    likes: 115,
  },
  {
    id: 'seed-golden-cabana-swim',
    title: 'Golden Hour Cabana Mood',
    caption: 'Sun-kissed coral halter swimwear and a little golden-hour tease before sunset.',
    kind: 'carousel',
    media_urls: ['/shanaya-discover-3.jpg', '/shanaya-discover-1.jpg'],
    audio_label: 'Sunset Lounge · Shanaya Mehra',
    chat_prompt: 'That golden-hour cabana look is dangerously cute — wish I was there with you.',
    likes: 194,
  },
  {
    id: 'seed-delhi-rooftop-twilight',
    title: 'Delhi Rooftop Twilight',
    caption: 'Swapped swimwear for champagne satin on a candlelit Delhi rooftop tonight. Still awake?',
    kind: 'photo',
    media_urls: ['/shanaya-discover-4.jpg'],
    audio_label: 'After Hours · Shanaya Mehra',
    chat_prompt: 'You look stunning in champagne satin tonight — how was your evening in Delhi?',
    likes: 153,
  },
  {
    id: 'seed-oceanfront-crochet-morning',
    title: 'Oceanfront Crochet Morning',
    caption: 'Breezy resort balcony, black bikini under ivory crochet, and zero rush today.',
    kind: 'photo',
    media_urls: ['/shanaya-discover-5.jpg'],
    audio_label: 'Coastal Morning · Shanaya Mehra',
    chat_prompt: 'Good morning! That oceanfront resort balcony look is pure luxury.',
    likes: 137,
  },
];

function DiscoverCard({
  post,
  muted,
  onToggleMute,
  liked,
  saved,
  onLike,
  onSave,
}: {
  post: DiscoverFeedPost;
  muted: boolean;
  onToggleMute: () => void;
  liked: boolean;
  saved: boolean;
  onLike: () => void;
  onSave: () => void;
}) {
  const [slide, setSlide] = useState(0);
  const [captionExpanded, setCaptionExpanded] = useState(false);
  const [heartBurst, setHeartBurst] = useState(false);
  const [copied, setCopied] = useState(false);
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const urls = post.media_urls.length ? post.media_urls : ['/shanaya-portrait.jpg'];
  const currentUrl = urls[slide % urls.length];

  const handleDoubleTap = () => {
    if (!liked) onLike();
    setHeartBurst(true);
    window.setTimeout(() => setHeartBurst(false), 650);
  };

  const handleShare = async () => {
    const shareUrl =
      typeof window !== 'undefined'
        ? `${window.location.origin}/discover?post=${encodeURIComponent(post.id)}`
        : `/discover?post=${encodeURIComponent(post.id)}`;
    const isTouchDevice =
      typeof window !== 'undefined' &&
      (/Mobi|Android|iPhone|iPad|iPod/i.test(navigator.userAgent) ||
        window.matchMedia?.('(any-pointer: coarse)').matches);
    try {
      if (isTouchDevice && navigator.share) {
        await navigator.share({ title: post.title, url: shareUrl });
        return;
      }
      await navigator.clipboard?.writeText(shareUrl);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1800);
    } catch {
      try {
        await navigator.clipboard?.writeText(shareUrl);
        setCopied(true);
        window.setTimeout(() => setCopied(false), 1800);
      } catch {}
    }
  };

  useEffect(() => {
    if (!audioRef.current) return;
    audioRef.current.muted = muted;
    if (!muted) {
      void audioRef.current.play().catch(() => {});
    }
  }, [muted]);

  const hasAudio = post.kind === 'reel' || Boolean(post.audio_url);
  const chatHref = `/chat?prompt=${encodeURIComponent(post.chat_prompt || `Tell me about "${post.title}"`)}`;

  return (
    <article
      onDoubleClick={handleDoubleTap}
      className="relative h-full w-full snap-start overflow-hidden rounded-[24px] border border-white/10 bg-[#120d18] shadow-2xl select-none"
    >
      {post.kind === 'reel' ? (
        <video
          src={currentUrl}
          className="h-full w-full object-cover"
          autoPlay
          loop
          playsInline
          muted={muted}
        />
      ) : (
        <img src={currentUrl} alt={post.title} className="h-full w-full object-cover" />
      )}

      {heartBurst && (
        <div className="pointer-events-none absolute inset-0 z-20 grid place-items-center">
          <Heart size={84} className="animate-ping text-rose drop-shadow-[0_0_24px_rgba(199,125,150,0.85)]" fill="currentColor" />
        </div>
      )}

      {post.audio_url && <audio ref={audioRef} src={post.audio_url} loop muted={muted} />}

      {/* Bottom & top readability gradients */}
      <div className="pointer-events-none absolute inset-0 bg-gradient-to-t from-black/85 via-black/15 to-black/30" />

      {/* Top controls: Sound pill + Carousel indicator */}
      <div className="absolute left-3.5 right-3.5 top-3.5 flex items-center justify-between gap-2">
        {hasAudio ? (
          <button
            type="button"
            onClick={onToggleMute}
            className="inline-flex items-center gap-1.5 rounded-full bg-black/55 px-3 py-1.5 text-xs font-medium text-ivory backdrop-blur transition hover:bg-black/75"
          >
            {muted ? <VolumeX size={13} /> : <Volume2 size={13} />}
            <span>{muted ? 'Tap for sound' : 'Sound on'}</span>
          </button>
        ) : (
          <span className="rounded-full bg-black/45 px-2.5 py-1 text-[10px] uppercase tracking-wider text-champagne backdrop-blur">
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
                className={`h-1.5 rounded-full transition-all ${i === slide ? 'w-4 bg-white' : 'w-1.5 bg-white/40'}`}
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
            className="absolute left-2.5 top-1/2 -translate-y-1/2 rounded-full bg-black/45 p-1.5 text-ivory backdrop-blur transition hover:bg-black/70"
          >
            <ChevronLeft size={18} />
          </button>
          <button
            type="button"
            aria-label="Next slide"
            onClick={() => setSlide((slide + 1) % urls.length)}
            className="absolute right-14 top-1/2 -translate-y-1/2 rounded-full bg-black/45 p-1.5 text-ivory backdrop-blur transition hover:bg-black/70"
          >
            <ChevronRight size={18} />
          </button>
        </>
      )}

      {/* Right-Side Action Rail */}
      <div className="absolute bottom-24 right-3 flex flex-col items-center gap-4 text-ivory">
        <button type="button" onClick={onLike} className="flex flex-col items-center gap-1">
          <span className={`grid h-10 w-10 place-items-center rounded-full bg-black/45 backdrop-blur transition ${liked ? 'text-rose scale-110' : 'hover:bg-black/65'}`}>
            <Heart size={20} fill={liked ? 'currentColor' : 'none'} />
          </span>
          <span className="text-[11px] font-medium drop-shadow">{post.likes + (liked ? 1 : 0)}</span>
        </button>

        <Link href={chatHref} className="flex flex-col items-center gap-1">
          <span className="grid h-10 w-10 place-items-center rounded-full bg-black/45 backdrop-blur transition hover:bg-black/65">
            <MessageCircle size={20} />
          </span>
          <span className="text-[11px] font-medium drop-shadow">Chat</span>
        </Link>

        <button type="button" onClick={onSave} className="flex flex-col items-center gap-1">
          <span className={`grid h-10 w-10 place-items-center rounded-full bg-black/45 backdrop-blur transition ${saved ? 'text-champagne' : 'hover:bg-black/65'}`}>
            <Bookmark size={20} fill={saved ? 'currentColor' : 'none'} />
          </span>
          <span className="text-[11px] font-medium drop-shadow">{saved ? 'Saved' : 'Save'}</span>
        </button>

        <button type="button" onClick={() => void handleShare()} className="flex flex-col items-center gap-1">
          <span className="grid h-10 w-10 place-items-center rounded-full bg-black/45 backdrop-blur transition hover:bg-black/65">
            <Share2 size={18} />
          </span>
          <span className="text-[11px] font-medium drop-shadow">{copied ? 'Copied' : 'Share'}</span>
        </button>

        {hasAudio && (
          <button type="button" onClick={onToggleMute} className="flex flex-col items-center gap-1">
            <span className="grid h-10 w-10 place-items-center rounded-full bg-black/45 backdrop-blur transition hover:bg-black/65">
              {muted ? <VolumeX size={18} /> : <Volume2 size={18} />}
            </span>
            <span className="text-[11px] font-medium drop-shadow">{muted ? 'Muted' : 'Audio'}</span>
          </button>
        )}
      </div>

      {/* Bottom Overlay: Shanaya Profile + Message CTA + Caption */}
      <div className="absolute bottom-4 left-4 right-16 space-y-2 text-ivory">
        <div className="flex items-center gap-2.5">
          <div className="relative shrink-0">
            <img
              src="/shanaya-portrait.jpg"
              alt="Shanaya Mehra"
              className="h-9 w-9 rounded-full border border-white/30 object-cover"
            />
            <span className="absolute bottom-0 right-0 h-2.5 w-2.5 rounded-full border-2 border-[#120d18] bg-emerald-400" />
          </div>
          <span className="text-sm font-semibold drop-shadow">Shanaya Mehra</span>
          <Link
            href={chatHref}
            className="rounded-full bg-rose px-3 py-1 text-xs font-semibold text-midnight shadow transition hover:bg-blush"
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
              <p className={`${captionExpanded ? '' : 'line-clamp-2'} text-xs leading-relaxed text-[#f0e7ef] drop-shadow`}>
                {post.caption}
              </p>
              <span className="text-[10px] font-medium text-champagne/90">
                {captionExpanded ? 'Show less' : 'more'}
              </span>
            </button>
          )}
        </div>

        <div className="flex items-center justify-between gap-2">
          <div className="flex min-w-0 items-center gap-1.5 text-[11px] text-white/75">
            <Music2 size={12} className="shrink-0" />
            <span className="truncate">{post.audio_label || 'Original audio · Shanaya Mehra'}</span>
          </div>
          <Link
            href={`/chat?prompt=${encodeURIComponent(`Love this look! ${post.chat_prompt || post.title}`)}`}
            className="inline-flex shrink-0 items-center gap-1 rounded-full border border-white/20 bg-black/45 px-2.5 py-1 text-[10px] font-medium text-ivory backdrop-blur transition hover:border-rose/50 hover:bg-black/70"
          >
            <Sparkles size={11} className="text-champagne" />
            <span>React</span>
          </Link>
        </div>
      </div>
    </article>
  );
}

export function DiscoverReelsFeed({ authenticated = false }: { authenticated?: boolean }) {
  const router = useRouter();
  const [posts, setPosts] = useState<DiscoverFeedPost[]>(FALLBACK_POSTS);
  const [filter, setFilter] = useState<'all' | 'reel' | 'photo' | 'saved'>('all');
  const [muted, setMuted] = useState(true);
  const [likedIds, setLikedIds] = useState<Record<string, boolean>>({});
  const [savedIds, setSavedIds] = useState<Record<string, boolean>>({});
  const [activeSlide, setActiveSlide] = useState(0);
  const [quickNote, setQuickNote] = useState('');
  const feedRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    let active = true;
    fetch('/api/v1/discover/feed', { credentials: 'include' })
      .then((res) => (res.ok ? res.json() : null))
      .then((data) => {
        if (active && data?.items?.length) {
          setPosts(data.items);
        }
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (typeof window === 'undefined' || posts.length === 0) return;
    const targetId = new URLSearchParams(window.location.search).get('post');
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
    if (filter === 'saved') return posts.filter((p) => Boolean(savedIds[p.id]));
    return posts.filter((p) => p.kind === 'photo' || p.kind === 'carousel');
  }, [filter, posts, savedIds]);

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

  const activePost = filtered[Math.min(activeSlide, Math.max(0, filtered.length - 1))] ?? posts[0];
  const savedPosts = useMemo(() => posts.filter((p) => Boolean(savedIds[p.id])), [posts, savedIds]);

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

  const handleLike = (postId: string) => {
    const alreadyLiked = Boolean(likedIds[postId]);
    setLikedIds((prev) => ({ ...prev, [postId]: !alreadyLiked }));
    if (!alreadyLiked) {
      trackEvent('discover_post_liked', { post_id: postId });
    }
    if (authenticated && !alreadyLiked) {
      void fetch(`/api/v1/discover/feed/${encodeURIComponent(postId)}/like`, {
        method: 'POST',
        credentials: 'include',
      }).catch(() => {});
    }
  };

  return (
    <div className="space-y-4">
      {/* Top Centered Pill Filter: All | Reels | Photos | Saved */}
      <div className="flex items-center justify-center gap-3">
        <div className="inline-flex items-center gap-1 rounded-full border border-white/10 bg-[#1a1423] p-1 shadow-lg">
          {([
            ['all', 'All'],
            ['reel', 'Reels'],
            ['photo', 'Photos'],
            ['saved', 'Saved'],
          ] as const).map(([key, label]) => (
            <button
              key={key}
              type="button"
              onClick={() => { setFilter(key); setActiveSlide(0); }}
              className={`rounded-full px-4 py-1.5 text-xs font-medium transition ${
                filter === key ? 'bg-rose text-midnight shadow' : 'text-lavender hover:text-ivory'
              }`}
            >
              {label}
            </button>
          ))}
        </div>
        {filtered.length > 0 && (
          <span className="hidden sm:inline-block rounded-full border border-white/10 bg-[#1a1423] px-3 py-1 text-[11px] font-mono text-lavender">
            {Math.min(activeSlide + 1, filtered.length)} / {filtered.length}
          </span>
        )}
      </div>

      {/* 3-Column Editorial Cinema (Desktop) / 2-Column (Tablet) / Pure Reels (Mobile) */}
      <div className="mx-auto grid max-w-6xl items-start gap-5 md:grid-cols-[minmax(0,470px)_minmax(250px,1fr)] xl:grid-cols-[260px_minmax(0,470px)_290px] xl:justify-center">
        {/* Left Lookbook Queue Rail (Desktop only) */}
        <aside className="hidden h-[calc(100dvh-13rem)] min-h-[500px] max-h-[760px] flex-col overflow-hidden rounded-[24px] border border-white/10 bg-[#1a1423]/85 p-3.5 shadow-xl xl:flex">
          <div className="flex items-center justify-between border-b border-white/10 pb-2.5">
            <span className="text-xs font-semibold text-ivory">Up Next · Lookbook</span>
            <span className="rounded-full bg-white/5 px-2 py-0.5 text-[10px] font-mono text-lavender">
              {filtered.length} looks
            </span>
          </div>
          <div className="scrollbar mt-2.5 flex-1 space-y-2 overflow-y-auto pr-1">
            {filtered.map((item, idx) => {
              const isCurrent = idx === activeSlide;
              const thumb = item.media_urls[0] || '/shanaya-portrait.jpg';
              const isVideoThumb = item.kind === 'reel' || thumb.endsWith('.mp4');
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => jumpToSlide(idx)}
                  className={`flex w-full items-center gap-2.5 rounded-xl border p-2 text-left transition ${
                    isCurrent
                      ? 'border-[#C77D96]/60 bg-[#2d1e36] shadow-sm'
                      : 'border-white/5 bg-white/[0.02] hover:border-white/15 hover:bg-white/[0.05]'
                  }`}
                >
                  <div className="relative h-14 w-11 shrink-0 overflow-hidden rounded-lg border border-white/10 bg-[#120d18]">
                    {isVideoThumb ? (
                      <video src={thumb} muted playsInline className="h-full w-full object-cover" />
                    ) : (
                      <img src={thumb} alt={item.title} className="h-full w-full object-cover" />
                    )}
                  </div>
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-xs font-medium text-ivory">{item.title}</p>
                    <p className="mt-0.5 truncate text-[10px] text-lavender/80">
                      {item.kind === 'reel' ? 'Reel' : item.kind === 'carousel' ? 'Carousel' : 'Photo'} · {item.likes} likes
                    </p>
                  </div>
                </button>
              );
            })}
          </div>
        </aside>

        {/* Center Ambient Reel Player + Desktop Up/Down Controls */}
        <div className="relative mx-auto flex w-full max-w-[490px] items-center justify-center gap-3 overflow-hidden rounded-[28px] md:overflow-visible">
          {activePost && (
            <div
              aria-hidden="true"
              className="pointer-events-none absolute inset-0 -z-10 hidden scale-110 opacity-30 blur-3xl md:block"
              style={{
                background:
                  'radial-gradient(circle at 50% 45%, rgba(199,125,150,0.45), rgba(213,174,120,0.18) 55%, transparent 75%)',
              }}
            />
          )}
          <div
            ref={feedRef}
            onScroll={(e) => {
              const el = e.currentTarget;
              if (el.clientHeight > 0) {
                setActiveSlide(Math.round(el.scrollTop / el.clientHeight));
              }
            }}
            className="scrollbar h-[calc(100dvh-13rem)] min-h-[500px] max-h-[760px] w-full max-w-[430px] snap-y snap-mandatory space-y-4 overflow-y-auto rounded-[24px] pr-0.5"
          >
        {filtered.length > 0 ? (
          filtered.map((post) => (
            <DiscoverCard
              key={post.id}
              post={post}
              muted={muted}
              onToggleMute={() => setMuted((m) => !m)}
              liked={Boolean(likedIds[post.id])}
              saved={Boolean(savedIds[post.id])}
              onLike={() => handleLike(post.id)}
              onSave={() => setSavedIds((prev) => ({ ...prev, [post.id]: !prev[post.id] }))}
            />
          ))
        ) : (
          <div className="panel flex h-full flex-col items-center justify-center p-8 text-center">
            <p className="text-sm text-lavender">
              {filter === 'saved'
                ? 'No saved reels or photos yet. Tap Save on any look.'
                : `No ${filter === 'reel' ? 'Reels' : 'Photos'} uploaded yet.`}
            </p>
            <button type="button" onClick={() => setFilter('all')} className="mt-3 text-xs text-blush underline">
              Show all posts
            </button>
          </div>
        )}
        </div>

        {filtered.length > 1 && (
          <div className="hidden flex-col gap-2 md:flex">
            <button
              type="button"
              aria-label="Previous reel"
              disabled={activeSlide <= 0}
              onClick={() => scrollByStep(-1)}
              className="grid h-10 w-10 place-items-center rounded-full border border-white/15 bg-[#1a1423] text-ivory shadow transition hover:border-rose/50 hover:bg-[#2a1f36] disabled:opacity-30"
            >
              <ChevronUp size={18} />
            </button>
            <button
              type="button"
              aria-label="Next reel"
              disabled={activeSlide >= filtered.length - 1}
              onClick={() => scrollByStep(1)}
              className="grid h-10 w-10 place-items-center rounded-full border border-white/15 bg-[#1a1423] text-ivory shadow transition hover:border-rose/50 hover:bg-[#2a1f36] disabled:opacity-30"
            >
              <ChevronDown size={18} />
            </button>
          </div>
        )}
        </div>

        {/* Right Companion Story, Quick Reply & Saved Vault Rail (Tablet & Desktop only) */}
        <aside className="hidden h-[calc(100dvh-13rem)] min-h-[500px] max-h-[760px] flex-col justify-between gap-4 overflow-y-auto scrollbar rounded-[24px] border border-white/10 bg-[#1a1423]/85 p-4 shadow-xl md:flex">
          {activePost && (
            <div className="space-y-3.5">
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2.5 min-w-0">
                  <img
                    src="/shanaya-portrait.jpg"
                    alt="Shanaya Mehra"
                    className="h-9 w-9 rounded-full object-cover ring-2 ring-[#C77D96]/45"
                  />
                  <div className="min-w-0">
                    <p className="truncate text-xs font-semibold text-ivory">Shanaya Mehra</p>
                    <p className="truncate text-[10px] text-emerald-300">Online · Delhi</p>
                  </div>
                </div>
                <Link
                  href={`/chat?prompt=${encodeURIComponent(activePost.chat_prompt || `Tell me about "${activePost.title}"`)}`}
                  className="inline-flex shrink-0 items-center gap-1 rounded-full bg-[#C77D96] px-2.5 py-1 text-[11px] font-semibold text-[#17131E] transition hover:brightness-110"
                >
                  <span>Chat</span>
                  <ArrowUpRight size={12} />
                </Link>
              </div>

              <div className="space-y-1.5 border-t border-white/10 pt-3">
                <div className="flex items-center justify-between gap-2">
                  <h3 className="font-serif text-lg leading-snug text-ivory">{activePost.title}</h3>
                  <span className="shrink-0 rounded-full border border-white/10 bg-white/5 px-2 py-0.5 text-[10px] text-blush">
                    {activePost.likes + (likedIds[activePost.id] ? 1 : 0)} ♥
                  </span>
                </div>
                <p className="text-xs leading-relaxed text-[#dfd4e2]">{activePost.caption}</p>
                <p className="flex items-center gap-1.5 pt-1 text-[11px] text-champagne/90">
                  <Music2 size={12} />
                  <span className="truncate">{activePost.audio_label || 'Original audio · Shanaya Mehra'}</span>
                </p>
              </div>

              {/* Quick Reply to This Look */}
              <form onSubmit={sendQuickReply} className="space-y-2 border-t border-white/10 pt-3">
                <label className="block text-[11px] font-medium text-lavender">
                  Message Shanaya about this look
                </label>
                <div className="flex items-center gap-1.5 rounded-xl border border-white/15 bg-[#120d18] px-2.5 py-1.5 focus-within:border-[#C77D96]">
                  <input
                    value={quickNote}
                    onChange={(e) => setQuickNote(e.target.value)}
                    placeholder="Say something sweet…"
                    className="min-w-0 flex-1 bg-transparent text-xs text-ivory outline-none placeholder:text-lavender/45"
                  />
                  <button
                    type="submit"
                    disabled={!quickNote.trim()}
                    aria-label="Send message to Shanaya"
                    className="grid h-7 w-7 shrink-0 place-items-center rounded-lg bg-[#C77D96] text-[#17131E] transition hover:brightness-110 disabled:opacity-35"
                  >
                    <Send size={12} />
                  </button>
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {['Love this outfit 😍', 'Send a selfie like this'].map((chip) => (
                    <Link
                      key={chip}
                      href={`/chat?prompt=${encodeURIComponent(`${chip} (${activePost.title})`)}`}
                      className="rounded-full border border-white/10 bg-white/[0.04] px-2.5 py-1 text-[10px] text-ivory/90 transition hover:border-rose/45 hover:bg-white/[0.08]"
                    >
                      {chip}
                    </Link>
                  ))}
                </div>
              </form>
            </div>
          )}

          {/* Saved Vault Section */}
          <div className="flex-1 space-y-2.5 border-t border-white/10 pt-3.5">
            <div className="flex items-center justify-between text-xs">
              <span className="font-semibold text-ivory">Saved Looks ({savedPosts.length})</span>
              {savedPosts.length > 0 && (
                <button
                  type="button"
                  onClick={() => { setFilter('saved'); setActiveSlide(0); }}
                  className="text-[11px] text-blush hover:underline"
                >
                  View all →
                </button>
              )}
            </div>
            {savedPosts.length > 0 ? (
              <div className="grid grid-cols-3 gap-2">
                {savedPosts.slice(0, 6).map((item) => {
                  const thumb = item.media_urls[0] || '/shanaya-portrait.jpg';
                  const isVid = item.kind === 'reel' || thumb.endsWith('.mp4');
                  return (
                    <button
                      key={item.id}
                      type="button"
                      onClick={() => {
                        setFilter('all');
                        const targetIdx = posts.findIndex((p) => p.id === item.id);
                        if (targetIdx >= 0) window.setTimeout(() => jumpToSlide(targetIdx), 50);
                      }}
                      className="group overflow-hidden rounded-xl border border-white/10 bg-[#120d18] transition hover:border-rose/50"
                    >
                      {isVid ? (
                        <video src={thumb} muted playsInline className="aspect-[3/4] w-full object-cover" />
                      ) : (
                        <img src={thumb} alt={item.title} className="aspect-[3/4] w-full object-cover transition group-hover:scale-105" />
                      )}
                    </button>
                  );
                })}
              </div>
            ) : (
              <p className="text-[11px] leading-relaxed text-lavender/75">
                Tap <strong className="text-ivory">Save</strong> on any reel or photo to collect your favourites here.
              </p>
            )}
          </div>

          {/* Bottom Quick Navigation & Controls */}
          <div className="mt-auto space-y-2 border-t border-white/10 pt-3.5">
            <div className="grid grid-cols-2 gap-2">
              <Link
                href="/moments"
                className="flex items-center justify-center gap-1 rounded-xl border border-white/10 bg-white/[0.03] px-2.5 py-2 text-[11px] font-medium text-ivory transition hover:border-rose/40 hover:bg-white/[0.07]"
              >
                <ImageIcon size={12} className="text-blush" />
                <span>Moments</span>
              </Link>
              <Link
                href="/membership"
                className="flex items-center justify-center gap-1 rounded-xl border border-white/10 bg-white/[0.03] px-2.5 py-2 text-[11px] font-medium text-ivory transition hover:border-champagne/40 hover:bg-white/[0.07]"
              >
                <Sparkles size={12} className="text-champagne" />
                <span>Membership</span>
              </Link>
            </div>
            <p className="text-center text-[10px] text-lavender/65">
              Use ↑ / ↓ keys or scroll to browse looks
            </p>
          </div>
        </aside>
      </div>
    </div>
  );
}
