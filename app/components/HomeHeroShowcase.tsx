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
    <section className="relative overflow-hidden rounded-[22px] sm:rounded-[24px] border border-border bg-gradient-to-br from-raised via-surface to-bg p-4 shadow-glow sm:p-5 lg:p-6">
      <div className="pointer-events-none absolute -right-16 -top-16 h-72 w-72 rounded-full bg-accent/15 blur-3xl" />
      <div className="pointer-events-none absolute -bottom-20 left-1/3 h-64 w-64 rounded-full bg-champagne/10 blur-3xl" />

      <div className="relative z-10 grid items-center gap-5 sm:gap-6 md:grid-cols-[1.08fr_0.92fr] xl:grid-cols-1 min-[1380px]:grid-cols-[1.08fr_0.92fr]">
        {/* Left on desktop, Second on mobile: Editorial Copy + Primary Actions */}
        <div className="order-2 min-w-0 space-y-2.5 sm:space-y-3.5 md:order-1 xl:order-2 min-[1380px]:order-1">
          <div className="flex flex-wrap items-center gap-2">
            <span className="inline-flex items-center gap-1.5 rounded-full border border-border bg-surface/80 px-2.5 py-0.5 sm:px-3 sm:py-1 text-[11px] font-medium text-text">
              <Sparkles size={12} className="text-accent" />
              {personaProfile.city} · Resort Wear Designer
            </span>
            <span className="hidden sm:inline-block rounded-full border border-border bg-surface/70 px-3 py-1 text-[11px] font-medium text-accent">
              {badgeText}
            </span>
          </div>

          <h2 className="font-serif text-[28px] leading-[1.06] text-text sm:text-4xl xl:text-[44px]">
            Your private world,
            <br />
            <em className="text-accent">
              warm &amp; unhurried.
            </em>
          </h2>

          <p className="max-w-md text-xs leading-5 text-muted sm:text-sm sm:leading-6">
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
          className="order-1 flex min-w-0 flex-col items-center gap-2.5 md:order-2 xl:order-1 min-[1380px]:order-2"
          onMouseEnter={() => setPaused(true)}
          onMouseLeave={() => setPaused(false)}
          onFocus={() => setPaused(true)}
          onBlur={() => setPaused(false)}
        >
          <div className="relative flex h-[240px] w-full max-w-[300px] items-center justify-center [perspective:1200px] sm:h-[300px] sm:max-w-[360px] 2xl:h-[340px] 2xl:max-w-[400px]">
            {SHANAYA_LOOKS.map((card, idx) => {
              const isActive = idx === activeIndex;
              const isPrev = idx === prevIndex;
              const isNext = idx === nextIndex;

              let slotClass =
                'pointer-events-none scale-75 opacity-0 translate-x-0 z-0 [transform:rotateY(20deg)]';
              if (isActive) {
                slotClass =
                  'z-20 scale-100 opacity-100 translate-x-0 rotate-0 shadow-2xl ring-1 ring-accent/30';
              } else if (isPrev) {
                slotClass =
                  'z-10 -translate-x-14 sm:-translate-x-20 2xl:-translate-x-24 scale-[0.82] opacity-80 -rotate-[9deg] hover:opacity-95 sm:hover:-translate-x-20 2xl:hover:-translate-x-24 cursor-pointer';
              } else if (isNext) {
                slotClass =
                  'z-10 translate-x-14 sm:translate-x-20 2xl:translate-x-24 scale-[0.82] opacity-80 rotate-[9deg] hover:opacity-95 sm:hover:translate-x-20 2xl:hover:translate-x-24 cursor-pointer';
              }

              return (
                <div
                  key={card.src}
                  onClick={() => {
                    if (!isActive) setActiveIndex(idx);
                  }}
                  className={`absolute w-[156px] sm:w-[184px] 2xl:w-52 overflow-hidden rounded-[20px] sm:rounded-[22px] border border-border bg-surface p-1.5 transition-all duration-700 ease-out ${slotClass}`}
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
                      <p className="truncate font-serif text-[13px] font-semibold leading-tight text-text sm:text-base">
                        {card.title}
                      </p>
                      <p className="mt-0.5 truncate text-[10px] text-muted">{card.subtitle}</p>
                    </div>
                    {isActive && (
                      <Link
                        href={`/chat?prompt=${encodeURIComponent(card.prompt)}`}
                        className="shrink-0 rounded-full bg-selected px-2 py-1 text-[10px] font-semibold text-accent transition hover:bg-accent hover:text-on-accent sm:px-2.5"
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
              className="flex h-9 w-9 items-center justify-center rounded-full border border-border bg-surface text-muted transition hover:border-accent hover:text-text sm:h-7 sm:w-7"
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
                    idx === activeIndex ? 'w-5 bg-accent' : 'w-1.5 bg-border hover:bg-muted'
                  }`}
                />
              ))}
            </div>
            <button
              type="button"
              aria-label="Next look"
              onClick={() => setActiveIndex(nextIndex)}
              className="flex h-9 w-9 items-center justify-center rounded-full border border-border bg-surface text-muted transition hover:border-accent hover:text-text sm:h-7 sm:w-7"
            >
              <ChevronRight size={14} />
            </button>
          </div>
        </div>
      </div>
    </section>
  );
}
