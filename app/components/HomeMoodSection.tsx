'use client';

import Link from 'next/link';
import { useEffect, useRef, useState } from 'react';
import { ArrowRight, ChevronRight, Sparkles } from 'lucide-react';
import { usePersonaProfile, pickVariedOpeningLine } from '../../lib/use-persona-profile';

export interface MoodTile {
  id: string;
  emoji: string;
  label: string;
  hint: string;
  href: string;
  accent: string;
  image?: string;
  onClick?: () => void;
}

const VIBE_META: Record<string, { tag: string; glow: string; ring: string }> = {
  adult_intimacy: {
    tag: '18+ BOLD',
    glow: 'bg-rose-500/25',
    ring: 'hover:border-rose-400/60 hover:shadow-[0_0_28px_rgba(244,63,94,0.18)]',
  },
  sensual: {
    tag: 'PASSION',
    glow: 'bg-pink-500/25',
    ring: 'hover:border-pink-400/60 hover:shadow-[0_0_28px_rgba(236,72,153,0.18)]',
  },
  sensual_romance: {
    tag: 'PASSION',
    glow: 'bg-pink-500/25',
    ring: 'hover:border-pink-400/60 hover:shadow-[0_0_28px_rgba(236,72,153,0.18)]',
  },
  romantic: {
    tag: 'NOIR',
    glow: 'bg-fuchsia-500/20',
    ring: 'hover:border-fuchsia-400/55 hover:shadow-[0_0_28px_rgba(217,70,239,0.16)]',
  },
  romance: {
    tag: 'ROMANTIC',
    glow: 'bg-rose-400/20',
    ring: 'hover:border-rose/55 hover:shadow-[0_0_28px_rgba(199,125,150,0.18)]',
  },
  whisper: {
    tag: 'HINGLISH',
    glow: 'bg-amber-400/20',
    ring: 'hover:border-amber-300/55 hover:shadow-[0_0_28px_rgba(251,191,36,0.14)]',
  },
  'late-night': {
    tag: '1 AM',
    glow: 'bg-indigo-400/25',
    ring: 'hover:border-indigo-400/55 hover:shadow-[0_0_28px_rgba(129,140,248,0.18)]',
  },
  surprise: {
    tag: 'WILDCARD',
    glow: 'bg-champagne/25',
    ring: 'hover:border-champagne/60 hover:shadow-[0_0_28px_rgba(213,174,120,0.18)]',
  },
  story: {
    tag: 'TEASE',
    glow: 'bg-purple-400/20',
    ring: 'hover:border-purple-400/55 hover:shadow-[0_0_28px_rgba(192,132,252,0.18)]',
  },
};

export function HomeMoodSection({ tiles }: { tiles: MoodTile[] }) {
  const personaProfile = usePersonaProfile();
  const [openingPreview, setOpeningPreview] = useState(personaProfile.opening_line);
  useEffect(() => {
    setOpeningPreview(pickVariedOpeningLine(personaProfile.opening_line));
  }, [personaProfile.opening_line]);
  const [hoveredId, setHoveredId] = useState<string | null>(null);
  const scrollRef = useRef<HTMLDivElement | null>(null);
  const [canScrollRight, setCanScrollRight] = useState(true);
  const [scrollProgress, setScrollProgress] = useState(0);
  const activeTile = tiles.find((t) => t.id === hoveredId) ?? null;

  const updateScrollState = () => {
    const el = scrollRef.current;
    if (!el) return;
    const maxScroll = el.scrollWidth - el.clientWidth;
    setCanScrollRight(maxScroll > 8 && el.scrollLeft < maxScroll - 8);
    setScrollProgress(maxScroll > 0 ? Math.min(1, Math.max(0, el.scrollLeft / maxScroll)) : 0);
  };

  useEffect(() => {
    updateScrollState();
    const el = scrollRef.current;
    if (!el || typeof window === 'undefined') return;
    // Gentle initial peek nudge on mobile so users notice off-screen mood cards
    const timer = window.setTimeout(() => {
      if (el.scrollWidth > el.clientWidth && el.scrollLeft === 0) {
        el.scrollTo({ left: 36, behavior: 'smooth' });
        window.setTimeout(() => {
          el.scrollTo({ left: 0, behavior: 'smooth' });
        }, 480);
      }
    }, 650);
    window.addEventListener('resize', updateScrollState);
    return () => {
      window.clearTimeout(timer);
      window.removeEventListener('resize', updateScrollState);
    };
  }, [tiles.length]);

  const scrollNextMoods = () => {
    const el = scrollRef.current;
    if (!el) return;
    el.scrollBy({ left: 220, behavior: 'smooth' });
  };

  return (
    <section className="relative overflow-hidden rounded-[24px] sm:rounded-[28px] border border-border bg-surface p-3.5 shadow-glow sm:p-6">
      <div className="pointer-events-none absolute -left-24 top-1/2 h-64 w-64 -translate-y-1/2 rounded-full bg-accent/10 blur-3xl" />
      <div className="pointer-events-none absolute -right-20 -bottom-20 h-64 w-64 rounded-full bg-champagne/10 blur-3xl" />

      <div className="relative z-10 grid gap-4 sm:gap-5 2xl:grid-cols-[0.82fr_1.48fr] 2xl:items-center">
        {/* Left: Shanaya's Live Note + Dynamic Mood Readout */}
        <div className="min-w-0 space-y-2.5 sm:space-y-4">
          <div className="hidden sm:inline-flex items-center gap-1.5 rounded-full border border-champagne/30 bg-champagne/10 px-3 py-1 text-[11px] font-medium tracking-wider text-champagne">
            <Sparkles size={12} />
            <span>SHANAYA&apos;S NOTE</span>
          </div>

          <div className="flex items-baseline justify-between gap-2 sm:block">
            <h3 className="font-serif text-xl leading-tight text-text sm:text-4xl">
              What&apos;s your vibe <em className="text-accent">tonight?</em>
            </h3>
            {canScrollRight && (
              <button
                type="button"
                onClick={scrollNextMoods}
                className="inline-flex shrink-0 items-center gap-0.5 text-[11px] font-medium text-accent transition hover:opacity-80 sm:hidden"
              >
                <span>More</span>
                <ChevronRight size={13} className="animate-pulse" />
              </button>
            )}
          </div>
          <p className="hidden sm:block text-xs leading-5 text-muted sm:text-sm">
            {activeTile
              ? `${activeTile.emoji} ${activeTile.label} — ${activeTile.hint}`
              : 'Tap any mood card to jump straight into chat.'}
          </p>

          {/* Compact Audio-Wave Quote Strip */}
          <div className="flex items-center gap-2.5 rounded-2xl border border-border bg-raised/40 px-3 py-2 sm:items-start sm:gap-3 sm:p-3.5">
            <div className="relative shrink-0">
              <img
                src="/shanaya-portrait.jpg"
                alt={personaProfile.display_name}
                className="h-8 w-8 sm:h-10 sm:w-10 rounded-full border border-accent/50 object-cover object-top"
              />
            </div>
            <div className="min-w-0 flex-1">
              <div className="flex items-center justify-between gap-2">
                <span className="text-[11px] sm:text-xs font-semibold text-text">{personaProfile.display_name}</span>
                <span className="inline-flex h-3 items-end gap-0.5" aria-hidden="true">
                  <span className="h-2 w-0.5 animate-pulse rounded-full bg-accent" />
                  <span className="h-3 w-0.5 animate-pulse rounded-full bg-accent/70 [animation-delay:150ms]" />
                  <span className="h-1.5 w-0.5 animate-pulse rounded-full bg-champagne [animation-delay:300ms]" />
                  <span className="h-2.5 w-0.5 animate-pulse rounded-full bg-accent [animation-delay:450ms]" />
                </span>
              </div>
              <p className="mt-0.5 line-clamp-1 sm:line-clamp-none text-[11px] sm:text-xs italic leading-4 sm:leading-5 text-muted">
                &ldquo;{openingPreview}&rdquo;
              </p>
            </div>
          </div>
        </div>

        {/* Right: Mobile Horizontal Snap Strip -> Desktop 3-col Bento Grid */}
        <div className="relative min-w-0">
          <div
            ref={scrollRef}
            onScroll={updateScrollState}
            className="-mx-1 flex gap-2.5 overflow-x-auto px-1 pb-1 snap-x snap-mandatory [scrollbar-width:none] [&::-webkit-scrollbar]:hidden sm:mx-0 sm:grid sm:grid-cols-2 sm:gap-3 sm:overflow-visible sm:px-0 sm:pb-0 md:grid-cols-3"
          >
            {tiles.map((tile) => {
              const meta = VIBE_META[tile.id] ?? {
                tag: 'VIBE',
                glow: 'bg-rose/20',
                ring: 'hover:border-rose/50 hover:shadow-lg',
              };
              return (
                <Link
                  key={tile.id}
                  href={tile.href}
                  onClick={tile.onClick}
                  onMouseEnter={() => setHoveredId(tile.id)}
                  onMouseLeave={() => setHoveredId(null)}
                  className={`group relative flex w-[148px] shrink-0 snap-start flex-col justify-between overflow-hidden rounded-2xl border border-border bg-bg p-3 transition-all duration-300 active:scale-[0.97] sm:w-auto sm:shrink sm:p-3.5 lg:hover:-translate-y-1 lg:p-4 ${meta.ring}`}
                >
                  {/* Soft ambient corner glow */}
                  <div
                    className={`pointer-events-none absolute -right-5 -top-5 h-20 w-20 rounded-full ${meta.glow} blur-2xl transition-opacity duration-300 group-hover:opacity-100 opacity-50`}
                  />

                  {/* Top row: Glowing Emoji + Micro Tag */}
                  <div className="relative z-10 flex items-center justify-between gap-1.5">
                    <span className="relative grid h-8 w-8 lg:h-9 lg:w-9 place-items-center rounded-xl border border-border bg-raised/70 text-base lg:text-lg transition-transform duration-300 group-hover:scale-110">
                      {tile.emoji}
                    </span>
                    <span className="rounded-full border border-border bg-surface px-1.5 py-0.5 text-[8px] lg:px-2 lg:text-[9px] font-semibold tracking-[0.1em] text-muted">
                      {meta.tag}
                    </span>
                  </div>

                  {/* Bottom row: Title + Hint + Touch-visible Arrow */}
                  <div className="relative z-10 mt-2.5 lg:mt-4">
                    <p className="truncate text-[13px] lg:text-sm font-semibold leading-snug text-text">{tile.label}</p>
                    <div className="mt-0.5 lg:mt-1 flex items-center justify-between gap-1">
                      <p className="line-clamp-1 text-[10px] lg:text-[11px] text-muted">{tile.hint}</p>
                      <ArrowRight
                        size={12}
                        className="shrink-0 text-accent lg:-translate-x-1 lg:opacity-0 transition-all duration-300 lg:group-hover:translate-x-0 lg:group-hover:opacity-100"
                      />
                    </div>
                  </div>
                </Link>
              );
            })}
          </div>

          {/* Right-edge fade + animated chevron hint when more cards lie off-screen */}
          {canScrollRight && (
            <div className="pointer-events-none absolute inset-y-0 -right-1 flex items-center justify-end bg-gradient-to-l from-[var(--surface)] via-[var(--surface)]/80 to-transparent pl-6 pr-0.5 sm:hidden">
              <button
                type="button"
                aria-label="Scroll more mood options"
                onClick={scrollNextMoods}
                className="pointer-events-auto flex h-8 w-8 items-center justify-center rounded-full border border-accent/35 bg-surface/95 text-accent shadow-lg backdrop-blur-md transition active:scale-90"
              >
                <ChevronRight size={15} className="animate-pulse" />
              </button>
            </div>
          )}

          {/* Scroll progress bar indicator on mobile */}
          <div className="mt-2.5 flex items-center justify-center gap-1.5 sm:hidden" aria-hidden="true">
            {[0, 1, 2].map((dot) => {
              const activeDot = scrollProgress < 0.33 ? 0 : scrollProgress < 0.72 ? 1 : 2;
              return (
                <span
                  key={dot}
                  className={`h-1.5 rounded-full transition-all duration-300 ${
                    dot === activeDot ? 'w-5 bg-accent' : 'w-1.5 bg-border'
                  }`}
                />
              );
            })}
          </div>
        </div>
      </div>
    </section>
  );
}
