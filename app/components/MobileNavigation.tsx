'use client';

import Link from 'next/link';
import type { Page } from '../../lib/types';
import { navigationItems } from './navigation';

export function MobileNavigation({ active }: { active: Page; menuOpen?: boolean; onClose?: () => void }) {
  return (
    <nav
      aria-label="Mobile navigation"
      className="fixed bottom-0 left-0 right-0 z-30 grid grid-cols-5 border-t border-white/10 bg-[#211a29ee] px-1 pb-[max(8px,env(safe-area-inset-bottom))] pt-2 backdrop-blur-xl lg:hidden"
    >
      {navigationItems.map(item => (
        <Link
          key={item.id}
          href={`/${item.id}`}
          aria-current={active === item.id ? 'page' : undefined}
          className={`flex min-h-14 flex-col items-center justify-center gap-1 text-[10px] ${active === item.id ? 'text-blush' : 'text-[#a99aaa]'}`}
        >
          <item.icon size={21} strokeWidth={active === item.id ? 2.5 : 1.8} />
          {item.label}
        </Link>
      ))}
    </nav>
  );
}
