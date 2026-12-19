'use client';

import { useEffect, useMemo, useRef, useState } from 'react';
import { Bookmark, Crown, Image as ImageIcon, MessageCircle, Search, Sparkles, X } from 'lucide-react';
import Link from 'next/link';
import { useAuth } from '../../../lib/auth-context';
import { trackEvent } from '../../../lib/analytics';
import type { GeneratedChatPhoto, MediaRecord } from '../../../lib/api/catalog-client';
import type { MediaUnlock } from '../../../lib/api/membership-client';
import { AutoScrollRow } from '../AutoScrollRow';
import { MediaCard } from '../MediaCard';
import { AccountMediaModal } from './AccountMediaModal';

export function AccountMediaGallery() {
  const { transport } = useAuth();
  const [items, setItems] = useState<MediaRecord[]>([]);
  const [contentPacks, setContentPacks] = useState<{ id: string; title: string; description: string; credit_price: number; media_ids: string[]; is_unlocked: boolean }[]>([]);
  const [chatPhotos, setChatPhotos] = useState<GeneratedChatPhoto[]>([]);
  const [filter, setFilter] = useState('All');
  const [search, setSearch] = useState('');
  const [tab, setTab] = useState<'all' | 'favorites' | 'generated'>('all');
  const [selected, setSelected] = useState<MediaRecord | null>(null);
  const [lightboxPhoto, setLightboxPhoto] = useState<GeneratedChatPhoto | null>(null);
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [error, setError] = useState('');
  const requestedMedia = useRef('');
  const load = async () => {
    setLoading(true); setError('');
    try {
      const mediaPath = `/media${tab === 'favorites' ? '?favorites=true' : ''}`;
      const [mediaRes, genRes, packsRes] = await Promise.allSettled([
        transport.request<MediaRecord[]>(mediaPath),
        transport.request<GeneratedChatPhoto[]>('/media/generated'),
        transport.request<{ items: { id: string; title: string; description: string; credit_price: number; media_ids: string[]; is_unlocked: boolean }[] }>('/credits/content-packs'),
      ]);
      if (mediaRes.status === 'fulfilled') setItems(mediaRes.value);
      else throw mediaRes.reason;
      if (genRes.status === 'fulfilled' && Array.isArray(genRes.value)) setChatPhotos(genRes.value);
      if (packsRes.status === 'fulfilled' && Array.isArray(packsRes.value?.items)) setContentPacks(packsRes.value.items);
    }
    catch (reason) { if (!(reason instanceof DOMException && reason.name === 'AbortError')) setError('Your Moments could not be loaded. Retry to reconnect.'); }
    finally { setLoading(false); }
  };
  const unlockContentPack = async (packId: string) => {
    setBusyId(packId); setError('');
    try {
      await transport.request(`/credits/content-packs/${packId}/unlock`, { method: 'POST' });
      trackEvent('moment_unlocked', { media_id: packId, kind: 'content_pack' });
      window.dispatchEvent(new CustomEvent('shanaya:credits-updated'));
      await load();
    } catch (reason) {
      if (!(reason instanceof DOMException && reason.name === 'AbortError')) {
        setError(reason instanceof Error ? reason.message : 'Content pack could not be unlocked.');
      }
    } finally { setBusyId(null); }
  };
  useEffect(() => { void load(); }, [transport, tab]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (loading || tab !== 'all') return;
    const id = new URLSearchParams(window.location.search).get('media');
    if (!id || requestedMedia.current === id) return;
    const item = items.find(value => value.id === id);
    if (!item) return;
    requestedMedia.current = id;
    setSelected(item);
    window.history.replaceState(window.history.state, '', window.location.pathname);
  }, [items, loading, tab]);
  const filtered = useMemo(() => items.filter(item => (filter === 'All' || item.kind === (filter === 'Photos' ? 'photo' : 'video'))
    && `${item.title} ${item.collection} ${item.category}`.toLowerCase().includes(search.toLowerCase())), [filter, items, search]);
  const filteredChatPhotos = useMemo(() => chatPhotos.filter(photo =>
    `${photo.conversation_title} ${photo.filename}`.toLowerCase().includes(search.toLowerCase())), [chatPhotos, search]);
  const favorite = async (item: MediaRecord) => {
    setBusyId(item.id);
    try {
      await transport.request<void>(`/media/${item.id}/favorite`, { method: item.is_favorite ? 'DELETE' : 'POST' });
      if (!item.is_favorite) {
        trackEvent('moment_favorited', { media_id: item.id, kind: item.kind, tier: item.required_plan });
      }
      const updated = { ...item, is_favorite: !item.is_favorite };
      setItems(previous => tab === 'favorites' && item.is_favorite ? previous.filter(value => value.id !== item.id)
        : previous.map(value => value.id === item.id ? updated : value));
      setSelected(previous => previous?.id === item.id ? updated : previous);
    } catch (reason) { if (!(reason instanceof DOMException && reason.name === 'AbortError')) setError(reason instanceof Error ? reason.message : 'Favourite could not be saved.'); }
    finally { setBusyId(null); }
  };
  const unlock = async (item: MediaRecord) => {
    setBusyId(item.id); setError('');
    try {
      await transport.request<MediaUnlock>(`/membership/media/${item.id}/unlock`, { method: 'POST' });
      trackEvent('moment_unlocked', { media_id: item.id, kind: item.kind, tier: item.required_plan });
      window.dispatchEvent(new CustomEvent('shanaya:credits-updated'));
      const updated = { ...item, is_unlocked: true };
      setItems(previous => previous.map(value => value.id === item.id ? updated : value));
      setSelected(previous => previous?.id === item.id ? updated : previous);
    } catch (reason) { if (!(reason instanceof DOMException && reason.name === 'AbortError')) setError(reason instanceof Error ? reason.message : 'Moment could not be unlocked.'); }
    finally { setBusyId(null); }
  };
  return <div className="space-y-7"><div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between"><div><p className="text-xs tracking-[.2em] text-rose">YOUR COLLECTION</p><h2 className="mt-2 font-serif text-5xl">Shanaya's Moments</h2><p className="muted mt-2 text-sm">Curated collections, saved favorites, and every portrait Shanaya has shared with you in Chat.</p></div><Link href="/membership" className="btn btn-outline flex items-center justify-center gap-2"><Crown size={17}/>View membership</Link></div>
    <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between"><div className="flex flex-wrap gap-2">{tab !== 'generated' && ['All','Photos','Videos'].map(value => <button key={value} onClick={() => setFilter(value)} className={`chip ${filter === value ? 'active' : 'text-blush'}`}>{value}</button>)}</div><div className="flex flex-wrap gap-2"><button onClick={() => setTab('all')} className={`chip ${tab === 'all' ? 'active' : 'text-blush'}`}>all</button><button onClick={() => setTab('favorites')} className={`chip ${tab === 'favorites' ? 'active' : 'text-blush'}`}>favorites</button><button onClick={() => setTab('generated')} className={`chip flex items-center gap-1.5 ${tab === 'generated' ? 'active' : 'text-blush'}`}><Sparkles size={13}/>Chat Photos ({chatPhotos.length})</button></div><div className="relative md:w-56"><Search size={16} className="absolute left-3 top-3.5 text-lavender"/><input value={search} onChange={event => setSearch(event.target.value)} className="input !py-2.5 !pl-9 text-sm" placeholder="Search Moments" aria-label="Search Moments"/></div></div>
    {error && <p role="alert" className="panel p-4 text-sm text-blush">{error}<button className="ml-3 underline" onClick={() => void load()}>Retry</button></p>}
    {loading ? <p role="status" className="muted">Loading Moments…</p> : tab === 'generated' ? (
      filteredChatPhotos.length ? <div className="grid grid-cols-2 gap-4 md:grid-cols-3 xl:grid-cols-4">{filteredChatPhotos.map(photo => (
        <article key={`${photo.conversation_id}:${photo.filename}`} className="group panel overflow-hidden">
          <button type="button" onClick={() => setLightboxPhoto(photo)} className="block w-full overflow-hidden">
            <img src={photo.image_url} alt={`Shanaya in ${photo.conversation_title}`} className="aspect-[3/4] w-full object-cover transition duration-300 group-hover:scale-105"/>
          </button>
          <div className="space-y-2 p-4">
            <p className="truncate font-serif text-xl text-ivory">{photo.conversation_title}</p>
            <p className="muted text-xs">{new Date(photo.created_at).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' })}</p>
            <div className="flex items-center gap-3 pt-1">
              <Link href={`/chat?conversation=${encodeURIComponent(photo.conversation_id)}`} className="btn btn-outline !py-1.5 !px-3 text-xs flex items-center gap-1.5"><MessageCircle size={13}/>Open Chat</Link>
              <Link href="/chat?prompt=Send%20me%20another%20cute%20photo%20like%20that" className="text-xs text-blush hover:underline">Similar look</Link>
            </div>
          </div>
        </article>
      ))}</div> : <div className="panel py-20 text-center space-y-3"><ImageIcon className="mx-auto text-lavender"/><p>No chat photos yet. Ask Shanaya for a selfie or look in Chat!</p><Link href="/chat?prompt=Send%20me%20a%20cute%20selfie%20pic" className="btn btn-primary inline-flex items-center gap-2">Ask Shanaya for a photo</Link></div>
    ) : (
      <>
        {filtered.length ? <AutoScrollRow>{filtered.map(item => <div key={item.id} className="w-[230px] shrink-0 sm:w-[255px] lg:w-[270px]"><MediaCard item={{ id: item.id, title: item.title, type: item.kind as 'photo' | 'video', collection: item.collection, tier: item.required_plan as 'Free' | 'Premium' | 'Premium Plus', image: item.image_url, description: item.description }} unlocked={item.is_unlocked} favorite={item.is_favorite} onOpen={() => setSelected(item)} onFavorite={() => { if (!busyId) void favorite(item); }}/></div>)}</AutoScrollRow> : <div className="panel py-20 text-center"><Bookmark className="mx-auto mb-4 text-lavender"/><p>No Moments match your filters.</p><button className="mt-4 text-blush underline" onClick={() => { setTab('all'); setFilter('All'); setSearch(''); }}>Reset filters</button></div>}
        {tab === 'all' && contentPacks.length > 0 && (
          <section className="space-y-4 pt-4">
            <div><p className="text-xs tracking-[.18em] text-champagne">BUNDLED COLLECTIONS</p><h3 className="mt-1 font-serif text-3xl">Content Packs</h3></div>
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {contentPacks.map(pack => (
                <article key={pack.id} className="panel flex flex-col justify-between p-5 space-y-3">
                  <div>
                    <h4 className="font-serif text-2xl text-ivory">{pack.title}</h4>
                    <p className="muted mt-1 text-xs">{pack.description || `${pack.media_ids.length} exclusive Moments`}</p>
                  </div>
                  {pack.is_unlocked ? (
                    <span className="btn btn-outline w-full text-center text-xs">Unlocked</span>
                  ) : (
                    <button disabled={busyId === pack.id} onClick={() => void unlockContentPack(pack.id)} className="btn btn-primary w-full text-xs">
                      {busyId === pack.id ? 'Unlocking…' : `Unlock Pack · ${pack.credit_price} credits`}
                    </button>
                  )}
                </article>
              ))}
            </div>
          </section>
        )}
        {tab === 'all' && chatPhotos.length > 0 && (
          <section className="space-y-4 pt-4">
            <div className="flex items-end justify-between">
              <div><p className="text-xs tracking-[.18em] text-champagne">FROM YOUR CONVERSATIONS</p><h3 className="mt-1 font-serif text-3xl">Your Chat Photos</h3></div>
              <button type="button" onClick={() => setTab('generated')} className="text-sm text-blush hover:underline">View all ({chatPhotos.length}) →</button>
            </div>
            <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
              {chatPhotos.slice(0, 4).map(photo => (
                <button key={`${photo.conversation_id}:${photo.filename}`} type="button" onClick={() => setLightboxPhoto(photo)} className="group overflow-hidden rounded-2xl border border-white/10 bg-[#241e2b] text-left transition hover:border-rose/50">
                  <img src={photo.image_url} alt={`Shanaya in ${photo.conversation_title}`} className="aspect-[3/4] w-full object-cover transition duration-300 group-hover:scale-105"/>
                  <div className="p-3"><p className="truncate text-sm font-medium text-ivory">{photo.conversation_title}</p></div>
                </button>
              ))}
            </div>
          </section>
        )}
      </>
    )}
    <AccountMediaModal item={selected} onClose={() => setSelected(null)} onFavorite={() => selected && void favorite(selected)} onUnlock={() => selected && void unlock(selected)} busy={busyId === selected?.id} error={error}/>
    {lightboxPhoto && (
      <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/85 p-4" onClick={() => setLightboxPhoto(null)}>
        <div className="relative max-w-2xl space-y-3 rounded-2xl border border-white/15 bg-[#1b1621] p-4 shadow-2xl" onClick={e => e.stopPropagation()}>
          <button type="button" aria-label="Close photo" onClick={() => setLightboxPhoto(null)} className="absolute right-3 top-3 rounded-full bg-charcoal p-2 text-ivory border border-white/15"><X size={16}/></button>
          <img src={lightboxPhoto.image_url} alt={lightboxPhoto.conversation_title} className="max-h-[75vh] w-full rounded-xl object-contain"/>
          <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
            <div><p className="font-serif text-xl text-ivory">{lightboxPhoto.conversation_title}</p><p className="muted text-xs">{new Date(lightboxPhoto.created_at).toLocaleString('en-IN')}</p></div>
            <Link href={`/chat?conversation=${encodeURIComponent(lightboxPhoto.conversation_id)}`} className="btn btn-primary !py-2 !px-4 text-xs flex items-center gap-1.5"><MessageCircle size={14}/>Continue in Chat</Link>
          </div>
        </div>
      </div>
    )}
  </div>;
}
