'use client';

import Link from 'next/link';
import { Crown, Palette, Settings2, ShieldCheck, Trash2, UserRound } from 'lucide-react';
import { tiers } from '../../../lib/data';
import { countUnlocked, useShanaya } from '../../../lib/app-context';
import { DeletionMonitor } from './DeletionMonitor';

function Toggle({ label, description, checked, onChange }: { label: string; description: string; checked: boolean; onChange: (value: boolean) => void }) {
  return <div className="flex items-start justify-between gap-3"><div><p className="text-sm font-medium">{label}</p><p className="muted mt-1 text-xs leading-5">{description}</p></div><button type="button" role="switch" aria-checked={checked} aria-label={label} onClick={() => onChange(!checked)} className={`relative h-7 w-12 shrink-0 rounded-full transition ${checked ? 'bg-rose' : 'bg-[#58485e]'}`}><span className={`absolute top-1 h-5 w-5 rounded-full bg-ivory transition-all ${checked ? 'left-6' : 'left-1'}`}/></button></div>;
}

export function DemoProfile() {
  const { state, update, reset, showToast } = useShanaya();
  const tier = tiers.find(item => item.name === state.plan)!;
  const photoCount = countUnlocked('photo', state.unlocked); const videoCount = countUnlocked('video', state.unlocked);
  return <div className="mx-auto max-w-4xl space-y-6"><DeletionMonitor/><div className="panel flex flex-col gap-5 p-6 sm:flex-row sm:items-center"><div className="grid h-20 w-20 place-items-center rounded-full bg-gradient-to-br from-rose to-plum font-serif text-4xl">{state.user.name.slice(0, 1).toUpperCase() || 'F'}</div><div className="flex-1"><h2 className="font-serif text-4xl">Your private corner</h2><p className="muted mt-1 text-sm">Manage your experience and demo preferences.</p></div><span className="rounded-full border border-[#76566f] px-3 py-1 text-xs text-blush">{state.plan} MEMBER</span></div>
    <div className="grid gap-5 md:grid-cols-2"><div className="panel space-y-4 p-6"><h3 className="flex items-center gap-2 font-semibold"><UserRound size={18} className="text-rose"/>Personal details</h3><label className="block text-xs text-lavender" htmlFor="display-name">Display name</label><input id="display-name" className="input" value={state.user.name} maxLength={30} onChange={event => update({ user: { ...state.user, name: event.target.value } })}/><p className="muted text-xs">Saved to this browser only.</p></div>
      <div className="panel space-y-4 p-6"><h3 className="flex items-center gap-2 font-semibold"><Crown size={18} className="text-champagne"/>Membership</h3><p className="font-serif text-3xl">{state.plan}</p><p className="muted text-sm">{tier.photos - photoCount} photo and {tier.videos - videoCount} video unlocks remaining.</p><Link href="/membership" className="btn btn-outline block w-full text-center">Manage demo membership</Link></div>
      <div className="panel space-y-5 p-6"><h3 className="flex items-center gap-2 font-semibold"><Settings2 size={18} className="text-rose"/>Preferences</h3><Toggle label="Allow saved memories" description="Demo setting only; no AI memory service is connected." checked={state.preferences.memory} onChange={memory => update({ preferences: { ...state.preferences, memory } })}/><Toggle label="Release notifications" description="Demo preference; notifications are not sent." checked={state.preferences.notifications} onChange={notifications => update({ preferences: { ...state.preferences, notifications } })}/></div>
      <div className="panel space-y-4 p-6"><h3 className="flex items-center gap-2 font-semibold"><Palette size={18} className="text-accent"/>Appearance</h3><p className="muted text-sm">Switch between Atelier (ivory editorial) and Rose Midnight (romantic noir).</p><Link href="/profile/appearance" className="btn btn-outline block w-full text-center">Personalize theme</Link></div>
      <div className="panel space-y-4 p-6"><h3 className="flex items-center gap-2 font-semibold"><ShieldCheck size={18} className="text-rose"/>Privacy & data</h3><p className="muted text-sm leading-6">Prototype information is stored in your browser using localStorage. No server account, persistent AI memory, or payment record exists.</p><button onClick={() => { if (window.confirm('Erase all Shanaya demo data in this browser?')) { reset(); showToast('Demo data reset.'); } }} className="btn flex w-full items-center justify-center gap-2 border border-red-300/30 text-[#f2a6ad]"><Trash2 size={17}/>Reset all demo data</button></div>
    </div></div>;
}
