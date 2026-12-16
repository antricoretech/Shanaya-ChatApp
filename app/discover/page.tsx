'use client';

import { releases } from '../../lib/data';
import { ReleaseCard } from '../components/ReleaseCard';
import { useAuth } from '../../lib/auth-context';
import { AccountDiscover } from '../components/account/AccountDiscover';
import { DiscoverReelsFeed } from '../components/DiscoverReelsFeed';

export default function DiscoverPage() {
  const { user } = useAuth();
  if (user) return <AccountDiscover/>;
  return (
    <div className="space-y-10">
      <DiscoverReelsFeed />
      <section className="space-y-6 border-t border-white/10 pt-8">
        <div>
          <p className="text-xs tracking-[.2em] text-rose">THE RELEASE CALENDAR</p>
          <h2 className="mt-2 font-serif text-4xl">Coming Soon</h2>
        </div>
        <div className="grid gap-5 lg:grid-cols-2 xl:grid-cols-3">
          {releases.map(release => <ReleaseCard key={release.id} release={release}/>)}
        </div>
      </section>
    </div>
  );
}
