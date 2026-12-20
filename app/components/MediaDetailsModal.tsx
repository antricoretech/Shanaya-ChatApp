'use client';

import { useRouter } from 'next/navigation';
import { ArrowRight, CheckCircle2, Heart, LockKeyhole } from 'lucide-react';
import { tiers } from '../../lib/data';
import { countUnlocked, useShanaya } from '../../lib/app-context';
import { canUnlock } from '../../lib/state';
import type { Media } from '../../lib/types';
import { Modal } from './Modal';

export function MediaDetailsModal({ item, onClose }: { item: Media | null; onClose: () => void }) {
  const { state, toggleFavorite, unlockMedia, showToast } = useShanaya();
  const router = useRouter();
  const tier = tiers.find(candidate => candidate.name === state.plan)!;
  const decision = item ? canUnlock(item, state) : null;
  const unlock = () => {
    if (!item || !decision) return;
    if (!decision.allowed && decision.reason !== 'already-unlocked') {
      showToast(decision.reason === 'quota' ? 'Guest preview limit reached. Sign in to unlock more.' : `${item.tier} membership required.`);
      onClose(); router.push('/membership'); return;
    }
    if (unlockMedia(item)) onClose();
  };
  return <Modal open={item !== null} title="Media details" onClose={onClose} className="max-w-3xl overflow-hidden" labelledBy="media-modal-title">{item && <div className="grid sm:grid-cols-[0.95fr_1.05fr]"><div className="relative aspect-[4/5] max-h-[380px] w-full overflow-hidden bg-[#17131E] sm:max-h-none sm:h-full"><img src={item.image} alt={item.title} className="h-full w-full object-cover object-top"/><div className="absolute inset-0 bg-gradient-to-t from-[#241c2b] via-transparent to-transparent sm:bg-gradient-to-r sm:from-transparent sm:to-[#241c2b]/40"/><button type="button" aria-label={state.favorites.includes(item.id) ? 'Remove from favourites' : 'Add to favourites'} aria-pressed={state.favorites.includes(item.id)} onClick={() => toggleFavorite(item.id)} className={`absolute left-3.5 top-3.5 z-10 grid h-10 w-10 place-items-center rounded-full border backdrop-blur-md transition active:scale-95 ${state.favorites.includes(item.id) ? 'border-rose-400/60 bg-rose-500/80 text-white' : 'border-white/20 bg-black/45 text-white hover:bg-black/65'}`}><Heart size={18} fill={state.favorites.includes(item.id) ? 'currentColor' : 'none'}/></button><div className="absolute bottom-4 left-5 sm:hidden"><span className="rounded-full border border-[#76566f] bg-[#17131E]/80 px-3 py-1 text-xs text-blush backdrop-blur-sm">{item.collection}</span><h2 className="mt-2 font-serif text-3xl text-ivory">{item.title}</h2></div></div><div className="flex flex-col justify-between space-y-5 p-6 sm:p-7"><div className="space-y-4"><div className="hidden sm:block"><span className="rounded-full border border-[#76566f] px-3 py-1 text-xs text-blush">{item.collection}</span><h2 id="media-modal-title" className="mt-3 font-serif text-4xl">{item.title}</h2></div><div className="flex items-center gap-3 text-sm text-lavender"><span className="capitalize">{item.type}</span><span>·</span><span>{item.tier}</span>{item.duration && <span>· {item.duration}</span>}</div><p className="muted text-sm leading-relaxed">{item.description}</p><div className="rounded-2xl border border-white/10 bg-charcoal p-4 text-sm">{state.unlocked.includes(item.id) ? <span className="flex items-center gap-2 text-[#a4d7b9]"><CheckCircle2 size={18}/> Unlocked in this browser. Sign in to unlock full media across devices.</span> : <><p className="flex items-center gap-2"><LockKeyhole size={17} className="text-rose"/> Unlock this {item.type} with 1 {item.type} credit</p><p className="muted mt-2">{decision?.allowed ? `${item.type === 'photo' ? Math.max(0, tier.photos - countUnlocked('photo', state.unlocked)) : Math.max(0, tier.videos - countUnlocked('video', state.unlocked))} credits remaining on ${state.plan}.` : decision?.reason === 'plan' ? `Requires ${item.tier} or higher.` : decision?.reason === 'quota' ? 'Guest preview limit reached. Sign in to unlock more.' : 'Already unlocked.'}</p></>}</div></div>{!state.unlocked.includes(item.id) && <div className="pt-2"><button onClick={unlock} className="btn btn-primary flex w-full items-center justify-center gap-2 whitespace-nowrap">{decision?.allowed ? 'Unlock with 1 credit' : 'View memberships'} <ArrowRight size={17} className="shrink-0"/></button></div>}</div></div>}</Modal>;
}
