'use client';

import { ArrowUpRight } from 'lucide-react';

export const SHANAYA_SOCIAL_LINKS = {
  instagram: 'https://www.instagram.com/shanaya.swim/',
  facebook: 'https://www.facebook.com/profile.php?id=61596014375823',
} as const;

export function SocialLinks({ className = '' }: { className?: string }) {
  return (
    <div className={`grid grid-cols-2 gap-2.5 ${className}`}>
      <a
        href={SHANAYA_SOCIAL_LINKS.instagram}
        target="_blank"
        rel="noopener noreferrer"
        aria-label="Follow Shanaya on Instagram (opens in new tab)"
        className="group flex min-h-[44px] items-center gap-2.5 rounded-2xl border border-border bg-bg px-3 py-2 text-text transition hover:-translate-y-0.5 hover:border-accent hover:bg-raised/60 active:scale-[0.98]"
      >
        <span
          aria-hidden="true"
          className="grid h-8 w-8 shrink-0 place-items-center rounded-[10px] text-white"
          style={{ background: 'linear-gradient(145deg, #7540be 8%, #d83b79 55%, #ed962e 100%)' }}
        >
          <svg viewBox="0 0 24 24" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="1.9">
            <rect x="3.5" y="3.5" width="17" height="17" rx="5" />
            <circle cx="12" cy="12" r="4" />
            <circle cx="17.5" cy="6.6" r="1" fill="currentColor" stroke="none" />
          </svg>
        </span>
        <span className="min-w-0 flex-1 truncate text-xs font-semibold">Instagram</span>
        <ArrowUpRight size={13} className="shrink-0 text-muted transition group-hover:text-accent" />
      </a>

      <a
        href={SHANAYA_SOCIAL_LINKS.facebook}
        target="_blank"
        rel="noopener noreferrer"
        aria-label="Follow Shanaya on Facebook (opens in new tab)"
        className="group flex min-h-[44px] items-center gap-2.5 rounded-2xl border border-border bg-bg px-3 py-2 text-text transition hover:-translate-y-0.5 hover:border-accent hover:bg-raised/60 active:scale-[0.98]"
      >
        <span
          aria-hidden="true"
          className="grid h-8 w-8 shrink-0 place-items-center rounded-[10px] bg-[#1877f2] text-white"
        >
          <svg viewBox="0 0 24 24" className="h-4 w-4" fill="currentColor">
            <path d="M13.5 21v-7.5h2.5l.4-3h-2.9V8.6c0-.9.3-1.5 1.5-1.5h1.6V4.4c-.3 0-1.2-.1-2.3-.1-2.3 0-3.8 1.4-3.8 4v2.2H8v3h2.5V21h3z" />
          </svg>
        </span>
        <span className="min-w-0 flex-1 truncate text-xs font-semibold">Facebook</span>
        <ArrowUpRight size={13} className="shrink-0 text-muted transition group-hover:text-accent" />
      </a>
    </div>
  );
}
