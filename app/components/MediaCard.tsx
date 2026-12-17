'use client';

import { Check, Heart, Image as ImageIcon, LockKeyhole, Play } from 'lucide-react';
import type { Media } from '../../lib/types';

export function MediaCard({ item, unlocked, favorite, onOpen, onFavorite }: { item: Media; unlocked: boolean; favorite: boolean; onOpen: () => void; onFavorite: () => void }) {
  return <article className="group overflow-hidden rounded-[22px] border border-white/10 bg-[#241e2b] transition hover:border-rose/40"><div className="cover relative aspect-[4/4.7] bg-plum">
    <button type="button" onClick={onOpen} onKeyDown={event => { if (event.key === ' ' || event.key === 'Spacebar') { event.preventDefault(); onOpen(); } }} aria-label={`View ${item.title}`} className="absolute inset-0 z-[1] h-full w-full rounded-none focus-visible:outline focus-visible:outline-2 focus-visible:outline-blush"><img src={item.image} alt={`Editorial preview for ${item.title}`} loading="lazy" className="h-full w-full object-cover object-top"/></button>
    <div aria-hidden="true" className="pointer-events-none absolute left-3 top-3 z-10 flex items-center gap-2 rounded-full bg-midnight/80 px-2.5 py-1 text-[10px] text-ivory">{item.type === 'video' ? <Play size={12}/> : <ImageIcon size={12}/>} {item.type === 'video' ? 'VIDEO' : 'PHOTO'}</div>
    <button onClick={onFavorite} aria-label={favorite ? 'Remove favourite' : 'Add favourite'} aria-pressed={favorite} className="absolute right-3 top-3 z-10 rounded-full bg-midnight/80 p-2 text-blush"><Heart size={17} fill={favorite ? 'currentColor' : 'none'}/></button>
    <div className="pointer-events-none absolute bottom-3 left-3 z-10">{unlocked ? <span className="flex items-center gap-1 rounded-full bg-[#244a3a]/90 px-2.5 py-1 text-[10px] text-[#c1f0d1]"><Check size={12}/> UNLOCKED</span> : <span className="flex items-center gap-1 rounded-full bg-midnight/80 px-2.5 py-1 text-[10px] text-blush"><LockKeyhole size={12}/>{item.tier}</span>}</div>
  </div><button onClick={onOpen} onKeyDown={event => { if (event.key === ' ' || event.key === 'Spacebar') { event.preventDefault(); onOpen(); } }} className="w-full p-4 text-left"><h3 className="font-serif text-2xl leading-tight">{item.title}</h3><p className="muted mt-1 text-xs">{item.collection}{item.duration ? ` · ${item.duration}` : ''}</p></button></article>;
}
