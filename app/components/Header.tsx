'use client';

import { useAuth } from '../../lib/auth-context';
import { ArrowLeft, Bell, Coins, LogIn } from 'lucide-react';
import Link from 'next/link';
import { usePathname, useRouter } from 'next/navigation';
import { useEffect, useState } from 'react';
import type { Page } from '../../lib/types';
import { useShanaya } from '../../lib/app-context';
import { ShanayaLogo } from './ShanayaLogo';

const titles: Record<Page, string> = { home: 'Your world', chat: 'Conversation', moments: 'Exclusive Moments', discover: 'Discover', credits: 'Credits & Wallet', membership: 'Membership', profile: 'Your profile' };

const ROOT_TAB_PATHS = new Set(['/', '/home', '/chat', '/discover', '/moments', '/profile']);

function resolveSubPageMeta(pathname: string | null): { isSubPage: boolean; title: string | null; fallbackHref: string } {
  if (!pathname || ROOT_TAB_PATHS.has(pathname)) {
    return { isSubPage: false, title: null, fallbackHref: '/home' };
  }
  if (pathname.startsWith('/profile/appearance')) return { isSubPage: true, title: 'Appearance', fallbackHref: '/profile' };
  if (pathname === '/legal') return { isSubPage: true, title: 'Legal & Support', fallbackHref: '/profile' };
  if (pathname.startsWith('/legal/')) return { isSubPage: true, title: 'Legal & Support', fallbackHref: '/legal' };
  if (pathname.startsWith('/moments/library')) return { isSubPage: true, title: 'Saved Library', fallbackHref: '/moments' };
  if (pathname.startsWith('/moments/search')) return { isSubPage: true, title: 'Search Moments', fallbackHref: '/moments' };
  if (pathname.startsWith('/moments/collections/')) return { isSubPage: true, title: 'Collection', fallbackHref: '/moments' };
  if (pathname.startsWith('/discover/')) return { isSubPage: true, title: 'Discover', fallbackHref: '/discover' };
  if (pathname.startsWith('/membership')) return { isSubPage: true, title: 'Membership', fallbackHref: '/profile' };
  if (pathname.startsWith('/credits')) return { isSubPage: true, title: 'Credits & Wallet', fallbackHref: '/profile' };
  if (pathname.startsWith('/sign-in')) return { isSubPage: true, title: 'Sign in', fallbackHref: '/home' };
  if (pathname.startsWith('/register')) return { isSubPage: true, title: 'Create account', fallbackHref: '/home' };
  if (pathname.startsWith('/forgot-password')) return { isSubPage: true, title: 'Reset password', fallbackHref: '/sign-in' };
  if (pathname.startsWith('/reset-password')) return { isSubPage: true, title: 'Set new password', fallbackHref: '/sign-in' };
  if (pathname.startsWith('/verify-email')) return { isSubPage: true, title: 'Verify email', fallbackHref: '/home' };
  if (pathname.startsWith('/reactivate')) return { isSubPage: true, title: 'Reactivate account', fallbackHref: '/sign-in' };
  return { isSubPage: true, title: null, fallbackHref: '/home' };
}

export function Header({ active, onNotifications }: { active: Page; onMenu?: () => void; onNotifications: () => void }) {
  const pathname = usePathname();
  const router = useRouter();
  const { state } = useShanaya();
  const { user, loading, transport } = useAuth();
  const [balance, setBalance] = useState<number | null>(null);
  const subMeta = resolveSubPageMeta(pathname);
  const handleBack = () => {
    if (typeof window !== 'undefined' && window.history.length > 1) {
      router.back();
    } else {
      router.push(subMeta.fallbackHref);
    }
  };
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
  const pageTitle = subMeta.title ?? (active === 'home' ? `Hello, ${name}` : titles[active]);
  return (
    <header
      className={`sticky top-0 z-20 ${
        active === 'chat' && user ? 'hidden md:grid' : 'flex sm:grid'
      } h-[60px] items-center justify-between gap-2 border-b border-border/70 bg-[var(--header-bg)] px-3 backdrop-blur-2xl sm:h-[70px] sm:grid-cols-[1fr_auto_1fr] sm:px-6 md:ml-[80px] min-[1100px]:ml-[248px] min-[1100px]:flex min-[1100px]:h-[82px] min-[1100px]:justify-between min-[1100px]:px-10`}
    >
      {/* Left: Back button on pushed sub-pages, or Monogram on root tabs (Mobile/Tablet) */}
      <div className="flex shrink-0 items-center gap-3 min-[1100px]:hidden">
        {subMeta.isSubPage ? (
          <button
            type="button"
            onClick={handleBack}
            aria-label="Go back"
            className="grid h-9 w-9 place-items-center rounded-full border border-border bg-surface/90 text-text shadow-sm transition hover:border-accent active:scale-95"
          >
            <ArrowLeft size={17} />
          </button>
        ) : (
          <Link href="/home" aria-label="Shanaya Home" className="shrink-0">
            <ShanayaLogo size={30} showWordmark={false} />
          </Link>
        )}
      </div>

      {/* Center on Mobile/Tablet (<1100px), Left on Desktop (>=1100px) */}
      <div className="min-w-0 flex-1 text-center sm:flex-none min-[1100px]:flex min-[1100px]:items-center min-[1100px]:gap-3.5 min-[1100px]:text-left">
        {subMeta.isSubPage && (
          <button
            type="button"
            onClick={handleBack}
            aria-label="Go back"
            className="hidden h-9 items-center gap-1.5 rounded-full border border-border bg-surface px-3 text-xs font-medium text-text transition hover:border-accent min-[1100px]:inline-flex"
          >
            <ArrowLeft size={14} />
            <span>Back</span>
          </button>
        )}
        <div className="min-w-0">
          <p className="hidden truncate text-xs uppercase tracking-[.16em] text-muted min-[1100px]:block">
            Shanaya / {subMeta.title ?? titles[active]}
          </p>
          <h1 className="truncate font-serif text-lg font-semibold text-text sm:text-2xl min-[1100px]:text-3xl">
            {pageTitle}
          </h1>
        </div>
      </div>

      {/* Right: Sign in / Credits + Unified Frosted Capsule (Bell + Avatar) */}
      <div className="flex shrink-0 items-center justify-end gap-1.5 sm:gap-2.5">
        {user && balance !== null && (
          <Link
            href="/credits"
            className="inline-flex h-8 shrink-0 items-center gap-1 whitespace-nowrap rounded-full border border-champagne/35 bg-raised/70 px-2.5 text-xs font-semibold text-champagne transition hover:border-champagne/60 sm:h-9 sm:px-3"
          >
            <Coins size={13} />
            <span>{balance}</span>
            <span className="hidden sm:inline">credits</span>
          </Link>
        )}
        {!loading && !user && active !== 'chat' && active !== 'profile' && (
          <Link
            href="/sign-in"
            className="btn btn-primary inline-flex h-8 shrink-0 items-center gap-1 whitespace-nowrap rounded-full !px-3 !py-0 text-xs font-semibold sm:h-9 sm:!px-4"
          >
            <LogIn size={13} />
            <span>Sign in</span>
          </Link>
        )}
        {!user && (
          <span className="hidden rounded-full border border-champagne/30 px-3 py-1 text-xs font-medium text-champagne min-[1100px]:inline">
            {state.plan}
          </span>
        )}
        <div className="flex shrink-0 items-center gap-0.5 rounded-full border border-border bg-surface/90 p-0.5 shadow-sm sm:gap-1">
          <button
            type="button"
            aria-label="Notifications"
            onClick={onNotifications}
            className="relative grid h-8 w-8 place-items-center rounded-full text-accent transition hover:bg-raised sm:h-9 sm:w-9"
          >
            <Bell size={16} />
            {!user && state.reminders.length > 0 && (
              <span className="absolute right-2 top-2 h-1.5 w-1.5 rounded-full bg-accent" />
            )}
          </button>
          <Link
            href="/profile"
            aria-label="Your profile"
            className="grid h-8 w-8 place-items-center rounded-full bg-accent font-serif text-sm font-bold text-on-accent transition hover:brightness-110 sm:h-9 sm:w-9 sm:text-base"
          >
            {name.slice(0, 1).toUpperCase() || 'F'}
          </Link>
        </div>
      </div>
    </header>
  );
}
