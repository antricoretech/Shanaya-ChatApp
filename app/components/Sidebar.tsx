'use client';

import Link from 'next/link';
import { Coins, Crown, Sparkles } from 'lucide-react';
import type { Page } from '../../lib/types';
import { ShanayaLogo } from './ShanayaLogo';
import { navigationItems } from './navigation';

export function Sidebar({ active }: { active: Page }) {
  return (
    <aside className="fixed left-0 top-0 z-30 hidden h-screen w-[80px] flex-col border-r border-border bg-[var(--sidebar-bg)] px-2 py-5 md:flex min-[1100px]:w-[248px] min-[1100px]:px-5 min-[1100px]:py-7">
      <Link href="/home" aria-label="Shanaya Home" className="mb-8 flex justify-center transition hover:opacity-90 min-[1100px]:mb-10 min-[1100px]:justify-start">
        <span className="min-[1100px]:hidden">
          <ShanayaLogo size={36} showWordmark={false} />
        </span>
        <span className="hidden min-[1100px]:inline-flex">
          <ShanayaLogo size={38} showWordmark showTagline />
        </span>
      </Link>
      <nav aria-label="Primary navigation" className="space-y-1.5 min-[1100px]:space-y-2">
        {navigationItems.map(item => {
          const isActive = active === item.id;
          return (
            <Link
              key={item.id}
              href={`/${item.id}`}
              aria-current={isActive ? 'page' : undefined}
              className={`flex min-h-[44px] w-full flex-col items-center justify-center gap-1 rounded-2xl px-2 py-2 text-[10px] font-medium transition min-[1100px]:flex-row min-[1100px]:justify-start min-[1100px]:gap-3 min-[1100px]:px-4 min-[1100px]:py-3 min-[1100px]:text-sm ${
                isActive ? 'bg-selected text-accent font-semibold' : 'text-muted hover:bg-raised/50 hover:text-text'
              }`}
            >
              <item.icon size={19} />
              <span>{item.label}</span>
            </Link>
          );
        })}
        <Link
          href="/credits"
          aria-current={active === 'credits' ? 'page' : undefined}
          className={`flex min-h-[44px] w-full flex-col items-center justify-center gap-1 rounded-2xl px-2 py-2 text-[10px] font-medium transition min-[1100px]:flex-row min-[1100px]:justify-start min-[1100px]:gap-3 min-[1100px]:px-4 min-[1100px]:py-3 min-[1100px]:text-sm ${
            active === 'credits' ? 'bg-selected text-accent font-semibold' : 'text-muted hover:bg-raised/50 hover:text-text'
          }`}
        >
          <Coins size={19} />
          <span>Credits</span>
        </Link>
        <Link
          href="/offers"
          className="flex min-h-[44px] w-full flex-col items-center justify-center gap-1 rounded-2xl px-2 py-2 text-[10px] font-medium text-muted transition hover:bg-raised/50 hover:text-text min-[1100px]:flex-row min-[1100px]:justify-start min-[1100px]:gap-3 min-[1100px]:px-4 min-[1100px]:py-3 min-[1100px]:text-sm"
        >
          <Sparkles size={19} />
          <span>Offers</span>
        </Link>
        <Link
          href="/membership"
          aria-current={active === 'membership' ? 'page' : undefined}
          className={`flex min-h-[44px] w-full flex-col items-center justify-center gap-1 rounded-2xl px-2 py-2 text-[10px] font-medium transition min-[1100px]:flex-row min-[1100px]:justify-start min-[1100px]:gap-3 min-[1100px]:px-4 min-[1100px]:py-3 min-[1100px]:text-sm ${
            active === 'membership' ? 'bg-selected text-champagne font-semibold' : 'text-champagne hover:bg-raised/50'
          }`}
        >
          <Crown size={19} />
          <span className="min-[1100px]:hidden">Plan</span>
          <span className="hidden min-[1100px]:inline">Membership</span>
        </Link>
      </nav>
      <div className="mt-auto hidden rounded-3xl border border-border bg-raised/55 p-4 min-[1100px]:block">
        <Sparkles className="mb-3 text-champagne" size={22} />
        <p className="font-serif text-2xl text-text">More to discover</p>
        <p className="mt-2 text-xs leading-relaxed text-muted">Explore new Moments and stories with Shanaya.</p>
        <Link href="/membership" className="mt-4 inline-block text-sm font-semibold text-accent">View membership →</Link>
      </div>
      <p className="mt-5 hidden text-center text-[10px] tracking-[0.16em] text-muted min-[1100px]:block">SHANAYA · YOUR PRIVATE WORLD</p>
    </aside>
  );
}
