'use client';

import { useEffect, useRef, useState } from 'react';

export function AutoScrollRow({
  children,
  className = '',
  speed = 0.65,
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
            if (el.scrollLeft + step >= maxScroll) {
              el.scrollLeft = 0;
            } else {
              el.scrollLeft += step;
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
      className={`scrollbar flex gap-4 overflow-x-auto pb-2 ${className}`}
    >
      {children}
    </div>
  );
}
