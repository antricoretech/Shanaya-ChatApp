'use client';

import Link from 'next/link';
import { useEffect, useState } from 'react';
import { ArrowRight, Bell, CalendarDays, Crown, MessageCircle } from 'lucide-react';
import { AutoScrollRow } from '../AutoScrollRow';
import { HomeHeroShowcase } from '../HomeHeroShowcase';
import { HomeMoodSection, type MoodTile } from '../HomeMoodSection';
import { FollowShanayaCard } from '../FollowShanayaCard';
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
  const [reminderBusy, setReminderBusy] = useState(false);
  const [reminderNotice, setReminderNotice] = useState('');
  useEffect(() => {
    let active = true;
    void Promise.all([transport.request<Dashboard>('/dashboard'), transport.request<Membership>('/membership/me')])
      .then(([value, plan]) => { if (active) { setData(value); setMembership(plan); setError(''); } })
      .catch(reason => { if (active && !(reason instanceof DOMException && reason.name === 'AbortError')) setError('Your dashboard could not be loaded. Retry to reconnect.'); });
    return () => { active = false; };
  }, [transport]);
  if (error) return <div role="alert" className="panel p-6 text-sm text-blush">{error}<button className="ml-3 underline" onClick={() => { setError(''); void Promise.all([transport.request<Dashboard>('/dashboard'), transport.request<Membership>('/membership/me')]).then(([value, plan]) => { setData(value); setMembership(plan); }).catch(() => setError('Your dashboard could not be loaded. Retry to reconnect.')); }}>Retry</button></div>;
  const moodTiles: MoodTile[] = CHAT_STARTERS.map(starter => ({
    id: starter.id,
    emoji: starter.emoji,
    label: starter.label,
    hint: STARTER_STYLES[starter.id]?.hint ?? 'Start chatting',
    href: `/chat?starter=${starter.id}`,
    accent: STARTER_STYLES[starter.id]?.accent ?? 'from-[#35253f]/70 to-[#1e1726]',
  }));
  if (!data || !membership) {
    return (
      <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_272px] 2xl:grid-cols-[minmax(0,1fr)_300px] xl:items-start" aria-busy="true">
        <div className="flex min-w-0 flex-col gap-4 sm:gap-5">
          <HomeHeroShowcase
            badgeText="YOUR ACCOUNT"
            greetingLine={`Welcome back, ${user?.display_name || 'Friend'}.`}
            ctaLabel="Continue a conversation"
          />
          <div className="xl:hidden">
            <FollowShanayaCard />
          </div>
          <HomeMoodSection tiles={moodTiles} />
          <div className="h-[140px] animate-pulse rounded-[24px] border border-border bg-surface/60" />
          <div className="h-[260px] animate-pulse rounded-[24px] border border-border bg-surface/60" />
        </div>
        <aside className="hidden space-y-5 xl:sticky xl:top-28 xl:block">
          <FollowShanayaCard />
          <div className="h-[220px] animate-pulse rounded-[24px] border border-border bg-surface/60" />
        </aside>
      </div>
    );
  }
  return (
    <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_272px] 2xl:grid-cols-[minmax(0,1fr)_300px] xl:items-start">
      <div className="flex min-w-0 flex-col gap-4 sm:gap-5">
        <HomeHeroShowcase
          badgeText="YOUR ACCOUNT"
          greetingLine={`Welcome back, ${user?.display_name || 'Friend'}.`}
          ctaLabel="Continue a conversation"
        />
        <div className="space-y-3 xl:hidden">
          <FollowShanayaCard />
          <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-3">
            <Link href="/membership" className="panel flex items-center gap-3 p-3.5 transition hover:border-accent">
              <div className="rounded-xl bg-raised p-2 text-accent"><Crown size={16}/></div>
              <div className="min-w-0">
                <p className="text-xs tracking-[.1em] text-muted">MEMBERSHIP</p>
                <p className="truncate text-sm font-semibold text-text">{membership.plan.name}</p>
              </div>
            </Link>
            <Link href="/chat" className="panel flex items-center gap-3 p-3.5 transition hover:border-accent">
              <div className="rounded-xl bg-raised p-2 text-accent"><MessageCircle size={16}/></div>
              <div className="min-w-0">
                <p className="text-xs tracking-[.1em] text-muted">CONVERSATIONS</p>
                <p className="truncate text-sm font-semibold text-text">{data.recent_conversations.length} active</p>
              </div>
            </Link>
            <Link href="/discover" className="panel flex items-center gap-3 p-3.5 transition hover:border-accent">
              <div className="rounded-xl bg-raised p-2 text-accent"><CalendarDays size={16}/></div>
              <div className="min-w-0">
                <p className="text-xs tracking-[.1em] text-muted">UPCOMING</p>
                <p className="truncate text-sm font-semibold text-text">{data.upcoming_releases.length} scheduled</p>
              </div>
            </Link>
          </div>
        </div>
        <HomeMoodSection tiles={moodTiles} />
        <section>
          <div className="flex items-end justify-between">
            <div>
              <p className="text-xs tracking-[.16em] text-accent">YOUR HISTORY</p>
              <h2 className="mt-0.5 font-serif text-2xl sm:text-3xl text-text">Recent conversations</h2>
            </div>
            <Link href="/chat" className="text-sm font-medium text-accent">Open Chat →</Link>
          </div>
          {data.recent_conversations.length ? (
            <div className="mt-3 sm:mt-4 grid gap-2.5 sm:gap-3 sm:grid-cols-2">
              {data.recent_conversations.map(item => (
                <Link key={item.id} href={`/chat?conversation=${item.id}`} className="panel p-4 transition active:scale-[0.99] hover:border-accent">
                  <p className="text-base font-medium text-text">{item.title}</p>
                  <p className="muted mt-1.5 text-xs">Updated {new Date(item.updated_at).toLocaleString()}</p>
                </Link>
              ))}
            </div>
          ) : (
            <p className="panel muted mt-3 sm:mt-4 p-4 sm:p-5 text-sm">Your conversations will appear here. Start with a hello.</p>
          )}
        </section>
        <section>
          <div className="flex items-end justify-between">
            <div>
              <p className="text-xs tracking-[.16em] text-accent">JUST FOR YOU</p>
              <h2 className="mt-0.5 font-serif text-2xl sm:text-3xl text-text">Featured Moments</h2>
            </div>
            <Link href="/moments" className="text-sm font-medium text-accent">View all →</Link>
          </div>
          <AutoScrollRow className="mt-2.5 sm:mt-3">
            {data.featured_media.map(item => (
              <Link key={item.id} href={`/moments?media=${encodeURIComponent(item.id)}`} className="group w-[165px] shrink-0 overflow-hidden rounded-[18px] border border-border bg-surface transition hover:border-accent sm:w-[215px] lg:w-[225px]">
                <img src={item.image_url} alt={item.title} loading="eager" decoding="async" className="aspect-[4/4.2] w-full object-cover object-top" />
                <div className="p-3">
                  <h3 className="truncate font-serif text-base sm:text-lg text-text">{item.title}</h3>
                  <p className="muted mt-0.5 truncate text-xs">{item.collection} · {item.required_plan}</p>
                </div>
              </Link>
            ))}
          </AutoScrollRow>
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
          <span className="shrink-0 rounded-full bg-selected px-3 py-1.5 text-[11px] font-semibold text-accent">Open →</span>
        </Link>
        {(() => {
          const nextRelease = data.upcoming_releases[0];
          const toggleReminder = async () => {
            if (!nextRelease || reminderBusy) return;
            const nextReminded = !Boolean(nextRelease.reminded);
            setReminderBusy(true);
            setData(prev => prev ? {
              ...prev,
              upcoming_releases: prev.upcoming_releases.map((item, idx) => idx === 0 ? { ...item, reminded: nextReminded } : item),
            } : prev);
            try {
              await transport.request(`/releases/${nextRelease.id}/reminder`, {
                method: nextReminded ? 'POST' : 'DELETE',
              });
              setReminderNotice(nextReminded ? 'Reminder saved — we will email you when this Moment rolls out.' : 'Reminder removed.');
            } catch {
              setData(prev => prev ? {
                ...prev,
                upcoming_releases: prev.upcoming_releases.map((item, idx) => idx === 0 ? { ...item, reminded: nextRelease.reminded } : item),
              } : prev);
              setReminderNotice('Could not update reminder right now.');
            } finally {
              setReminderBusy(false);
            }
          };
          return (
            <div className="panel flex flex-col gap-3 p-4 sm:flex-row sm:items-center sm:justify-between sm:gap-4 sm:p-6">
              <div>
                <p className="text-[10px] sm:text-xs tracking-widest text-champagne">COMING SOON</p>
                <h3 className="mt-1 sm:mt-2 font-serif text-2xl sm:text-3xl text-text">{nextRelease?.title ?? 'New stories ahead'}</h3>
                <p className="muted mt-0.5 sm:mt-1 text-xs sm:text-sm">
                  {nextRelease
                    ? `${new Date(nextRelease.release_at).toLocaleDateString('en-IN', { day: 'numeric', month: 'long' })} · ${nextRelease.kind}`
                    : 'Explore upcoming releases and set an email reminder.'}
                </p>
                {reminderNotice && <p className="mt-1.5 text-xs text-accent">{reminderNotice}</p>}
              </div>
              <div className="flex items-center gap-2">
                {nextRelease && (
                  <button
                    type="button"
                    disabled={reminderBusy}
                    aria-label={nextRelease.reminded ? `Remove reminder for ${nextRelease.title}` : `Remind me when ${nextRelease.title} rolls out`}
                    aria-pressed={Boolean(nextRelease.reminded)}
                    title={nextRelease.reminded ? 'Reminder saved — click to remove' : 'Notify me when this Moment rolls out'}
                    onClick={() => void toggleReminder()}
                    className={`grid h-[42px] w-[42px] shrink-0 place-items-center rounded-full border transition ${
                      nextRelease.reminded
                        ? 'border-accent bg-accent text-on-accent'
                        : 'border-border bg-raised text-accent hover:border-accent'
                    }`}
                  >
                    <Bell size={16} fill={nextRelease.reminded ? 'currentColor' : 'none'} />
                  </button>
                )}
                <Link href="/moments" className="btn btn-outline flex min-h-[42px] items-center justify-center gap-2 text-xs sm:text-sm"><CalendarDays size={16}/> Explore releases</Link>
              </div>
            </div>
          );
        })()}
      </div>

      {/* Desktop Right-Hand Contextual Panel */}
      <aside className="hidden space-y-3 xl:sticky xl:top-24 xl:block">
        <FollowShanayaCard />
        <Link href="/membership" className="panel flex items-center gap-3.5 p-4 transition hover:border-accent">
          <div className="rounded-2xl bg-raised p-2.5 text-accent"><Crown size={18}/></div>
          <div className="min-w-0">
            <p className="text-[10px] tracking-[.14em] text-muted">MEMBERSHIP</p>
            <p className="mt-0.5 truncate text-base font-semibold text-text">{membership.plan.name} · {membership.status.replaceAll('_', ' ')}</p>
            <p className="mt-0.5 text-xs text-muted">Photos {membership.usage.photos_used}/{membership.usage.photos_limit} · Videos {membership.usage.videos_used}/{membership.usage.videos_limit}</p>
          </div>
        </Link>
        <Link href="/chat" className="panel flex items-center gap-3.5 p-4 transition hover:border-accent">
          <div className="rounded-2xl bg-raised p-2.5 text-accent"><MessageCircle size={18}/></div>
          <div className="min-w-0">
            <p className="text-[10px] tracking-[.14em] text-muted">CONVERSATIONS</p>
            <p className="mt-0.5 text-base font-semibold text-text">{data.recent_conversations.length} active</p>
            <p className="mt-0.5 text-xs text-accent">Continue chatting →</p>
          </div>
        </Link>
        <Link href="/discover" className="panel flex items-center gap-3.5 p-4 transition hover:border-accent">
          <div className="rounded-2xl bg-raised p-2.5 text-accent"><CalendarDays size={18}/></div>
          <div className="min-w-0">
            <p className="text-[10px] tracking-[.14em] text-muted">UPCOMING RELEASES</p>
            <p className="mt-0.5 text-base font-semibold text-text">{data.upcoming_releases.length} scheduled</p>
            <p className="mt-0.5 text-xs text-accent">Explore Discover →</p>
          </div>
        </Link>
      </aside>
    </div>
  );
}
