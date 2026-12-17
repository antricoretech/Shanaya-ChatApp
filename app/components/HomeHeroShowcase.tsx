'use client';

import Image from 'next/image';
import Link from 'next/link';
import { useEffect, useState } from 'react';
import { ArrowRight, ChevronLeft, ChevronRight, Sparkles } from 'lucide-react';
import { usePersonaProfile } from '../../lib/use-persona-profile';

interface HomeHeroShowcaseProps {
  badgeText: string;
  greetingLine: string;
  ctaLabel: string;
}

interface LookCard {
  src: string;
  title: string;
  subtitle: string;
  prompt: string;
}

const SHANAYA_LOOKS: LookCard[] = [
  {
    src: '/shanaya-home-1.jpg',
    title: 'Delhi Studio',
    subtitle: 'Sunlit Morning · Resort Wear',
    prompt: 'Good morning Shanaya! What are you sketching at your Delhi studio today?',
  },
  {
    src: '/shanaya-home-2.jpg',
    title: 'South Delhi Café',
    subtitle: 'Playful & Teasing',
    prompt: 'You look so cute at the cafe—kya order kiya mere bina?',
  },
  {
    src: '/shanaya-home-3.jpg',
    title: 'Aquatic Fashion',
    subtitle: 'Luxury Swimwear · Candid',
    prompt: 'Show me the luxury bikini & resort wear pieces you are designing!',
  },
  {
    src: '/shanaya-home-4.jpg',
    title: 'Late-Night Noir',
    subtitle: 'After Hours · Private Chat',
    prompt: 'Everyone is asleep... stay up with me tonight and talk softly.',
  },
  {
    src: '/shanaya-home-5.jpg',
    title: 'Resort Getaway',
    subtitle: 'Poolside · Aquatic Luxury',
    prompt: 'That poolside resort look is stunning—tell me about this swimwear line!',
  },
  {
    src: '/shanaya-portrait.jpg',
    title: 'Shanaya, 22',
    subtitle: 'Delhi · Resort Wear Designer',
    prompt: 'hey... had a long day, just want to unwind with you right now.',
  },
];

export function HomeHeroShowcase({ badgeText, greetingLine, ctaLabel }: HomeHeroShowcaseProps) {
  const personaProfile = usePersonaProfile();
  const [activeIndex, setActiveIndex] = useState(0);
  const [paused, setPaused] = useState(false);

  useEffect(() => {
    if (paused) return;
    const timer = setInterval(() => {
      setActiveIndex((prev) => (prev + 1) % SHANAYA_LOOKS.length);
    }, 3500);
    return () => clearInterval(timer);
  }, [paused]);

  const count = SHANAYA_LOOKS.length;
  const prevIndex = (activeIndex - 1 + count) % count;
  const nextIndex = (activeIndex + 1) % count;

  return (
    <section className="relative overflow-hidden rounded-[24px] sm:rounded-[28px] border border-white/10 bg-gradient-to-br from-[#4f2c44] via-[#2b1d36] to-[#16111d] p-4 shadow-glow sm:p-9">
      <div className="pointer-events-none absolute -right-16 -top-16 h-72 w-72 rounded-full bg-rose/20 blur-3xl animate-pulse" />
      <div className="pointer-events-none absolute -bottom-20 left-1/3 h-64 w-64 rounded-full bg-champagne/10 blur-3xl" />

      <div className="relative z-10 grid items-center gap-4 sm:gap-8 lg:grid-cols-[1.1fr_1fr]">
        {/* Left on desktop, Second on mobile: GenZ Editorial Copy + Quick Mood Launchers */}
        <div className="order-2 space-y-3 sm:space-y-5 lg:order-1">
          <div className="flex flex-wrap items-center gap-2">
            <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-400/30 bg-emerald-500/10 px-2.5 py-0.5 sm:px-3 sm:py-1 text-[11px] font-medium text-emerald-300">
              <span className="h-1.5 w-1.5 rounded-full bg-emerald-400 animate-ping" />
              Online · {personaProfile.city}
            </span>
            <span className="hidden sm:inline-block rounded-full border border-white/15 bg-white/5 px-3 py-1 text-[11px] text-blush">
              {badgeText}
            </span>
          </div>

          <h2 className="font-serif text-[28px] leading-[1.06] text-ivory sm:text-5xl xl:text-6xl">
            Your safe space,
            <br />
            <em className="bg-gradient-to-r from-blush via-rose to-champagne bg-clip-text text-transparent">
              with a playful spark.
            </em>
          </h2>

          <p className="max-w-md text-xs leading-5 text-[#e0d1df] sm:text-sm sm:leading-6">
            {greetingLine} &ldquo;{personaProfile.tagline}&rdquo; — {personaProfile.display_name}, {personaProfile.age}.
          </p>

          <div className="grid grid-cols-2 gap-2.5 pt-0.5 sm:flex sm:flex-wrap sm:items-center sm:gap-3">
            <Link href="/chat" className="btn btn-primary inline-flex min-h-[44px] items-center justify-center gap-1.5 !px-3.5 !py-2.5 text-xs font-semibold sm:!px-5 sm:!py-3 sm:text-sm">
              {ctaLabel} <ArrowRight size={15} />
            </Link>
            <Link href="/moments" className="btn btn-outline inline-flex min-h-[44px] items-center justify-center gap-1.5 !px-3.5 !py-2.5 text-xs font-semibold sm:!px-5 sm:!py-3 sm:text-sm">
              <Sparkles size={14} /> Moments
            </Link>
          </div>
        </div>

        {/* Right on desktop, First (above the fold) on mobile: Interactive Auto-Flipping 3D Card Deck */}
        <div
          className="order-1 flex flex-col items-center gap-2.5 lg:order-2"
          onMouseEnter={() => setPaused(true)}
          onMouseLeave={() => setPaused(false)}
          onFocus={() => setPaused(true)}
          onBlur={() => setPaused(false)}
        >
          <div className="relative flex h-[250px] w-full max-w-[320px] items-center justify-center [perspective:1200px] sm:h-[340px] sm:max-w-[400px]">
            {SHANAYA_LOOKS.map((card, idx) => {
              const isActive = idx === activeIndex;
              const isPrev = idx === prevIndex;
              const isNext = idx === nextIndex;

              let slotClass =
                'pointer-events-none scale-75 opacity-0 translate-x-0 z-0 [transform:rotateY(20deg)]';
              if (isActive) {
                slotClass =
                  'z-20 scale-100 opacity-100 translate-x-0 rotate-0 shadow-[0_24px_60px_rgba(0,0,0,0.75)] ring-1 ring-white/20';
              } else if (isPrev) {
                slotClass =
                  'z-10 -translate-x-16 sm:-translate-x-24 scale-[0.82] opacity-75 -rotate-[9deg] hover:opacity-95 sm:hover:-translate-x-24 cursor-pointer';
              } else if (isNext) {
                slotClass =
                  'z-10 translate-x-16 sm:translate-x-24 scale-[0.82] opacity-75 rotate-[9deg] hover:opacity-95 sm:hover:translate-x-24 cursor-pointer';
              }

              return (
                <div
                  key={card.src}
                  onClick={() => {
                    if (!isActive) setActiveIndex(idx);
                  }}
                  className={`absolute w-[168px] sm:w-52 overflow-hidden rounded-[20px] sm:rounded-[22px] border border-rose/35 bg-[#1e1726] p-1.5 transition-all duration-700 ease-out ${slotClass}`}
                >
                  <Image
                    src={card.src}
                    alt={`Shanaya — ${card.title}`}
                    width={360}
                    height={480}
                    sizes="(max-width: 640px) 168px, 208px"
                    priority={idx === 0 || isActive}
                    className="aspect-[3/4] w-full rounded-xl sm:rounded-2xl object-cover object-top"
                  />
                  <div className="flex items-center justify-between gap-1.5 px-1.5 py-1.5 sm:px-2 sm:py-2">
                    <div className="min-w-0">
                      <p className="truncate font-serif text-[13px] font-semibold leading-tight text-ivory sm:text-base">
                        {card.title}
                      </p>
                      <p className="mt-0.5 truncate text-[10px] text-blush/90">{card.subtitle}</p>
                    </div>
                    {isActive && (
                      <Link
                        href={`/chat?prompt=${encodeURIComponent(card.prompt)}`}
                        className="shrink-0 rounded-full bg-rose/20 px-2 py-1 text-[10px] font-medium text-blush transition hover:bg-rose hover:text-midnight sm:px-2.5"
                      >
                        Chat →
                      </Link>
                    )}
                  </div>
                </div>
              );
            })}
          </div>

          {/* Deck Controls & Dots */}
          <div className="flex items-center gap-2.5">
            <button
              type="button"
              aria-label="Previous look"
              onClick={() => setActiveIndex(prevIndex)}
              className="flex h-9 w-9 items-center justify-center rounded-full border border-white/10 bg-charcoal/80 text-lavender transition hover:border-rose/40 hover:text-ivory sm:h-7 sm:w-7"
            >
              <ChevronLeft size={14} />
            </button>
            <div className="flex items-center gap-1.5">
              {SHANAYA_LOOKS.map((look, idx) => (
                <button
                  key={look.src}
                  type="button"
                  aria-label={`Show ${look.title}`}
                  onClick={() => setActiveIndex(idx)}
                  className={`h-1.5 rounded-full transition-all duration-300 ${
                    idx === activeIndex ? 'w-5 bg-rose' : 'w-1.5 bg-white/25 hover:bg-white/50'
                  }`}
                />
              ))}
            </div>
            <button
              type="button"
              aria-label="Next look"
              onClick={() => setActiveIndex(nextIndex)}
              className="flex h-9 w-9 items-center justify-center rounded-full border border-white/10 bg-charcoal/80 text-lavender transition hover:border-rose/40 hover:text-ivory sm:h-7 sm:w-7"
            >
              <ChevronRight size={14} />
            </button>
          </div>
        </div>
      </div>
    </section>
  );
}
