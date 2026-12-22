'use client';

import { useState } from 'react';
import Link from 'next/link';
import { ChevronRight, Coins, Crown, FileText, LogIn, Palette, Settings2, ShieldCheck, Trash2, UserPlus, UserRound } from 'lucide-react';
import { tiers } from '../../../lib/data';
import { countUnlocked, useShanaya } from '../../../lib/app-context';
import { DeletionMonitor } from './DeletionMonitor';
import { Modal } from '../Modal';
import { FollowShanayaCard } from '../FollowShanayaCard';

function Toggle({ label, description, checked, onChange }: { label: string; description: string; checked: boolean; onChange: (value: boolean) => void }) {
  return <div className="flex items-start justify-between gap-3"><div><p className="text-sm sm:text-base font-medium">{label}</p><p className="muted mt-1 text-xs sm:text-sm leading-5">{description}</p></div><button type="button" role="switch" aria-checked={checked} aria-label={label} onClick={() => onChange(!checked)} className={`relative h-7 w-12 shrink-0 rounded-full transition ${checked ? 'bg-[var(--accent)]' : 'bg-[var(--border)]'}`}><span className={`absolute top-1 h-5 w-5 rounded-full bg-white shadow-sm transition-all ${checked ? 'left-6' : 'left-1'}`}/></button></div>;
}

export function DemoProfile() {
  const { state, update, reset, showToast } = useShanaya();
  const [activeSheet, setActiveSheet] = useState<'details' | 'preferences' | null>(null);
  const tier = tiers.find(item => item.name === state.plan)!;
  const photoCount = countUnlocked('photo', state.unlocked); const videoCount = countUnlocked('video', state.unlocked);
  return <div className="w-full space-y-4 sm:space-y-5"><DeletionMonitor/>
    {/* Option 2: Editorial VIP Guest Pass */}
    <section className="relative overflow-hidden rounded-[26px] border border-[#5A2442]/40 bg-gradient-to-br from-[#2B1826] via-[#462038] to-[#5A2442] p-5 text-[#FCF2F0] shadow-glow sm:p-6">
      <div className="pointer-events-none absolute -right-12 -top-12 h-48 w-48 rounded-full bg-[#D5AE78]/15 blur-3xl" />
      <div className="relative z-10 flex items-center justify-between gap-2 pb-4">
        <span className="inline-flex items-center gap-1.5 text-xs font-semibold uppercase tracking-[0.18em] text-[#D5AE78]">
          <Crown size={14} /> Guest Space
        </span>
        <span className="rounded-full border border-white/20 bg-white/10 px-2.5 py-0.5 text-xs font-medium text-[#FCF2F0]">Preview Mode</span>
      </div>
      <div className="relative z-10 flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex items-center gap-3.5">
          <div className="grid h-14 w-14 shrink-0 place-items-center rounded-full border border-white/25 bg-white/15 font-serif text-2xl font-bold text-white shadow-lg">{state.user.name.slice(0, 1).toUpperCase() || 'F'}</div>
          <div className="min-w-0">
            <h2 className="truncate font-serif text-2xl font-semibold text-white sm:text-3xl">{state.user.name || 'Friend'}</h2>
            <p className="mt-0.5 text-xs text-white/75">Sign in to sync chats, memories, credits &amp; membership.</p>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Link href="/sign-in" className="inline-flex min-h-[40px] items-center gap-1.5 rounded-full bg-white px-4 py-2 text-xs font-semibold text-[#2B1826] shadow transition hover:bg-white/90"><LogIn size={14}/>Sign in</Link>
          <Link href="/register" className="inline-flex min-h-[40px] items-center gap-1.5 rounded-full border border-white/25 bg-white/10 px-4 py-2 text-xs font-semibold text-white transition hover:bg-white/20"><UserPlus size={14}/>Create account</Link>
        </div>
      </div>
    </section>

    {/* Option 2: 2x2 Quick Action Tiles (Tap to Open) */}
    <section aria-label="Quick profile shortcuts" className="grid grid-cols-2 gap-3 sm:grid-cols-4">
      <button type="button" onClick={() => setActiveSheet('details')} className="panel flex flex-col justify-between gap-2 p-4 text-left transition hover:border-accent active:scale-[0.99]">
        <div className="grid h-9 w-9 place-items-center rounded-xl bg-raised text-accent"><UserRound size={18} /></div>
        <div><p className="text-sm font-semibold text-text">Personal Details</p><p className="text-xs text-muted">Edit display name</p></div>
      </button>
      <Link href="/profile/appearance" className="panel flex flex-col justify-between gap-2 p-4 transition hover:border-accent active:scale-[0.99]">
        <div className="grid h-9 w-9 place-items-center rounded-xl bg-raised text-accent"><Palette size={18} /></div>
        <div><p className="text-sm font-semibold text-text">Theme</p><p className="text-xs text-muted">Atelier or Midnight</p></div>
      </Link>
      <Link href="/membership" className="panel flex flex-col justify-between gap-2 p-4 transition hover:border-accent active:scale-[0.99]">
        <div className="grid h-9 w-9 place-items-center rounded-xl bg-raised text-champagne"><Crown size={18} /></div>
        <div><p className="text-sm font-semibold text-text">Membership</p><p className="text-xs text-muted">{tier.photos - photoCount}P · {tier.videos - videoCount}V left</p></div>
      </Link>
      <button type="button" onClick={() => setActiveSheet('preferences')} className="panel flex flex-col justify-between gap-2 p-4 text-left transition hover:border-accent active:scale-[0.99]">
        <div className="grid h-9 w-9 place-items-center rounded-xl bg-raised text-accent"><Settings2 size={18} /></div>
        <div><p className="text-sm font-semibold text-text">Preferences</p><p className="text-xs text-muted">Privacy &amp; data</p></div>
      </button>
    </section>

    {/* Clean Menu Rows */}
    <section className="panel divide-y divide-border overflow-hidden">
      <Link href="/credits" className="flex items-center justify-between gap-3 px-4 py-3.5 transition hover:bg-raised/40">
        <div className="flex items-center gap-3">
          <div className="grid h-9 w-9 place-items-center rounded-xl bg-raised text-champagne"><Coins size={17} /></div>
          <div>
            <p className="text-sm font-semibold text-text">Wallet &amp; Offers</p>
            <p className="text-xs text-muted">Credits, festival codes &amp; bonuses</p>
          </div>
        </div>
        <ChevronRight size={17} className="text-muted" />
      </Link>
      <Link href="/legal" className="flex items-center justify-between gap-3 px-4 py-3.5 transition hover:bg-raised/40">
        <div className="flex items-center gap-3">
          <div className="grid h-9 w-9 place-items-center rounded-xl bg-raised text-accent"><FileText size={17} /></div>
          <div>
            <p className="text-sm font-semibold text-text">Legal &amp; Support</p>
            <p className="text-xs text-muted">About, Terms, Privacy, Refunds &amp; Safety</p>
          </div>
        </div>
        <ChevronRight size={17} className="text-muted" />
      </Link>
    </section>

    <FollowShanayaCard />

    <Modal open={activeSheet === 'details'} title="Personal details" onClose={() => setActiveSheet(null)} className="max-w-md p-6">
      <div className="space-y-4 pt-2">
        <h3 className="flex items-center gap-2 font-serif text-2xl"><UserRound size={18} className="text-[var(--accent)]"/>Personal details</h3>
        <label className="block text-xs font-medium text-[var(--muted)]" htmlFor="display-name">Display name</label>
        <input id="display-name" className="input" value={state.user.name} maxLength={30} onChange={event => update({ user: { ...state.user, name: event.target.value } })}/>
        <p className="muted text-xs">Saved to this browser only. Sign in to sync across devices.</p>
        <button type="button" onClick={() => setActiveSheet(null)} className="btn btn-primary w-full">Done</button>
      </div>
    </Modal>

    <Modal open={activeSheet === 'preferences'} title="Preferences & privacy" onClose={() => setActiveSheet(null)} className="max-w-md p-6">
      <div className="space-y-5 pt-2">
        <h3 className="flex items-center gap-2 font-serif text-2xl"><Settings2 size={18} className="text-[var(--accent)]"/>Preferences &amp; privacy</h3>
        <Toggle label="Allow saved memories" description="Available when signed in — saves personal memories across your private chats." checked={state.preferences.memory} onChange={memory => update({ preferences: { ...state.preferences, memory } })}/>
        <Toggle label="Release notifications" description="Available when signed in — notifies you of new Moments and exclusive drops." checked={state.preferences.notifications} onChange={notifications => update({ preferences: { ...state.preferences, notifications } })}/>
        <div className="border-t border-[var(--border)] pt-4 space-y-3">
          <div className="flex items-center gap-2 text-sm font-semibold"><ShieldCheck size={16} className="text-[var(--accent)]"/>Privacy &amp; data</div>
          <p className="muted text-xs leading-5">Guest preferences are stored only in this browser. Sign in or create an account to save your chats, memories, and purchases securely.</p>
          <button onClick={() => { if (window.confirm('Clear guest data saved in this browser?')) { reset(); showToast('Guest browser data cleared.'); setActiveSheet(null); } }} className="btn flex w-full items-center justify-center gap-2 border border-red-500/30 bg-red-500/10 text-red-600 dark:text-red-300"><Trash2 size={17}/>Clear guest data</button>
        </div>
      </div>
    </Modal>
  </div>;
}
