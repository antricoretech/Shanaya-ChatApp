'use client';

import Link from 'next/link';
import { useEffect, useState } from 'react';
import { ArrowRight, CalendarDays, Crown, MessageCircle } from 'lucide-react';
import { AutoScrollRow } from '../AutoScrollRow';
import { HomeHeroShowcase } from '../HomeHeroShowcase';
import { HomeMoodSection, type MoodTile } from '../HomeMoodSection';
import { useAuth } from '../../../lib/auth-context';
import type { Dashboard } from '../../../lib/api/catalog-client';
import type { Membership } from '../../../lib/api/membership-client';
import { CHAT_STARTERS } from '../../../lib/chat-starters';

const STARTER_STYLES: Record<string, { hint: string; accent: string }> = {
  adult_intimacy: { hint: 'Open, honest & 18+', accent: 'from-[#4a2233]/70 to-[#241825]' },
  sensual: { hint: 'Close & passionate', accent: 'from-[#4d253d]/70 to-[#241825]' },
  romance: { hint: 'Soft & affectionate', accent: 'from-[#3e243d]/80 to-[#201929]' },
  whisper: { hint: 'Sweet Hinglish whispers', accent: 'from-[#3a2846]/80 to-[#1f1928]' },
  'late-night': { hint: 'Calm 1 AM honesty', accent: 'from-[#232645]/80 to-[#191826]' },
  surprise: { hint: 'Let Shanaya lead', accent: 'from-[#3b2f26]/75 to-[#1f1926]' },
  story: { hint: 'Playful & teasing', accent: 'from-[#38253b]/80 to-[#1d1826]' },
};

export function AccountHome() {
  const { user, transport } = useAuth();
  const [data, setData] = useState<Dashboard | null>(null);
  const [membership, setMembership] = useState<Membership | null>(null);
  const [error, setError] = useState('');
  useEffect(() => {
    let active = true;
    void Promise.all([transport.request<Dashboard>('/dashboard'), transport.request<Membership>('/membership/me')])
      .then(([value, plan]) => { if (active) { setData(value); setMembership(plan); setError(''); } })
      .catch(reason => { if (active && !(reason instanceof DOMException && reason.name === 'AbortError')) setError('Your dashboard could not be loaded. Retry to reconnect.'); });
    return () => { active = false; };
  }, [transport]);
  if (error) return <div role="alert" className="panel p-6 text-sm text-blush">{error}<button className="ml-3 underline" onClick={() => { setError(''); void Promise.all([transport.request<Dashboard>('/dashboard'), transport.request<Membership>('/membership/me')]).then(([value, plan]) => { setData(value); setMembership(plan); }).catch(() => setError('Your dashboard could not be loaded. Retry to reconnect.')); }}>Retry</button></div>;
  if (!data || !membership) return <p role="status" className="muted">Loading your account dashboard…</p>;
  const moodTiles: MoodTile[] = CHAT_STARTERS.map(starter => ({
    id: starter.id,
    emoji: starter.emoji,
    label: starter.label,
    hint: STARTER_STYLES[starter.id]?.hint ?? 'Start chatting',
    href: `/chat?starter=${starter.id}`,
    accent: STARTER_STYLES[starter.id]?.accent ?? 'from-[#35253f]/70 to-[#1e1726]',
  }));
  return <div className="flex flex-col gap-8">
    <div className="md:order-1">
      <HomeHeroShowcase
        badgeText="YOUR ACCOUNT"
        greetingLine={`Welcome back, ${user?.display_name || 'Friend'}.`}
        ctaLabel="Continue a conversation"
      />
    </div>
    <div className="md:order-2">
      <HomeMoodSection tiles={moodTiles} />
    </div>
    <div className="grid gap-5 md:order-6 md:grid-cols-3">
      <Link href="/chat" className="panel flex items-center gap-4 p-5 transition hover:border-rose/40"><div className="rounded-2xl bg-plum p-3 text-blush"><MessageCircle/></div><div><p className="text-[10px] tracking-[.16em] text-lavender">RECENT CONVERSATIONS</p><p className="mt-1 text-xl font-semibold">{data.recent_conversations.length}</p><p className="mt-1 text-xs text-blush">Open Chat →</p></div></Link>
      <Link href="/membership" className="panel flex items-center gap-4 p-5 transition hover:border-rose/40"><div className="rounded-2xl bg-plum p-3 text-blush"><Crown/></div><div><p className="text-[10px] tracking-[.16em] text-lavender">MEMBERSHIP</p><p className="mt-1 text-lg font-semibold">{membership.plan.name} · {membership.status.replaceAll('_', ' ')}</p><p className="mt-1 text-xs text-blush">Photos {membership.usage.photos_used}/{membership.usage.photos_limit} · Videos {membership.usage.videos_used}/{membership.usage.videos_limit}</p><p className="mt-1 text-xs text-blush">View membership →</p></div></Link>
      <Link href="/discover" className="panel flex items-center gap-4 p-5 transition hover:border-rose/40"><div className="rounded-2xl bg-plum p-3 text-blush"><CalendarDays/></div><div><p className="text-[10px] tracking-[.16em] text-lavender">UPCOMING RELEASES</p><p className="mt-1 text-xl font-semibold">{data.upcoming_releases.length}</p><p className="mt-1 text-xs text-blush">Explore Discover →</p></div></Link>
    </div>
    <section className="md:order-3"><div className="flex items-end justify-between"><div><p className="text-xs tracking-[.18em] text-rose">YOUR HISTORY</p><h2 className="mt-1 font-serif text-4xl">Recent conversations</h2></div><Link href="/chat" className="text-sm text-blush">Open Chat →</Link></div>{data.recent_conversations.length ? <div className="mt-4 grid gap-3 sm:grid-cols-2 xl:grid-cols-3">{data.recent_conversations.map(item => <Link key={item.id} href={`/chat?conversation=${item.id}`} className="panel p-4 transition hover:border-rose/40"><p className="font-medium">{item.title}</p><p className="muted mt-2 text-xs">Updated {new Date(item.updated_at).toLocaleString()}</p></Link>)}</div> : <p className="panel muted mt-4 p-5 text-sm">Your conversations will appear here. Start with a hello.</p>}</section>
    <section className="md:order-4"><div className="flex items-end justify-between"><div><p className="text-xs tracking-[.18em] text-rose">JUST FOR YOU</p><h2 className="mt-1 font-serif text-4xl">Featured Moments</h2></div><Link href="/moments" className="text-sm text-blush">View all →</Link></div><AutoScrollRow className="mt-4">{data.featured_media.map(item => <Link key={item.id} href={`/moments?media=${encodeURIComponent(item.id)}`} className="group w-[230px] shrink-0 overflow-hidden rounded-[22px] border border-white/10 bg-[#241e2b] transition hover:border-rose/40 sm:w-[255px] lg:w-[270px]"><img src={item.image_url} alt={item.title} className="aspect-[4/4.7] w-full object-cover object-top"/><div className="p-4"><h3 className="font-serif text-2xl">{item.title}</h3><p className="muted mt-1 text-xs">{item.collection} · {item.required_plan}</p></div></Link>)}</AutoScrollRow></section>
    <div className="panel flex flex-col gap-4 p-6 sm:flex-row sm:items-center sm:justify-between md:order-5"><div><p className="text-xs tracking-widest text-champagne">COMING SOON</p><h3 className="mt-2 font-serif text-3xl">{data.upcoming_releases[0]?.title ?? 'New stories ahead'}</h3><p className="muted mt-1 text-sm">Explore upcoming releases and set an email reminder.</p></div><Link href="/discover" className="btn btn-outline flex items-center justify-center gap-2"><CalendarDays size={17}/> Explore releases</Link></div>
  </div>;
}
