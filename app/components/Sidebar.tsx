'use client';

import Link from 'next/link';
import { Crown, Sparkles } from 'lucide-react';
import type { Page } from '../../lib/types';
import { navigationItems } from './navigation';

export function Sidebar({ active }: { active: Page }) {
  return <aside className="fixed left-0 top-0 z-30 hidden h-screen w-[248px] flex-col border-r border-white/10 bg-[#1d1723] px-5 py-7 lg:flex">
    <Link href="/home" className="mb-10 text-left"><span className="font-serif text-4xl font-semibold tracking-wide">Shanaya<span className="text-rose">.</span></span><p className="mt-1 text-xs tracking-[.18em] text-blush/70">YOUR PRIVATE WORLD</p></Link>
    <nav aria-label="Primary navigation" className="space-y-2">{navigationItems.map(item => <Link key={item.id} href={`/${item.id}`} aria-current={active === item.id ? 'page' : undefined} className={`flex w-full items-center gap-3 rounded-2xl px-4 py-3 text-left transition ${active === item.id ? 'bg-plum text-blush' : 'text-[#c0b5c2] hover:bg-white/5 hover:text-ivory'}`}><item.icon size={19}/>{item.label}</Link>)}
      <Link href="/membership" aria-current={active === 'membership' ? 'page' : undefined} className={`flex w-full items-center gap-3 rounded-2xl px-4 py-3 ${active === 'membership' ? 'bg-plum text-champagne' : 'text-champagne hover:bg-white/5'}`}><Crown size={19}/>Membership</Link></nav>
    <div className="mt-auto rounded-3xl border border-rose/20 bg-gradient-to-br from-plum to-[#251b2c] p-4"><Sparkles className="mb-3 text-champagne" size={22}/><p className="font-serif text-2xl">More to discover</p><p className="mt-2 text-xs leading-relaxed text-[#c9b9c8]">Explore new Moments and stories with Shanaya.</p><Link href="/membership" className="mt-4 inline-block text-sm font-semibold text-blush">View membership →</Link></div>
    <p className="mt-5 text-center text-[10px] text-[#8f8292]">SHANAYA · PRIVATE SPACE</p>
  </aside>;
}
