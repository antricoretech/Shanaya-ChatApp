'use client';

import Link from 'next/link';
import { useEffect, useMemo, useRef, useState } from 'react';
import {
  Bookmark,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  ChevronUp,
  Heart,
  MessageCircle,
  Music2,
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
    const shareUrl = typeof window !== 'undefined' ? `${window.location.origin}/discover` : '/discover';
    try {
      if (navigator.share) {
        await navigator.share({ title: post.title, text: post.caption, url: shareUrl });
        return;
      }
      await navigator.clipboard?.writeText(shareUrl);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1800);
    } catch {}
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
  const [posts, setPosts] = useState<DiscoverFeedPost[]>(FALLBACK_POSTS);
  const [filter, setFilter] = useState<'all' | 'reel' | 'photo' | 'saved'>('all');
  const [muted, setMuted] = useState(true);
  const [likedIds, setLikedIds] = useState<Record<string, boolean>>({});
  const [savedIds, setSavedIds] = useState<Record<string, boolean>>({});
  const [activeSlide, setActiveSlide] = useState(0);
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

  const filtered = useMemo(() => {
    if (filter === 'all') return posts;
    if (filter === 'reel') return posts.filter((p) => p.kind === 'reel');
    if (filter === 'saved') return posts.filter((p) => Boolean(savedIds[p.id]));
    return posts.filter((p) => p.kind === 'photo' || p.kind === 'carousel');
  }, [filter, posts, savedIds]);

  const scrollByStep = (delta: number) => {
    const el = feedRef.current;
    if (!el || filtered.length === 0) return;
    const next = Math.max(0, Math.min(filtered.length - 1, activeSlide + delta));
    setActiveSlide(next);
    el.scrollTo({ top: next * el.clientHeight, behavior: 'smooth' });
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

      {/* Vertical Swipeable Reels Feed + Desktop Up/Down Controls */}
      <div className="relative mx-auto flex max-w-[520px] items-center justify-center gap-3">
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
    </div>
  );
}
