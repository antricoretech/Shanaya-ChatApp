'use client';

import { useAuth } from '../../lib/auth-context';
import { useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { Bell, CalendarDays, Crown, Image as ImageIcon, Video } from 'lucide-react';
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
import { FollowShanayaCard } from '../components/FollowShanayaCard';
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
  const router = useRouter();
  const { state, toggleFavorite, sendMessage, showToast } = useShanaya();
  const { user } = useAuth();
  const { media, releases } = usePublicCatalog();
  const [selected, setSelected] = useState<Media | null>(null);
  const nowMs = Date.now();
  const nextRelease = releases.find(
    item => new Date(item.date).getTime() >= nowMs,
  );
  const tier = tiers.find(item => item.name === state.plan)!;
  const photoCount = countUnlocked('photo', state.unlocked); const videoCount = countUnlocked('video', state.unlocked);
  const SHOW_HOME_QUOTA_CARDS = false;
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
  return (
    <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_272px] 2xl:grid-cols-[minmax(0,1fr)_300px] xl:items-start">
      <div className="flex min-w-0 flex-col gap-4 sm:gap-5">
        <HomeHeroShowcase
          badgeText="YOUR STORY STARTS HERE"
          greetingLine="Calm, grounded, and playfully teasing."
          ctaLabel="Talk to Shanaya"
        />
        <div className="space-y-3 xl:hidden">
          <FollowShanayaCard />
          {SHOW_HOME_QUOTA_CARDS && (
            <div className="grid grid-cols-3 gap-2 sm:gap-3">
              {metrics.map(metric => (
                <Link key={metric.label} href={metric.href} className="panel flex flex-col gap-1.5 p-3 text-left transition hover:border-accent sm:flex-row sm:items-center sm:gap-3 sm:p-3.5">
                  <div className="w-fit rounded-xl bg-raised p-2 text-accent">{metric.icon}</div>
                  <div className="min-w-0">
                    <p className="truncate text-xs tracking-[.08em] text-muted">{metric.shortLabel}</p>
                    <p className="mt-0.5 truncate text-sm font-semibold text-text sm:text-base">{metric.value}</p>
                  </div>
                </Link>
              ))}
            </div>
          )}
        </div>
        <HomeMoodSection tiles={guestMoodTiles} />
        <section className="space-y-2.5 sm:space-y-3">
          <div className="flex items-end justify-between">
            <div>
              <p className="text-xs tracking-[.16em] text-accent">JUST FOR YOU</p>
              <h2 className="mt-0.5 font-serif text-2xl sm:text-3xl text-text">Featured Moments</h2>
            </div>
            <Link href="/moments" className="text-sm font-medium text-accent">View all →</Link>
          </div>
          <AutoScrollRow>{media.map(item => <div key={item.id} className="w-[160px] shrink-0 sm:w-[215px] lg:w-[225px]"><MediaCard item={item} unlocked={state.unlocked.includes(item.id)} favorite={state.favorites.includes(item.id)} onOpen={() => setSelected(item)} onFavorite={() => toggleFavorite(item.id)}/></div>)}</AutoScrollRow>
        </section>
        <Link href="/discover" className="flex items-center justify-between gap-3 rounded-[22px] border border-border bg-surface p-3.5 transition hover:border-accent active:scale-[0.99] xl:hidden">
          <div className="flex items-center gap-3 min-w-0">
            <img src="/shanaya-discover-1.jpg" alt="Shanaya Discover Lookbook" className="h-12 w-12 shrink-0 rounded-xl object-cover object-top ring-1 ring-border" />
            <div className="min-w-0">
              <p className="text-xs font-medium tracking-[.14em] text-champagne">DAILY LOOKBOOK</p>
              <p className="truncate font-serif text-lg sm:text-xl text-text">Fresh drops on Discover</p>
              <p className="truncate text-xs sm:text-sm text-muted">Swipe reels, outfits &amp; reply to Shanaya</p>
            </div>
          </div>
          <span className="shrink-0 rounded-full bg-selected px-3.5 py-2 text-xs font-semibold text-accent">Open →</span>
        </Link>
        <div className="panel flex flex-col gap-3 p-4 sm:flex-row sm:items-center sm:justify-between sm:gap-4 sm:p-6">
          <div>
            <p className="text-xs tracking-widest text-champagne">COMING SOON</p>
            <h3 className="mt-1 sm:mt-2 font-serif text-2xl sm:text-3xl text-text">{nextRelease?.title ?? 'New stories ahead'}</h3>
            <p className="muted mt-0.5 sm:mt-1 text-sm">{nextRelease ? `${new Date(nextRelease.date).toLocaleDateString('en-IN', { day: 'numeric', month: 'long' })} · ${nextRelease.type}` : 'Explore upcoming releases and exclusive drops.'}</p>
          </div>
          <div className="flex items-center gap-2">
            {nextRelease && (
              <button
                type="button"
                aria-label={`Remind me when ${nextRelease.title} rolls out`}
                title="Sign in to set an email reminder"
                onClick={() => {
                  showToast('Sign in to get an email notification when this Moment rolls out.');
                  router.push('/sign-in');
                }}
                className="grid h-[42px] w-[42px] shrink-0 place-items-center rounded-full border border-border bg-raised text-accent transition hover:border-accent"
              >
                <Bell size={16} />
              </button>
            )}
            <Link href="/moments" className="btn btn-outline flex min-h-[42px] items-center justify-center gap-2 text-xs sm:text-sm"><CalendarDays size={16}/> Explore releases</Link>
          </div>
        </div>
      </div>

      {/* Desktop Right-Hand Contextual Panel */}
      <aside className="hidden space-y-3 xl:sticky xl:top-24 xl:block">
        <FollowShanayaCard />
        <div className="panel space-y-3 p-5">
          <p className="text-xs font-medium uppercase tracking-[0.16em] text-accent">Lookbook</p>
          <h3 className="font-serif text-xl font-semibold text-text">Discover Shanaya</h3>
          <p className="text-sm leading-relaxed text-muted">Swipe portrait reels, outfits, and behind-the-scenes stories.</p>
          <Link href="/discover" className="btn btn-outline block w-full text-center text-sm">Open Discover →</Link>
        </div>
        {SHOW_HOME_QUOTA_CARDS && (
          <div className="hidden md:grid gap-3">
            {metrics.map(metric => (
              <Link key={metric.label} href={metric.href} className="panel flex items-center gap-3.5 p-4 text-left transition hover:border-accent">
                <div className="rounded-2xl bg-raised p-2.5 text-accent">{metric.icon}</div>
                <div className="min-w-0">
                  <p className="text-xs tracking-[.12em] text-muted">{metric.label}</p>
                  <p className="mt-0.5 truncate text-base font-semibold text-text">{metric.value}</p>
                </div>
              </Link>
            ))}
          </div>
        )}
      </aside>
      <MediaDetailsModal item={selected} onClose={() => setSelected(null)}/>
    </div>
  );
}

export default function HomePage() {
  const { user, loading } = useAuth();
  if (loading) {
    const loadingTiles: MoodTile[] = CHAT_STARTERS.map(starter => ({
      id: starter.id,
      emoji: starter.emoji,
      label: starter.label,
      hint: GUEST_STARTER_HINTS[starter.id]?.hint ?? 'Start chatting',
      href: '/chat',
      accent: GUEST_STARTER_HINTS[starter.id]?.accent ?? 'from-[#35253f]/70 to-[#1e1726]',
    }));
    return (
      <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_272px] 2xl:grid-cols-[minmax(0,1fr)_300px] xl:items-start">
        <div className="flex min-w-0 flex-col gap-5 sm:gap-7">
          <HomeHeroShowcase
            badgeText="YOUR PRIVATE WORLD"
            greetingLine="Calm, grounded, and playfully teasing."
            ctaLabel="Talk to Shanaya"
          />
          <div className="xl:hidden">
            <FollowShanayaCard />
          </div>
          <HomeMoodSection tiles={loadingTiles} />
          <div className="h-[260px] animate-pulse rounded-[24px] border border-border bg-surface/60" aria-label="Loading Featured Moments" />
        </div>
        <aside className="hidden space-y-5 xl:sticky xl:top-28 xl:block">
          <FollowShanayaCard />
          <div className="h-[180px] animate-pulse rounded-[24px] border border-border bg-surface/60" />
        </aside>
      </div>
    );
  }
  return user ? <AccountHome/> : <GuestHome/>;
}
