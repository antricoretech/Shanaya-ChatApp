'use client';

import { useMemo, useState } from 'react';
import { Bookmark, Crown, Heart, Image as ImageIcon, Search, Video } from 'lucide-react';
import Link from 'next/link';
import { tiers } from '../../lib/data';
import { usePublicCatalog } from '../../lib/api/use-public-catalog';
import { countUnlocked, useShanaya } from '../../lib/app-context';
import type { Media } from '../../lib/types';
import { AutoScrollRow } from './AutoScrollRow';
import { MediaCard } from './MediaCard';
import { MediaDetailsModal } from './MediaDetailsModal';
import { ReleaseCard } from './ReleaseCard';
import { UsageMeter } from './UsageMeter';
import { useAuth } from '../../lib/auth-context';
import { AccountDiscover } from './account/AccountDiscover';
import { AccountMediaGallery } from './account/AccountMediaGallery';

function DemoMediaGallery() {
  const { state, toggleFavorite } = useShanaya();
  const { media, releases } = usePublicCatalog();
  const [filter, setFilter] = useState('All'); const [search, setSearch] = useState(''); const [tab, setTab] = useState<'all' | 'unlocked' | 'favorites'>('all'); const [selected, setSelected] = useState<Media | null>(null);
  const tier = tiers.find(item => item.name === state.plan)!;
  const photoCount = countUnlocked('photo', state.unlocked); const videoCount = countUnlocked('video', state.unlocked);
  const filtered = useMemo(() => media.filter(item => (filter === 'All' || item.type === (filter === 'Photos' ? 'photo' : 'video'))
    && (tab === 'all' || (tab === 'unlocked' ? state.unlocked.includes(item.id) : state.favorites.includes(item.id)))
    && `${item.title} ${item.collection}`.toLowerCase().includes(search.toLowerCase())), [filter, media, search, state.favorites, state.unlocked, tab]);
  return <div className="space-y-7"><div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between"><div><p className="text-xs tracking-[.2em] text-rose">THE COLLECTION</p><h2 className="mt-2 font-serif text-5xl">Shanaya's Moments</h2><p className="muted mt-2 text-sm">Stories, looks, and little surprises — curated for you.</p></div><Link href="/membership" className="btn btn-outline flex items-center justify-center gap-2"><Crown size={17}/>{state.plan} membership</Link></div>
    <div className="grid gap-4 sm:grid-cols-2"><UsageMeter label="Photo unlocks" used={photoCount} max={tier.photos} icon={<ImageIcon size={19}/>}/><UsageMeter label="Video unlocks" used={videoCount} max={tier.videos} icon={<Video size={19}/>}/></div>
    <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between"><div className="flex flex-wrap gap-2">{['All','Photos','Videos'].map(value => <button key={value} onClick={() => setFilter(value)} className={`chip ${filter === value ? 'active' : 'text-blush'}`}>{value}</button>)}</div><div className="flex flex-wrap gap-2">{(['all','unlocked','favorites'] as const).map(value => <button key={value} onClick={() => setTab(value)} className={`chip capitalize ${tab === value ? 'active' : 'text-blush'}`}>{value}</button>)}</div><div className="relative md:w-56"><Search size={16} className="absolute left-3 top-3.5 text-lavender"/><input value={search} onChange={event => setSearch(event.target.value)} className="input !py-2.5 !pl-9 text-sm" placeholder="Search Moments" aria-label="Search Moments"/></div></div>
    {filtered.length ? <AutoScrollRow>{filtered.map(item => <div key={item.id} className="w-[230px] shrink-0 sm:w-[255px] lg:w-[270px]"><MediaCard item={item} unlocked={state.unlocked.includes(item.id)} favorite={state.favorites.includes(item.id)} onOpen={() => setSelected(item)} onFavorite={() => toggleFavorite(item.id)}/></div>)}</AutoScrollRow> : <div className="panel py-20 text-center"><Bookmark className="mx-auto mb-4 text-lavender"/><p>No Moments match your filters.</p><button className="mt-4 text-blush underline" onClick={() => { setTab('all'); setFilter('All'); setSearch(''); }}>Reset filters</button></div>}
    <MediaDetailsModal item={selected} onClose={() => setSelected(null)}/>
    <section className="space-y-6 border-t border-white/10 pt-8">
      <div>
        <p className="text-xs tracking-[.2em] text-rose">THE RELEASE CALENDAR</p>
        <h2 className="mt-2 font-serif text-4xl">Coming Soon</h2>
      </div>
      <div className="grid gap-5 lg:grid-cols-2 xl:grid-cols-3">
        {releases.map(release => <ReleaseCard key={release.id} release={release}/>)}
      </div>
    </section>
  </div>;
}

export function MediaGallery() {
  const { user, loading } = useAuth();
  if (loading) return <p role="status" className="muted">Checking account…</p>;
  return user ? (
    <div className="space-y-10">
      <AccountMediaGallery />
      <AccountDiscover />
    </div>
  ) : (
    <DemoMediaGallery />
  );
}
