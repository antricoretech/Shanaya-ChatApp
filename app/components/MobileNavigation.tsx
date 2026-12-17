'use client';

import Link from 'next/link';
import type { Page } from '../../lib/types';
import { navigationItems } from './navigation';

export function MobileNavigation({ active }: { active: Page; menuOpen?: boolean; onClose?: () => void }) {
  return (
    <div className="pointer-events-none fixed inset-x-0 bottom-0 z-30 px-3 pb-[max(10px,env(safe-area-inset-bottom))] lg:hidden">
      <nav
        aria-label="Mobile navigation"
        className="pointer-events-auto mx-auto grid max-w-md grid-cols-5 items-center gap-1 rounded-[26px] border border-white/15 bg-[#1b1424]/90 p-1.5 shadow-[0_14px_40px_rgba(0,0,0,0.7)] backdrop-blur-xl"
      >
        {navigationItems.map(item => {
          const isActive = active === item.id;
          return (
            <Link
              key={item.id}
              href={`/${item.id}`}
              aria-current={isActive ? 'page' : undefined}
              className={`relative flex min-h-[52px] flex-col items-center justify-center gap-0.5 rounded-[20px] px-1 text-[10px] font-medium transition-all duration-200 active:scale-95 ${
                isActive
                  ? 'bg-gradient-to-b from-rose/25 to-rose/10 text-blush ring-1 ring-rose/35 shadow-[0_4px_16px_rgba(199,125,150,0.2)]'
                  : 'text-[#a99aaa] hover:text-ivory'
              }`}
            >
              <item.icon size={20} strokeWidth={isActive ? 2.4 : 1.8} />
              <span className="leading-tight">{item.label}</span>
            </Link>
          );
        })}
      </nav>
    </div>
  );
}
