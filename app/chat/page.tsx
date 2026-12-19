'use client';

import { useEffect, useMemo, useState } from 'react';
import Link from 'next/link';
import { useAuth } from '../../lib/auth-context';
import { AccountChat } from '../components/account/AccountChat';
import { ShanayaLogo } from '../components/ShanayaLogo';
import { Sparkles, ArrowRight, LogIn, UserPlus } from 'lucide-react';

const FALLBACK_WELCOME_MESSAGE =
  "I've been waiting to catch up with you. Sign in to step into our private space, share a little mischief, and pick up right where we left off.";

export default function ChatPage() {
  const { user, loading, revision } = useAuth();
  const [welcomeText, setWelcomeText] = useState(FALLBACK_WELCOME_MESSAGE);
  const [welcomeLang, setWelcomeLang] = useState<'english' | 'hinglish'>('english');
  const [collageImages, setCollageImages] = useState<string[]>([]);
  const [fading, setFading] = useState(false);

  useEffect(() => {
    if (loading || user) return;

    let active = true;
    let timer: ReturnType<typeof setTimeout> | null = null;
    let fadeTimer: ReturnType<typeof setTimeout> | null = null;

    const loadPrompt = async () => {
      try {
        const res = await fetch('/api/v1/chat/welcome-prompt', { cache: 'no-store' });
        if (!res.ok || !active) return;
        const data = (await res.json()) as {
          message?: string;
          language?: 'english' | 'hinglish';
          ttl_seconds?: number;
          collage_images?: string[];
        };
        if (!active) return;
        if (Array.isArray(data.collage_images) && data.collage_images.length > 0) {
          setCollageImages(data.collage_images);
        }
        if (!data.message) return;

        setFading(true);
        fadeTimer = setTimeout(() => {
          if (!active) return;
          setWelcomeText(data.message!);
          setWelcomeLang(data.language === 'hinglish' ? 'hinglish' : 'english');
          setFading(false);
        }, 180);

        const delayMs = Math.min(Math.max((Number(data.ttl_seconds) || 3600) + 1, 5), 3700) * 1000;
        timer = setTimeout(() => {
          if (active) void loadPrompt();
        }, delayMs);
      } catch {
        // Keep fallback copy if offline
      }
    };

    void loadPrompt();

    return () => {
      active = false;
      if (timer) clearTimeout(timer);
      if (fadeTimer) clearTimeout(fadeTimer);
    };
  }, [loading, user]);

  // Partition unique images across 3 rows and repeat enough tiles to fill any screen width seamlessly
  const mosaicRows = useMemo(() => {
    if (collageImages.length === 0) return [];
    const unique = Array.from(new Set(collageImages));
    const buckets: string[][] = [[], [], []];
    unique.forEach((src, idx) => {
      buckets[idx % 3].push(src);
    });
    return buckets.map((bucket) => {
      const seed = bucket.length > 0 ? bucket : unique;
      let half = [...seed];
      while (half.length < 12) {
        half = [...half, ...seed];
      }
      return [...half, ...half];
    });
  }, [collageImages]);

  if (loading) {
    return (
      <div className="flex h-[calc(100dvh-170px)] min-h-[480px] w-full flex-col items-center justify-center rounded-[26px] border border-[var(--border)] bg-[var(--surface)] p-8 text-center shadow-sm lg:h-[calc(100dvh-130px)]">
        <div className="mb-4 rounded-full border border-[var(--border)] bg-[var(--accent-soft)] p-4 text-[var(--accent)] animate-pulse">
          <Sparkles size={32} />
        </div>
        <h2 className="mb-2 font-serif text-2xl font-semibold text-[var(--text)]">Connecting to Shanaya…</h2>
        <p className="text-xs text-[var(--muted)]">Checking your account session</p>
      </div>
    );
  }

  if (user) {
    return <AccountChat key={`${user.id}:${revision}`} />;
  }

  return (
    <div className="relative flex h-[calc(100dvh-170px)] min-h-[500px] w-full flex-col items-center justify-center overflow-hidden rounded-[26px] border border-[var(--border)] bg-[#140e1a] p-6 text-center shadow-2xl sm:p-10 lg:h-[calc(100dvh-130px)]">
      {/* Netflix-style angled Shanaya Discover & Moments alternating-direction photo mosaic */}
      {mosaicRows.length > 0 && (
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-[-22%] flex -rotate-6 flex-col justify-center gap-3 opacity-70"
        >
          {mosaicRows.map((rowTiles, rowIdx) => (
            <div
              key={rowIdx}
              className={`flex w-max gap-3 ${
                rowIdx % 2 === 0 ? 'animate-marquee-right' : 'animate-marquee-left'
              }`}
            >
              {rowTiles.map((src, idx) => {
                const thumbSrc =
                  src.startsWith('/shanaya-')
                    ? `/_next/image?url=${encodeURIComponent(src)}&w=384&q=75`
                    : src;
                return (
                  <div
                    key={`${rowIdx}-${idx}-${src}`}
                    className="aspect-[3/4] w-32 shrink-0 overflow-hidden rounded-xl border border-white/15 bg-[#23182e] shadow-md sm:w-36 md:w-40"
                  >
                    <img
                      src={thumbSrc}
                      alt=""
                      loading="eager"
                      decoding="async"
                      className="h-full w-full object-cover object-[50%_18%]"
                    />
                  </div>
                );
              })}
            </div>
          ))}
        </div>
      )}

      {/* Balanced radial + vertical scrim: keeps outer tiles clearly visible while guaranteeing crisp center text */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-0"
        style={{
          background:
            'radial-gradient(circle at 50% 50%, rgba(16, 11, 22, 0.84) 0%, rgba(16, 11, 22, 0.62) 55%, rgba(16, 11, 22, 0.78) 100%)',
        }}
      />

      {/* Foreground welcome card content */}
      <div className="relative z-10 flex max-w-lg flex-col items-center">
        <div className="mb-5">
          <ShanayaLogo size={58} showWordmark={false} />
        </div>
        <h1 className="mb-3 font-serif text-3xl font-semibold tracking-wide text-white drop-shadow-[0_2px_10px_rgba(0,0,0,0.7)] sm:text-4xl">
          Shanaya · Your World
        </h1>
        <p
          data-language={welcomeLang}
          className={`mb-8 min-h-[4.25rem] max-w-md text-sm leading-relaxed text-[#f2ede9] drop-shadow-[0_1px_6px_rgba(0,0,0,0.85)] transition-opacity duration-300 motion-reduce:transition-none sm:text-base ${
            fading ? 'opacity-0' : 'opacity-100'
          }`}
        >
          {welcomeText}
        </p>

        <div className="flex flex-col items-center gap-3.5 sm:flex-row">
          <Link
            href="/sign-in"
            className="btn btn-primary flex items-center gap-2 px-6 py-3 text-sm font-medium shadow-lg transition hover:opacity-95"
          >
            <LogIn size={17} />
            <span>Sign In</span>
            <ArrowRight size={16} />
          </Link>

          <Link
            href="/register"
            className="flex items-center gap-2 rounded-full border border-white/35 bg-white/12 px-6 py-3 text-sm font-medium text-white backdrop-blur-md transition hover:bg-white/22"
          >
            <UserPlus size={17} />
            <span>Create Account</span>
          </Link>
        </div>
      </div>
    </div>
  );
}
