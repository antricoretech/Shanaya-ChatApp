'use client';

import { useEffect, useRef, useState } from 'react';

export function AutoScrollRow({
  children,
  className = '',
  speed = 0.75,
}: {
  children: React.ReactNode;
  className?: string;
  speed?: number;
}) {
  const rowRef = useRef<HTMLDivElement | null>(null);
  const [paused, setPaused] = useState(false);

  useEffect(() => {
    if (paused) return;
    if (typeof window === 'undefined') return;
    if (window.matchMedia?.('(prefers-reduced-motion: reduce)').matches) return;

    let rafId = 0;
    let accum = 0;

    const tick = () => {
      const el = rowRef.current;
      if (el) {
        const maxScroll = el.scrollWidth - el.clientWidth;
        if (maxScroll > 4) {
          accum += speed;
          if (accum >= 1) {
            const step = Math.floor(accum);
            accum -= step;
            el.scrollLeft += step;

            const first = el.firstElementChild as HTMLElement | null;
            if (first) {
              const gap = parseFloat(window.getComputedStyle(el).columnGap || '16') || 16;
              const stride = first.offsetWidth + gap;
              if (stride > 0 && el.scrollLeft >= stride) {
                el.appendChild(first);
                el.scrollLeft -= stride;
              }
            }
          }
        }
      }
      rafId = window.requestAnimationFrame(tick);
    };

    rafId = window.requestAnimationFrame(tick);
    return () => window.cancelAnimationFrame(rafId);
  }, [paused, speed]);

  return (
    <div
      ref={rowRef}
      onMouseEnter={() => setPaused(true)}
      onMouseLeave={() => setPaused(false)}
      onTouchStart={() => setPaused(true)}
      onTouchEnd={() => setPaused(false)}
      onFocusCapture={() => setPaused(true)}
      onBlurCapture={() => setPaused(false)}
      className={`flex gap-4 overflow-x-auto pb-1 [scrollbar-width:none] [-ms-overflow-style:none] [&::-webkit-scrollbar]:hidden ${className}`}
    >
      {children}
    </div>
  );
}
