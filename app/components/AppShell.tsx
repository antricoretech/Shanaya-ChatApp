'use client';

import { useAuth } from '../../lib/auth-context';
import { useEffect, useState } from 'react';
import { usePathname } from 'next/navigation';
import Link from 'next/link';
import { Info } from 'lucide-react';
import { releases } from '../../lib/data';
import { useShanaya } from '../../lib/app-context';
import type { Page } from '../../lib/types';
import { Header } from './Header';
import { MobileNavigation } from './MobileNavigation';
import { Modal } from './Modal';
import { PwaManager } from './PwaManager';
import { Sidebar } from './Sidebar';
import { Toast } from './Toast';
import type { ReminderRecord } from '../../lib/api/catalog-client';

const ROUTE_PREFIXES: Array<[string, Page]> = [
  ['/home', 'home'],
  ['/chat', 'chat'],
  ['/discover', 'discover'],
  ['/moments', 'moments'],
  ['/credits', 'credits'],
  ['/membership', 'membership'],
  ['/profile', 'profile'],
];
const resolveActivePage = (pathname: string | null): Page => {
  if (!pathname) return 'home';
  const hit = ROUTE_PREFIXES.find(([prefix]) => pathname === prefix || pathname.startsWith(`${prefix}/`));
  return hit ? hit[1] : 'home';
};
const formatDate = (value: string) => new Intl.DateTimeFormat('en-IN', { day: 'numeric', month: 'short', year: 'numeric', hour: 'numeric', minute: '2-digit', timeZone: 'Asia/Kolkata', timeZoneName: 'short' }).format(new Date(value));

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const { user, loading, error, refresh, transport } = useAuth();
  const active = resolveActivePage(pathname);
  const [menuOpen, setMenuOpen] = useState(false);
  const [noticeOpen, setNoticeOpen] = useState(false);
  const [accountReminders, setAccountReminders] = useState<ReminderRecord[]>([]);
  const [noticeError, setNoticeError] = useState('');
  const { state, toggleReminder } = useShanaya();
  useEffect(() => {
    if (!noticeOpen || !user) { setAccountReminders([]); setNoticeError(''); return; }
    let active = true;
    void transport.request<ReminderRecord[]>('/releases/reminders').then(items => { if (active) setAccountReminders(items); })
      .catch(() => { if (active) setNoticeError('Saved reminders could not be loaded.'); });
    return () => { active = false; };
  }, [noticeOpen, transport, user]);
  const removeAccountReminder = async (releaseId: string) => {
    setNoticeError('');
    try {
      await transport.request<void>(`/releases/${releaseId}/reminder`, { method: 'DELETE' });
      setAccountReminders(items => items.filter(item => item.release_id !== releaseId));
    } catch { setNoticeError('Reminder could not be removed.'); }
  };
  if (pathname?.startsWith('/admin')) {
    return <div data-theme="rose-midnight" className="min-h-screen bg-[#130f1a] text-[#FCF2F0]">{children}<Toast/></div>;
  }
  return <div className="min-h-screen overflow-x-clip bg-bg text-text"><div className="pointer-events-none fixed inset-0 bg-[radial-gradient(ellipse_at_80%_0%,rgba(122,52,89,.10),transparent_45%)]"/>
    <Sidebar active={active}/><Header active={active} onMenu={() => setMenuOpen(true)} onNotifications={() => setNoticeOpen(true)}/>
    <main className="relative mx-auto max-w-[1400px] px-4 pb-28 pt-5 sm:px-6 md:ml-[80px] md:pb-12 md:pt-7 min-[1100px]:ml-[248px] min-[1100px]:px-10 min-[1100px]:pt-9"><PwaManager/><div className="mb-4 flex min-h-[36px] flex-wrap items-center justify-between gap-2 text-xs text-muted sm:min-h-[20px]">{loading ? 'Checking account…' : user ? <span>Signed in · Private conversations, Moments, favourites, and membership.</span> : <><span>Guest preview · Sign in to save your conversations and Moments.</span><Link className="font-medium text-accent underline" href="/sign-in">Sign in / Create account</Link></>}</div>{error && <div role="alert" className="panel mb-5 p-4 text-sm text-accent">{error} <button className="underline" onClick={() => void refresh()}>Retry account connection</button></div>}{children}<footer className="mt-10 flex flex-wrap items-center justify-between gap-3 border-t border-border pt-4 text-[11px] text-muted"><span>Shanaya · Fictional AI Digital Companion</span><nav aria-label="Legal and Support" className="flex flex-wrap gap-1.5 sm:gap-2"><Link href="/legal/about" className="inline-flex min-h-[44px] items-center px-1.5 hover:text-text">About</Link><Link href="/legal/terms" className="inline-flex min-h-[44px] items-center px-1.5 hover:text-text">Terms</Link><Link href="/legal/privacy" className="inline-flex min-h-[44px] items-center px-1.5 hover:text-text">Privacy</Link><Link href="/legal/refund-policy" className="inline-flex min-h-[44px] items-center px-1.5 hover:text-text">Refunds</Link><Link href="/legal/support" className="inline-flex min-h-[44px] items-center px-1.5 hover:text-text">Support</Link></nav></footer></main>
    <MobileNavigation active={active} menuOpen={menuOpen} onClose={() => setMenuOpen(false)}/><Toast/>
    <Modal open={noticeOpen} title="Notifications" onClose={() => setNoticeOpen(false)} placement="right" className="h-full max-h-none max-w-sm rounded-none border-y-0 border-r-0 border-l border-border bg-surface p-6">
      <div className="pt-5"><h2 className="font-serif text-3xl text-text">Notifications</h2><p className="muted mt-3 text-sm">Your saved release reminders</p>{noticeError && <p role="alert" className="mt-3 text-sm text-danger">{noticeError}</p>}<div className="mt-6 space-y-3">{user ? accountReminders.length ? accountReminders.map(item => <div key={item.id} className="rounded-2xl border border-border bg-raised/40 p-4"><p className="font-semibold text-text">{item.release_title}</p><p className="muted mt-1 text-xs">Email scheduled {formatDate(item.due_at)} · {item.status}</p><button className="mt-3 text-xs font-medium text-accent" onClick={() => void removeAccountReminder(item.release_id)}>Remove reminder</button></div>) : <p className="muted rounded-2xl border border-border p-5 text-sm">No reminders saved yet. Explore upcoming releases in Discover.</p> : state.reminders.length ? state.reminders.map(id => { const release = releases.find(item => item.id === id); return release ? <div key={id} className="rounded-2xl border border-border bg-raised/40 p-4"><p className="font-semibold text-text">{release.title}</p><p className="muted mt-1 text-xs">{formatDate(release.date)}</p><button className="mt-3 text-xs font-medium text-accent" onClick={() => toggleReminder(id)}>Remove reminder</button></div> : null; }) : <p className="muted rounded-2xl border border-border p-5 text-sm">No reminders saved yet. Explore upcoming releases in Discover.</p>}</div><Link href="/discover" onClick={() => setNoticeOpen(false)} className="btn btn-primary mt-6 block w-full text-center">Explore releases</Link><div className="panel mt-6 flex items-start gap-3 p-4"><Info className="shrink-0 text-champagne" size={18}/><p className="muted text-xs leading-5">{user ? 'Email reminders are delivered locally through Mailpit. Push notifications are not configured.' : 'Guest reminders are saved only in this browser and do not send email.'}</p></div></div>
    </Modal>
  </div>;
}
