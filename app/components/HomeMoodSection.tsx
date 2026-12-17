'use client';

import Link from 'next/link';
import { useState } from 'react';
import { ArrowRight, Sparkles } from 'lucide-react';
import { usePersonaProfile } from '../../lib/use-persona-profile';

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
  const [hoveredId, setHoveredId] = useState<string | null>(null);
  const activeTile = tiles.find((t) => t.id === hoveredId) ?? null;

  return (
    <section className="relative overflow-hidden rounded-[24px] sm:rounded-[28px] border border-white/10 bg-gradient-to-br from-[#1f1729] via-[#17121f] to-[#120e19] p-4 shadow-[0_24px_70px_rgba(0,0,0,0.45)] sm:p-6">
      <div className="pointer-events-none absolute -left-24 top-1/2 h-64 w-64 -translate-y-1/2 rounded-full bg-[#C77D96]/12 blur-3xl" />
      <div className="pointer-events-none absolute -right-20 -bottom-20 h-64 w-64 rounded-full bg-[#D5AE78]/10 blur-3xl" />

      <div className="relative z-10 grid gap-4 sm:gap-5 lg:grid-cols-[0.82fr_1.48fr] lg:items-center">
        {/* Left: Shanaya's Live Note + Dynamic Mood Readout */}
        <div className="space-y-3 sm:space-y-4">
          <div className="inline-flex items-center gap-1.5 rounded-full border border-champagne/30 bg-champagne/10 px-2.5 py-0.5 sm:px-3 sm:py-1 text-[10px] sm:text-[11px] font-medium tracking-wider text-champagne">
            <Sparkles size={12} />
            <span>SHANAYA&apos;S NOTE</span>
          </div>

          <div>
            <h3 className="font-serif text-2xl leading-tight text-ivory sm:text-4xl">
              What&apos;s your vibe <em className="text-blush">tonight?</em>
            </h3>
            <p className="mt-1 sm:mt-2 text-xs leading-5 text-lavender/85 sm:text-sm">
              {activeTile
                ? `${activeTile.emoji} ${activeTile.label} — ${activeTile.hint}`
                : 'Tap any mood card to jump straight into chat.'}
            </p>
          </div>

          {/* Minimalist Audio-Wave Quote Strip */}
          <div className="flex items-start gap-3 rounded-2xl border border-white/10 bg-white/[0.03] p-3 sm:p-3.5 backdrop-blur-md">
            <div className="relative shrink-0">
              <img
                src="/shanaya-portrait.jpg"
                alt={personaProfile.display_name}
                className="h-10 w-10 rounded-full border border-rose/50 object-cover"
              />
              <span className="absolute -bottom-0.5 -right-0.5 h-2.5 w-2.5 rounded-full border-2 border-[#17121f] bg-emerald-400" />
            </div>
            <div className="min-w-0 flex-1">
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs font-semibold text-ivory">{personaProfile.display_name}</span>
                <span className="inline-flex h-3 items-end gap-0.5" aria-hidden="true">
                  <span className="h-2 w-0.5 animate-pulse rounded-full bg-rose" />
                  <span className="h-3 w-0.5 animate-pulse rounded-full bg-blush [animation-delay:150ms]" />
                  <span className="h-1.5 w-0.5 animate-pulse rounded-full bg-champagne [animation-delay:300ms]" />
                  <span className="h-2.5 w-0.5 animate-pulse rounded-full bg-rose [animation-delay:450ms]" />
                </span>
              </div>
              <p className="mt-1 text-xs italic leading-5 text-[#dfd0de]">
                &ldquo;{personaProfile.opening_line}&rdquo;
              </p>
            </div>
          </div>
        </div>

        {/* Right: Image-Free Gen-Z Neon-Glass Bento Vibe Deck */}
        <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-3 sm:gap-3">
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
                className={`group relative flex flex-col justify-between overflow-hidden rounded-2xl border border-white/10 bg-[#1e1727]/80 p-3 backdrop-blur-md transition-all duration-300 active:scale-[0.98] sm:hover:-translate-y-1 sm:p-4 ${meta.ring}`}
              >
                {/* Soft ambient corner glow */}
                <div
                  className={`pointer-events-none absolute -right-5 -top-5 h-20 w-20 rounded-full ${meta.glow} blur-2xl transition-opacity duration-300 group-hover:opacity-100 opacity-60`}
                />

                {/* Top row: Glowing Emoji + Micro Tag */}
                <div className="relative z-10 flex items-center justify-between gap-1.5">
                  <span className="relative grid h-8 w-8 sm:h-9 sm:w-9 place-items-center rounded-xl border border-white/10 bg-white/[0.05] text-base sm:text-lg transition-transform duration-300 group-hover:scale-110">
                    {tile.emoji}
                  </span>
                  <span className="rounded-full border border-white/10 bg-white/[0.04] px-2 py-0.5 text-[9px] font-semibold tracking-[0.12em] text-lavender/90">
                    {meta.tag}
                  </span>
                </div>

                {/* Bottom row: Title + Hint + Touch-visible Arrow */}
                <div className="relative z-10 mt-2.5 sm:mt-4">
                  <p className="text-[13px] sm:text-sm font-semibold leading-snug text-ivory">{tile.label}</p>
                  <div className="mt-0.5 sm:mt-1 flex items-center justify-between gap-1">
                    <p className="line-clamp-1 text-[11px] text-lavender/80">{tile.hint}</p>
                    <ArrowRight
                      size={12}
                      className="shrink-0 text-blush/80 sm:-translate-x-1 sm:opacity-0 transition-all duration-300 sm:group-hover:translate-x-0 sm:group-hover:opacity-100"
                    />
                  </div>
                </div>
              </Link>
            );
          })}
        </div>
      </div>
    </section>
  );
}
