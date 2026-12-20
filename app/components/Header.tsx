'use client';

import { useAuth } from '../../lib/auth-context';
import { Bell, Coins, Crown, LogIn } from 'lucide-react';
import Link from 'next/link';
import { useEffect, useState } from 'react';
import type { Page } from '../../lib/types';
import { useShanaya } from '../../lib/app-context';
import { ShanayaLogo } from './ShanayaLogo';

const titles: Record<Page, string> = { home: 'Your world', chat: 'Conversation', moments: 'Exclusive Moments', discover: 'Discover', credits: 'Credits & Wallet', membership: 'Membership', profile: 'Your profile' };

export function Header({ active, onNotifications }: { active: Page; onMenu?: () => void; onNotifications: () => void }) {
  const { state } = useShanaya();
  const { user, loading, transport } = useAuth();
  const [balance, setBalance] = useState<number | null>(null);
  useEffect(() => {
    if (!user) { setBalance(null); return; }
    let mounted = true;
    const refresh = () => {
      void transport.request<{ balance: number }>('/credits/summary').then(res => {
        if (mounted) setBalance(res.balance);
      }).catch(() => {});
    };
    refresh();
    const onCreditsUpdated = (event: Event) => {
      const detail = (event as CustomEvent<{ balance?: number }>).detail;
      if (typeof detail?.balance === 'number') {
        if (mounted) setBalance(detail.balance);
      } else {
        refresh();
      }
    };
    const onVisibility = () => {
      if (document.visibilityState === 'visible') refresh();
    };
    window.addEventListener('shanaya:credits-updated', onCreditsUpdated);
    window.addEventListener('focus', refresh);
    document.addEventListener('visibilitychange', onVisibility);
    return () => {
      mounted = false;
      window.removeEventListener('shanaya:credits-updated', onCreditsUpdated);
      window.removeEventListener('focus', refresh);
      document.removeEventListener('visibilitychange', onVisibility);
    };
  }, [user, transport, active]);
  const name = user?.display_name ?? state.user.name;
  return (
    <header className="sticky top-0 z-20 flex h-[66px] items-center justify-between gap-2 border-b border-border bg-[var(--header-bg)] px-3.5 backdrop-blur-xl sm:h-[74px] sm:px-6 md:ml-[80px] min-[1100px]:ml-[248px] min-[1100px]:h-[82px] min-[1100px]:px-10">
      <div className="flex min-w-0 items-center gap-2.5 sm:gap-3">
        <Link href="/home" aria-label="Shanaya Home" className="shrink-0 md:hidden">
          <ShanayaLogo size={32} showWordmark={false} />
        </Link>
        <div className="min-w-0">
          <p className="truncate text-[10px] uppercase tracking-[.18em] text-muted">Shanaya / {titles[active]}</p>
          <h1 className="truncate font-serif text-xl font-semibold text-text sm:text-2xl min-[1100px]:text-3xl">
            {active === 'home' ? `Hello, ${name}` : titles[active]}
          </h1>
        </div>
      </div>
      <div className="flex shrink-0 items-center gap-1.5 sm:gap-2.5">
        {user && balance !== null && (
          <Link
            href="/credits"
            className="inline-flex min-h-[38px] items-center gap-1.5 rounded-full border border-champagne/35 bg-raised/70 px-2.5 py-1 text-[11px] font-semibold text-champagne hover:border-champagne/60 sm:px-3 sm:text-xs"
          >
            <Coins size={13} />
            <span>{balance}</span>
            <span className="hidden sm:inline">credits</span>
          </Link>
        )}
        {!loading && !user && active !== 'chat' && active !== 'profile' && (
          <Link
            href="/sign-in"
            className="btn btn-primary inline-flex min-h-[38px] items-center gap-1.5 rounded-full px-3 py-1.5 text-xs font-semibold sm:px-4"
          >
            <LogIn size={14} />
            <span>Sign in</span>
          </Link>
        )}
        {!user && (
          <span className="hidden rounded-full border border-champagne/30 px-3 py-1 text-xs font-medium text-champagne sm:inline">
            {state.plan}
          </span>
        )}
        <Link
          href="/membership"
          aria-label="Membership"
          className="grid h-11 w-11 place-items-center rounded-full border border-border bg-surface text-champagne transition hover:border-accent md:hidden"
        >
          <Crown size={18} />
        </Link>
        <button
          type="button"
          aria-label="Notifications"
          onClick={onNotifications}
          className="relative grid h-11 w-11 place-items-center rounded-full border border-border bg-surface text-accent transition hover:border-accent"
        >
          <Bell size={18} />
          {!user && state.reminders.length > 0 && (
            <span className="absolute right-2.5 top-2.5 h-2 w-2 rounded-full bg-accent" />
          )}
        </button>
        <Link
          href="/profile"
          aria-label="Your profile"
          className="grid h-10 w-10 place-items-center rounded-full bg-accent font-serif text-lg font-bold text-on-accent sm:h-11 sm:w-11"
        >
          {name.slice(0, 1).toUpperCase() || 'F'}
        </Link>
      </div>
    </header>
  );
}
