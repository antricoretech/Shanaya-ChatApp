'use client';

import { ArrowUpRight } from 'lucide-react';
import { useEffect, useId, useRef, useState } from 'react';

export const QUIET_CHAT_PLAY_STORE_URL =
  'https://play.google.com/store/apps/details?id=com.quietchat.video.live';

export function AppPromotionPill() {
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
      className={`relative flex h-12 items-center overflow-hidden rounded-[13px] border transition-[width,background-color,border-color] duration-250 ease-out motion-reduce:transition-none ${
        open
          ? 'w-[196px] border-accent bg-raised/75'
          : 'w-12 border-border bg-bg'
      }`}
    >
      <button
        type="button"
        aria-label={open ? 'Collapse Quiet Chat app shortcut' : 'Expand Quiet Chat app shortcut'}
        aria-expanded={open}
        aria-controls={linkId}
        title="Explore Quiet Chat"
        onClick={() => {
          const next = !open;
          setOpen(next);
          setPinned(next);
        }}
        className="grid h-[46px] w-[46px] shrink-0 place-items-center rounded-[12px] p-1 focus-visible:outline-none"
      >
        <img
          src="/quietchat-icon.png"
          alt="Quiet Chat"
          width={38}
          height={38}
          className="h-[38px] w-[38px] rounded-[10px] object-cover"
        />
      </button>

      <a
        id={linkId}
        href={QUIET_CHAT_PLAY_STORE_URL}
        target="_blank"
        rel="noopener noreferrer"
        tabIndex={open ? 0 : -1}
        aria-hidden={!open}
        aria-label="Quiet Chat on Google Play (opens in new tab)"
        className={`flex h-11 items-center justify-between gap-1.5 text-text no-underline transition-all duration-200 motion-reduce:transition-none ${
          open ? 'pointer-events-auto min-w-[144px] flex-1 pr-2.5 pl-1 translate-x-0 opacity-100' : 'pointer-events-none w-0 min-w-0 overflow-hidden p-0 -translate-x-2 opacity-0'
        }`}
      >
        <span className="min-w-0">
          <strong className="block truncate text-xs font-semibold leading-tight text-text">
            Quiet Chat
          </strong>
          <small className="block truncate text-[10px] leading-tight text-muted">
            Google Play · Android
          </small>
        </span>
        <ArrowUpRight size={13} className="shrink-0 text-accent" />
      </a>
    </div>
  );
}
