'use client';

import { Check, Heart, Image as ImageIcon, LockKeyhole, Play } from 'lucide-react';
import type { Media } from '../../lib/types';

export function MediaCard({ item, unlocked, favorite, onOpen, onFavorite }: { item: Media; unlocked: boolean; favorite: boolean; onOpen: () => void; onFavorite: () => void }) {
  return (
    <article className="group overflow-hidden rounded-[22px] border border-border bg-surface shadow-sm transition hover:border-accent/50">
      <div className="cover relative aspect-[4/4.2] bg-raised">
        <button
          type="button"
          onClick={onOpen}
          onKeyDown={event => {
            if (event.key === ' ' || event.key === 'Spacebar') {
              event.preventDefault();
              onOpen();
            }
          }}
          aria-label={`View ${item.title}`}
          className="absolute inset-0 z-[1] h-full w-full rounded-none focus-visible:outline focus-visible:outline-2 focus-visible:outline-accent"
        >
          <img
            src={item.image}
            alt={`Editorial preview for ${item.title}`}
            loading="eager"
            decoding="async"
            className="h-full w-full object-cover object-top"
          />
        </button>
        <div
          aria-hidden="true"
          className="pointer-events-none absolute left-3 top-3 z-10 flex items-center gap-1.5 rounded-full bg-[#17131E]/75 px-2.5 py-1 text-[10px] font-medium text-white backdrop-blur-sm"
        >
          {item.type === 'video' ? <Play size={12} /> : <ImageIcon size={12} />}
          <span>{item.type === 'video' ? 'VIDEO' : 'PHOTO'}</span>
        </div>
        <button
          onClick={onFavorite}
          aria-label={favorite ? 'Remove favourite' : 'Add favourite'}
          aria-pressed={favorite}
          className="absolute right-3 top-3 z-10 rounded-full bg-[#17131E]/75 p-2 text-[#F2A7C3] backdrop-blur-sm transition hover:bg-[#17131E]/90"
        >
          <Heart size={16} fill={favorite ? 'currentColor' : 'none'} />
        </button>
        <div className="pointer-events-none absolute bottom-3 left-3 z-10">
          {unlocked ? (
            <span className="flex items-center gap-1 rounded-full bg-[#1B4332]/90 px-2.5 py-1 text-[10px] font-medium text-[#D8F3DC] backdrop-blur-sm">
              <Check size={12} /> UNLOCKED
            </span>
          ) : (
            <span className="flex items-center gap-1 rounded-full bg-[#17131E]/75 px-2.5 py-1 text-[10px] font-medium text-[#F5C2D6] backdrop-blur-sm">
              <LockKeyhole size={12} />
              {item.tier}
            </span>
          )}
        </div>
      </div>
      <button
        onClick={onOpen}
        onKeyDown={event => {
          if (event.key === ' ' || event.key === 'Spacebar') {
            event.preventDefault();
            onOpen();
          }
        }}
        className="w-full p-3 text-left sm:p-3.5"
      >
        <h3 className="truncate font-serif text-lg font-medium leading-tight text-text sm:text-xl">
          {item.title}
        </h3>
        <p className="muted mt-1 truncate text-xs">
          {item.collection}
          {item.duration ? ` · ${item.duration}` : ''}
        </p>
      </button>
    </article>
  );
}
