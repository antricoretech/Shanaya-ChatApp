'use client';

import { Bell, CalendarDays } from 'lucide-react';
import type { Release } from '../../lib/types';
import { useShanaya } from '../../lib/app-context';

const formatDate = (value: string) => new Intl.DateTimeFormat('en-IN', { day: 'numeric', month: 'short', year: 'numeric', hour: 'numeric', minute: '2-digit', timeZone: 'Asia/Kolkata', timeZoneName: 'short' }).format(new Date(value));

export function ReleaseCard({ release }: { release: Release }) {
  const { state, toggleReminder } = useShanaya();
  const reminded = state.reminders.includes(release.id);
  return <article className="panel overflow-hidden"><div className="cover h-48 bg-plum"><img src={release.image} alt="Atmospheric editorial preview"/><span className="absolute left-4 top-4 z-10 rounded-full bg-midnight/80 px-3 py-1 text-xs text-champagne">COMING SOON</span></div><div className="space-y-3 p-5"><div className="flex items-center gap-2 text-xs text-champagne"><CalendarDays size={14}/>{formatDate(release.date)}</div><h3 className="font-serif text-3xl">{release.title}</h3><p className="muted text-sm">{release.description}</p><div className="flex items-center justify-between text-xs text-lavender"><span>{release.type}</span><span>{release.tier}</span></div><button onClick={() => toggleReminder(release.id)} className={`btn flex w-full items-center justify-center gap-2 ${reminded ? 'btn-outline' : 'btn-primary'}`}><Bell size={16}/>{reminded ? 'Reminder saved' : 'Remind me'}</button></div></article>;
}
