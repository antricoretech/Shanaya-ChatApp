'use client';

import { ArrowUpRight } from 'lucide-react';
import { useEffect, useId, useRef, useState } from 'react';

export const SHANAYA_SOCIAL_LINKS = {
  instagram: 'https://www.instagram.com/shanaya.swim/',
  facebook: 'https://www.facebook.com/profile.php?id=61596014375823',
} as const;

export const QUIET_CHAT_SOCIAL_LINKS = {
  instagram: 'https://www.instagram.com/quiet_chat/',
  facebook: 'https://www.facebook.com/profile.php?id=61587517764155',
} as const;

interface ExpandableSocialPillProps {
  href: string;
  label: string;
  subtitle: string;
  ariaLabel: string;
  icon: React.ReactNode;
  iconClassName?: string;
  iconStyle?: React.CSSProperties;
  compact?: boolean;
}

export function ExpandableSocialPill({
  href,
  label,
  subtitle,
  ariaLabel,
  icon,
  iconClassName = '',
  iconStyle,
  compact = false,
}: ExpandableSocialPillProps) {
  const [open, setOpen] = useState(false);
  const [pinned, setPinned] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);
  const linkId = useId();

  useEffect(() => {
    if (!open) return;
    const onPointerDown = (e: PointerEvent) => {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setOpen(false);
        setPinned(false);
      }
    };
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        setOpen(false);
        setPinned(false);
      }
    };
    document.addEventListener('pointerdown', onPointerDown);
    document.addEventListener('keydown', onKeyDown);
    return () => {
      document.removeEventListener('pointerdown', onPointerDown);
      document.removeEventListener('keydown', onKeyDown);
    };
  }, [open]);

  const sizeClass = compact ? 'h-9 rounded-[11px]' : 'h-12 rounded-[13px]';
  const collapsedW = compact ? 'w-9' : 'w-12';
  const expandedW = compact ? 'w-[144px]' : 'w-[168px]';
  const iconBoxClass = compact ? 'h-[34px] w-[34px] rounded-[9px]' : 'h-[46px] w-[46px] rounded-[12px]';
  const glyphBoxClass = compact ? 'h-[26px] w-[26px] rounded-[7px]' : 'h-[36px] w-[36px] rounded-[10px]';

  return (
    <div
      ref={containerRef}
      data-open={open ? 'true' : 'false'}
      onMouseEnter={() => {
        if (typeof window !== 'undefined' && window.matchMedia?.('(hover: hover)').matches) {
          setOpen(true);
        }
      }}
      onMouseLeave={() => {
        if (!pinned) setOpen(false);
      }}
      onFocus={() => setOpen(true)}
      onBlur={(e) => {
        if (!pinned && !e.currentTarget.contains(e.relatedTarget as Node | null)) {
          setOpen(false);
        }
      }}
      className={`relative flex items-center overflow-hidden border transition-[width,background-color,border-color] duration-250 ease-out motion-reduce:transition-none ${sizeClass} ${
        open
          ? `${expandedW} border-accent bg-raised/75`
          : `${collapsedW} border-border bg-bg`
      }`}
    >
      <button
        type="button"
        aria-label={open ? `Collapse ${label} shortcut` : `Expand ${label} shortcut`}
        aria-expanded={open}
        aria-controls={linkId}
        title={label}
        onClick={() => {
          const next = !open;
          setOpen(next);
          setPinned(next);
        }}
        className={`grid shrink-0 place-items-center p-0.5 focus-visible:outline-none ${iconBoxClass}`}
      >
        <span
          aria-hidden="true"
          className={`grid place-items-center text-white ${glyphBoxClass} ${iconClassName}`}
          style={iconStyle}
        >
          {icon}
        </span>
      </button>

      <a
        id={linkId}
        href={href}
        target="_blank"
        rel="noopener noreferrer"
        aria-label={ariaLabel}
        className={`flex items-center justify-between gap-1 text-text no-underline transition-all duration-200 motion-reduce:transition-none ${
          open
            ? 'pointer-events-auto min-w-0 flex-1 pr-2.5 pl-1 translate-x-0 opacity-100'
            : 'pointer-events-none w-0 min-w-0 overflow-hidden p-0 -translate-x-2 opacity-0'
        }`}
      >
        <span className="min-w-0">
          <strong className={`block truncate font-semibold leading-tight text-text ${compact ? 'text-[11px]' : 'text-xs'}`}>
            {label}
          </strong>
          {!compact && (
            <small className="block truncate text-[10px] leading-tight text-muted">
              {subtitle}
            </small>
          )}
        </span>
        <ArrowUpRight size={compact ? 11 : 13} className="shrink-0 text-accent" />
      </a>
    </div>
  );
}

const INSTAGRAM_ICON = (
  <svg viewBox="0 0 24 24" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="1.9">
    <rect x="3.5" y="3.5" width="17" height="17" rx="5" />
    <circle cx="12" cy="12" r="4" />
    <circle cx="17.5" cy="6.6" r="1" fill="currentColor" stroke="none" />
  </svg>
);

const FACEBOOK_ICON = (
  <svg viewBox="0 0 24 24" className="h-4 w-4" fill="currentColor">
    <path d="M13.5 21v-7.5h2.5l.4-3h-2.9V8.6c0-.9.3-1.5 1.5-1.5h1.6V4.4c-.3 0-1.2-.1-2.3-.1-2.3 0-3.8 1.4-3.8 4v2.2H8v3h2.5V21h3z" />
  </svg>
);

export function SocialLinks({
  className = '',
  compact = false,
  instagramHref = SHANAYA_SOCIAL_LINKS.instagram,
  facebookHref = SHANAYA_SOCIAL_LINKS.facebook,
  instagramSubtitle = '@shanaya.swim',
  facebookSubtitle = 'Official Page',
  brandName = 'Shanaya',
}: {
  className?: string;
  compact?: boolean;
  instagramHref?: string;
  facebookHref?: string;
  instagramSubtitle?: string;
  facebookSubtitle?: string;
  brandName?: string;
}) {
  return (
    <div className={`flex flex-wrap items-center gap-2 ${className}`}>
      <ExpandableSocialPill
        href={instagramHref}
        label="Instagram"
        subtitle={instagramSubtitle}
        ariaLabel={`Follow ${brandName} on Instagram (opens in new tab)`}
        icon={INSTAGRAM_ICON}
        iconStyle={{ background: 'linear-gradient(145deg, #7540be 8%, #d83b79 55%, #ed962e 100%)' }}
        compact={compact}
      />
      <ExpandableSocialPill
        href={facebookHref}
        label="Facebook"
        subtitle={facebookSubtitle}
        ariaLabel={`Follow ${brandName} on Facebook (opens in new tab)`}
        icon={FACEBOOK_ICON}
        iconClassName="bg-[#1877f2]"
        compact={compact}
      />
    </div>
  );
}
