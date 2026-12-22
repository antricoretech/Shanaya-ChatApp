'use client';

import Link from 'next/link';
import type { Page } from '../../lib/types';
import { navigationItems } from './navigation';

export function MobileNavigation({ active }: { active: Page; menuOpen?: boolean; onClose?: () => void }) {
  return (
    <div className="pointer-events-none fixed inset-x-0 bottom-0 z-30 px-3 pb-[max(12px,env(safe-area-inset-bottom))] md:hidden">
      <nav
        aria-label="Mobile navigation"
        className="pointer-events-auto mx-auto grid max-w-md grid-cols-5 items-center gap-1 rounded-[26px] border border-border bg-[var(--glass)] p-1.5 shadow-[0_14px_38px_rgba(0,0,0,0.28)] backdrop-blur-xl"
      >
        {navigationItems.map(item => {
          const isActive = active === item.id;
          return (
            <Link
              key={item.id}
              href={`/${item.id}`}
              aria-current={isActive ? 'page' : undefined}
              className={`relative flex min-h-[54px] flex-col items-center justify-center gap-0.5 rounded-[20px] px-1 text-[11px] font-medium transition-all duration-200 active:scale-95 ${
                isActive
                  ? 'bg-selected text-accent font-semibold ring-1 ring-accent/30'
                  : 'text-muted hover:text-text'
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
