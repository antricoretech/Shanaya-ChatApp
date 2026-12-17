'use client';

import { useAuth } from '../../lib/auth-context';
import { useState } from 'react';
import Link from 'next/link';
import { CalendarDays, Crown, Image as ImageIcon, Video } from 'lucide-react';
import { tiers } from '../../lib/data';
import { usePublicCatalog } from '../../lib/api/use-public-catalog';
import type { Media } from '../../lib/types';
import { countUnlocked, useShanaya } from '../../lib/app-context';
import { AutoScrollRow } from '../components/AutoScrollRow';
import { MediaCard } from '../components/MediaCard';
import { MediaDetailsModal } from '../components/MediaDetailsModal';
import { AccountHome } from '../components/account/AccountHome';
import { HomeHeroShowcase } from '../components/HomeHeroShowcase';
import { HomeMoodSection, type MoodTile } from '../components/HomeMoodSection';
import { CHAT_STARTERS } from '../../lib/chat-starters';

const GUEST_STARTER_HINTS: Record<string, { hint: string; accent: string }> = {
  adult_intimacy: { hint: 'Open, honest & 18+', accent: 'from-[#5a1f36]/80 to-[#241626]' },
  sensual: { hint: 'Close & passionate', accent: 'from-[#53213c]/80 to-[#231828]' },
  romance: { hint: 'Soft & affectionate', accent: 'from-[#4d253d]/75 to-[#221928]' },
  whisper: { hint: 'Sweet Hinglish whispers', accent: 'from-[#3c2747]/80 to-[#1f1828]' },
  'late-night': { hint: 'Calm 1 AM honesty', accent: 'from-[#232645]/80 to-[#191826]' },
  surprise: { hint: 'Let Shanaya lead', accent: 'from-[#3b2f26]/75 to-[#1f1926]' },
};

function GuestHome() {
  const { state, toggleFavorite, sendMessage } = useShanaya();
  const { user } = useAuth();
  const { media, releases } = usePublicCatalog();
  const [selected, setSelected] = useState<Media | null>(null);
  const nextRelease = releases[0];
  const tier = tiers.find(item => item.name === state.plan)!;
  const photoCount = countUnlocked('photo', state.unlocked); const videoCount = countUnlocked('video', state.unlocked);
  const metrics = [
    { label: 'YOUR MEMBERSHIP', shortLabel: 'Plan', value: state.plan, icon: <Crown size={18}/>, detail: 'Explore your benefits', href: '/membership' },
    { label: 'PHOTO CREDITS LEFT', shortLabel: 'Photos', value: `${Math.max(0, tier.photos - photoCount)} / ${tier.photos}`, icon: <ImageIcon size={18}/>, detail: 'Explore Moments', href: '/moments' },
    { label: 'VIDEO CREDITS LEFT', shortLabel: 'Videos', value: `${Math.max(0, tier.videos - videoCount)} / ${tier.videos}`, icon: <Video size={18}/>, detail: 'View video diaries', href: '/moments' },
  ];
  const guestMoodTiles: MoodTile[] = CHAT_STARTERS.map(starter => ({
    id: starter.id,
    emoji: starter.emoji,
    label: starter.label,
    hint: GUEST_STARTER_HINTS[starter.id]?.hint ?? 'Start chatting',
    href: '/chat',
    accent: GUEST_STARTER_HINTS[starter.id]?.accent ?? 'from-[#35253f]/70 to-[#1e1726]',
    onClick: () => { if (!user) sendMessage(starter.label); },
  }));
  return <div className="flex flex-col gap-5 sm:gap-8">
    <div className="md:order-1">
      <HomeHeroShowcase
        badgeText="YOUR STORY STARTS HERE"
        greetingLine="Calm, grounded, and playfully teasing."
        ctaLabel="Talk to Shanaya"
      />
    </div>
    <div className="md:order-2">
      <HomeMoodSection tiles={guestMoodTiles} />
    </div>
    <div className="hidden md:order-5 md:grid md:grid-cols-3 md:gap-5">{metrics.map(metric => <Link key={metric.label} href={metric.href} className="panel flex items-center gap-4 p-5 text-left transition hover:border-rose/40"><div className="rounded-2xl bg-plum p-3 text-blush">{metric.icon}</div><div><p className="text-[10px] tracking-[.16em] text-lavender">{metric.label}</p><p className="mt-1 text-xl font-semibold">{metric.value}</p><p className="mt-1 text-xs text-blush">{metric.detail} →</p></div></Link>)}</div>
    <section className="space-y-3 sm:space-y-4 md:order-3">
      <div className="flex items-end justify-between"><div><p className="text-[10px] sm:text-xs tracking-[.18em] text-rose">JUST FOR YOU</p><h2 className="mt-0.5 sm:mt-1 font-serif text-2xl sm:text-4xl">Featured Moments</h2></div><Link href="/moments" className="text-xs sm:text-sm font-medium text-blush">View all →</Link></div>
      <AutoScrollRow>{media.map(item => <div key={item.id} className="w-[172px] shrink-0 sm:w-[255px] lg:w-[270px]"><MediaCard item={item} unlocked={state.unlocked.includes(item.id)} favorite={state.favorites.includes(item.id)} onOpen={() => setSelected(item)} onFavorite={() => toggleFavorite(item.id)}/></div>)}</AutoScrollRow>
    </section>
    <Link href="/discover" className="flex items-center justify-between gap-3 rounded-[22px] border border-rose/25 bg-gradient-to-r from-[#2c1d33] via-[#22172a] to-[#1a1322] p-3.5 transition active:scale-[0.99] md:hidden">
      <div className="flex items-center gap-3 min-w-0">
        <img src="/shanaya-discover-1.jpg" alt="Shanaya Discover Lookbook" className="h-12 w-12 shrink-0 rounded-xl object-cover object-top ring-1 ring-white/15" />
        <div className="min-w-0">
          <p className="text-[10px] font-medium tracking-[.16em] text-champagne">DAILY LOOKBOOK</p>
          <p className="truncate font-serif text-lg text-ivory">Fresh drops on Discover</p>
          <p className="truncate text-[11px] text-lavender/80">Swipe reels, outfits &amp; reply to Shanaya</p>
        </div>
      </div>
      <span className="shrink-0 rounded-full bg-rose/20 px-3 py-1.5 text-[11px] font-semibold text-blush">Open →</span>
    </Link>
    <div className="panel flex flex-col gap-3 border-champagne/20 bg-gradient-to-br from-[#23192c] to-[#18121f] p-4 sm:flex-row sm:items-center sm:justify-between sm:gap-4 sm:p-6 md:order-4"><div><p className="text-[10px] sm:text-xs tracking-widest text-champagne">COMING SOON</p><h3 className="mt-1 sm:mt-2 font-serif text-2xl sm:text-3xl">{nextRelease?.title ?? 'Moonlit Stories'}</h3><p className="muted mt-0.5 sm:mt-1 text-xs sm:text-sm">{nextRelease ? `${new Date(nextRelease.date).toLocaleDateString('en-IN', { day: 'numeric', month: 'long' })} · ${nextRelease.type}` : '18 November · 7:00 PM IST · New photo collection'}</p></div><Link href="/moments" className="btn btn-outline flex min-h-[42px] items-center justify-center gap-2 text-xs sm:text-sm"><CalendarDays size={16}/> Explore releases</Link></div>
    <MediaDetailsModal item={selected} onClose={() => setSelected(null)}/>
  </div>;
}

export default function HomePage() {
  const { user } = useAuth();
  return user ? <AccountHome/> : <GuestHome/>;
}
