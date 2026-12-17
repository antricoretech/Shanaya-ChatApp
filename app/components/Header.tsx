'use client';

import { useAuth } from '../../lib/auth-context';
import { Bell, Coins, Crown } from 'lucide-react';
import Link from 'next/link';
import { useEffect, useState } from 'react';
import type { Page } from '../../lib/types';
import { useShanaya } from '../../lib/app-context';
import { ShanayaLogo } from './ShanayaLogo';

const titles: Record<Page, string> = { home: 'Your world', chat: 'Conversation', moments: 'Exclusive Moments', discover: 'Discover', credits: 'Credits & Wallet', membership: 'Membership', profile: 'Your profile' };

export function Header({ active, onNotifications }: { active: Page; onMenu?: () => void; onNotifications: () => void }) {
  const { state } = useShanaya();
  const { user, transport } = useAuth();
  const [balance, setBalance] = useState<number | null>(null);
  useEffect(() => {
    if (!user) { setBalance(null); return; }
    let mounted = true;
    void transport.request<{ balance: number }>('/credits/summary').then(res => {
      if (mounted) setBalance(res.balance);
    }).catch(() => {});
    return () => { mounted = false; };
  }, [user, transport, active]);
  const name = user?.display_name ?? state.user.name;
  return <header className="sticky top-0 z-20 flex h-[70px] items-center justify-between border-b border-white/10 bg-[#17131eea] px-5 backdrop-blur-xl sm:px-8 lg:ml-[248px] lg:h-[82px] lg:px-10">
    <div className="flex items-center gap-3">
      <Link href="/home" aria-label="Shanaya Home" className="lg:hidden">
        <ShanayaLogo size={34} showWordmark={false} />
      </Link>
      <div><p className="text-[10px] uppercase tracking-[.2em] text-lavender">Shanaya / {titles[active]}</p><h1 className="font-serif text-2xl font-semibold sm:text-3xl">{active === 'home' ? `Hello, ${name} ✨` : titles[active]}</h1></div>
    </div>
    <div className="flex items-center gap-2.5 sm:gap-3">{user && balance !== null && <Link href="/credits" className="inline-flex items-center gap-1.5 rounded-full border border-champagne/30 bg-plum/60 px-3 py-1.5 text-xs font-medium text-champagne hover:border-champagne/60"><Coins size={13}/>{balance} credits</Link>}{!user && <span className="hidden rounded-full border border-champagne/25 px-3 py-1 text-xs text-champagne sm:inline">{state.plan}</span>}<Link href="/membership" aria-label="Membership" className="lg:hidden rounded-full bg-charcoal p-3 text-champagne"><Crown size={18}/></Link><button aria-label="Notifications" onClick={onNotifications} className="relative rounded-full bg-charcoal p-3 text-blush"><Bell size={18}/>{!user && state.reminders.length > 0 && <span className="absolute right-2 top-2 h-2 w-2 rounded-full bg-rose"/>}</button><Link href="/profile" aria-label="Your profile" className="grid h-10 w-10 place-items-center rounded-full bg-rose font-serif text-xl font-bold text-midnight">{name.slice(0, 1).toUpperCase() || 'F'}</Link></div>
  </header>;
}
