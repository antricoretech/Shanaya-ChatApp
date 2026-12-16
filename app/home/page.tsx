'use client';

import { useAuth } from '../../lib/auth-context';
import { useState } from 'react';
import Link from 'next/link';
import { CalendarDays, Crown, Image as ImageIcon, Video } from 'lucide-react';
import { media, tiers } from '../../lib/data';
import type { Media } from '../../lib/types';
import { countUnlocked, useShanaya } from '../../lib/app-context';
import { MediaCard } from '../components/MediaCard';
import { MediaDetailsModal } from '../components/MediaDetailsModal';
import { AccountHome } from '../components/account/AccountHome';
import { HomeHeroShowcase } from '../components/HomeHeroShowcase';
import { HomeMoodSection, type MoodTile } from '../components/HomeMoodSection';

function GuestHome() {
  const { state, toggleFavorite, sendMessage } = useShanaya();
  const { user } = useAuth();
  const [selected, setSelected] = useState<Media | null>(null);
  const tier = tiers.find(item => item.name === state.plan)!;
  const photoCount = countUnlocked('photo', state.unlocked); const videoCount = countUnlocked('video', state.unlocked);
  const metrics = [
    { label: 'YOUR MEMBERSHIP', value: state.plan, icon: <Crown/>, detail: 'Explore your benefits', href: '/membership' },
    { label: 'PHOTO CREDITS LEFT', value: `${Math.max(0, tier.photos - photoCount)} / ${tier.photos}`, icon: <ImageIcon/>, detail: 'Explore Moments', href: '/moments' },
    { label: 'VIDEO CREDITS LEFT', value: `${Math.max(0, tier.videos - videoCount)} / ${tier.videos}`, icon: <Video/>, detail: 'View video diaries', href: '/moments' },
  ];
  const guestMoodTiles: MoodTile[] = [
    { id: 'romance', emoji: '💗', label: 'Romance', hint: 'Warm & affectionate', href: '/chat', accent: 'from-[#4d253d]/75 to-[#221928]', onClick: () => { if (!user) sendMessage('Romance'); } },
    { id: 'surprise', emoji: '✨', label: 'Surprise me', hint: 'Let Shanaya lead', href: '/chat', accent: 'from-[#3b2f26]/75 to-[#1f1926]', onClick: () => { if (!user) sendMessage('Surprise me'); } },
    { id: 'late-night', emoji: '🌙', label: 'Late-night talk', hint: 'Calm 1 AM honesty', href: '/chat', accent: 'from-[#232645]/80 to-[#191826]', onClick: () => { if (!user) sendMessage('Late-night talk'); } },
    { id: 'story', emoji: '📖', label: 'A story', hint: 'Playful & imaginative', href: '/chat', accent: 'from-[#38253b]/80 to-[#1d1826]', onClick: () => { if (!user) sendMessage('A story'); } },
  ];
  return <div className="space-y-8">
    <HomeHeroShowcase
      badgeText="YOUR STORY STARTS HERE"
      greetingLine="Calm, grounded, and playfully teasing."
      ctaLabel="Talk to Shanaya"
    />
    <HomeMoodSection tiles={guestMoodTiles} />
    <div className="grid gap-5 md:grid-cols-3">{metrics.map(metric => <Link key={metric.label} href={metric.href} className="panel flex items-center gap-4 p-5 text-left transition hover:border-rose/40"><div className="rounded-2xl bg-plum p-3 text-blush">{metric.icon}</div><div><p className="text-[10px] tracking-[.16em] text-lavender">{metric.label}</p><p className="mt-1 text-xl font-semibold">{metric.value}</p><p className="mt-1 text-xs text-blush">{metric.detail} →</p></div></Link>)}</div>
    <div className="flex items-end justify-between"><div><p className="text-xs tracking-[.18em] text-rose">JUST FOR YOU</p><h2 className="mt-1 font-serif text-4xl">Featured Moments</h2></div><Link href="/moments" className="text-sm text-blush">View all →</Link></div><div className="grid grid-cols-2 gap-4 lg:grid-cols-3">{media.slice(0, 3).map(item => <MediaCard key={item.id} item={item} unlocked={state.unlocked.includes(item.id)} favorite={state.favorites.includes(item.id)} onOpen={() => setSelected(item)} onFavorite={() => toggleFavorite(item.id)}/>)}</div>
    <div className="panel flex flex-col gap-4 p-6 sm:flex-row sm:items-center sm:justify-between"><div><p className="text-xs tracking-widest text-champagne">COMING SOON</p><h3 className="mt-2 font-serif text-3xl">Moonlit Stories</h3><p className="muted mt-1 text-sm">18 November · 7:00 PM IST · New photo collection</p></div><Link href="/discover" className="btn btn-outline flex items-center justify-center gap-2"><CalendarDays size={17}/> Explore releases</Link></div><MediaDetailsModal item={selected} onClose={() => setSelected(null)}/></div>;
}

export default function HomePage() {
  const { user } = useAuth();
  return user ? <AccountHome/> : <GuestHome/>;
}
