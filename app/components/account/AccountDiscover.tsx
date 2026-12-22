'use client';

import { Bell, CalendarDays, LockKeyhole, MessageCircle, Search } from 'lucide-react';
import Link from 'next/link';
import { useEffect, useMemo, useState } from 'react';
import { useAuth } from '../../../lib/auth-context';
import type { ReleaseRecord, ReminderRecord } from '../../../lib/api/catalog-client';

const formatDate = (value: string) =>
  new Intl.DateTimeFormat('en-IN', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
    timeZone: 'Asia/Kolkata',
    timeZoneName: 'short',
  }).format(new Date(value));

export function AccountDiscover() {
  const { transport } = useAuth();
  const [items, setItems] = useState<ReleaseRecord[]>([]);
  const [reminders, setReminders] = useState<ReminderRecord[]>([]);
  const [interests, setInterests] = useState<string[]>([]);
  const [search, setSearch] = useState('');
  const [category, setCategory] = useState('All');
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [message, setMessage] = useState('');

  const load = async () => {
    setLoading(true);
    setError('');
    try {
      const [page, reminderItems, saved] = await Promise.all([
        transport.request<{ items: ReleaseRecord[] }>('/releases'),
        transport.request<ReminderRecord[]>('/releases/reminders'),
        transport.request<{ categories: string[] }>('/releases/interests'),
      ]);
      setItems(page.items);
      setReminders(reminderItems);
      setInterests(saved.categories);
    } catch (reason) {
      if (!(reason instanceof DOMException && reason.name === 'AbortError')) {
        setError('Upcoming releases could not be loaded. Retry to reconnect.');
      }
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [transport]);

  const categories = useMemo(() => ['All', ...new Set(items.map(item => item.category))], [items]);
  const filtered = useMemo(
    () =>
      items.filter(
        item =>
          (category === 'All' || item.category === category) &&
          `${item.title} ${item.kind} ${item.description}`.toLowerCase().includes(search.toLowerCase())
      ),
    [category, items, search]
  );

  const toggleInterest = (value: string) =>
    setInterests(previous =>
      previous.includes(value) ? previous.filter(item => item !== value) : [...previous, value]
    );

  const saveInterests = async () => {
    setBusy(true);
    setError('');
    setMessage('');
    try {
      const saved = await transport.request<{ categories: string[] }>('/releases/interests', {
        method: 'PUT',
        body: { categories: interests },
      });
      setInterests(saved.categories);
      setMessage('Your interests are saved to your account.');
    } catch (reason) {
      if (!(reason instanceof DOMException && reason.name === 'AbortError')) {
        setError(reason instanceof Error ? reason.message : 'Interests could not be saved.');
      }
    } finally {
      setBusy(false);
    }
  };

  const toggleReminder = async (item: ReleaseRecord) => {
    setBusy(true);
    setError('');
    setMessage('');
    try {
      if (item.reminded) {
        await transport.request<void>(`/releases/${item.id}/reminder`, { method: 'DELETE' });
      } else {
        await transport.request<ReminderRecord>(`/releases/${item.id}/reminder`, {
          method: 'POST',
          body: {},
        });
      }
      await load();
      setMessage(
        item.reminded ? 'Email reminder removed.' : 'Email reminder saved to your account.'
      );
    } catch (reason) {
      if (!(reason instanceof DOMException && reason.name === 'AbortError')) {
        setError(reason instanceof Error ? reason.message : 'Reminder could not be saved.');
      }
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="space-y-6 border-t border-white/10 pt-8">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <p className="text-xs tracking-[.2em] text-rose">
            UPCOMING RELEASES ({reminders.length} REMINDERS)
          </p>
          <h2 className="mt-1 font-serif text-3xl sm:text-4xl">Coming Soon</h2>
        </div>
        <div className="relative sm:w-64">
          <Search size={16} className="absolute left-3 top-3.5 text-lavender" />
          <input
            value={search}
            onChange={event => setSearch(event.target.value)}
            className="input !py-2.5 !pl-9 text-sm"
            placeholder="Search releases"
            aria-label="Search releases"
          />
        </div>
      </div>

      <section className="panel space-y-4 p-5">
        <div>
          <h3 className="font-serif text-2xl">Your interests</h3>
          <p className="muted mt-1 text-sm">Choose categories to save with your account.</p>
        </div>
        <div className="flex flex-wrap gap-2">
          {[...new Set(items.map(item => item.category))].map(value => (
            <button
              key={value}
              disabled={busy}
              onClick={() => toggleInterest(value)}
              aria-pressed={interests.includes(value)}
              className={`chip ${interests.includes(value) ? 'active' : 'text-blush'}`}
            >
              {value}
            </button>
          ))}
        </div>
        <button disabled={busy} onClick={() => void saveInterests()} className="btn btn-outline">
          Save interests
        </button>
      </section>

      <div className="flex flex-wrap gap-2">
        {categories.map(value => (
          <button
            key={value}
            onClick={() => setCategory(value)}
            className={`chip ${category === value ? 'active' : 'text-blush'}`}
          >
            {value}
          </button>
        ))}
      </div>
      {error && (
        <p role="alert" className="panel p-4 text-sm text-blush">
          {error}
          <button className="ml-3 underline" onClick={() => void load()}>
            Retry
          </button>
        </p>
      )}
      {message && (
        <p role="status" className="text-sm text-blush">
          {message}
        </p>
      )}
      {loading ? (
        <p role="status" className="muted">
          Loading releases…
        </p>
      ) : filtered.length ? (
        <div className="grid gap-5 lg:grid-cols-2 xl:grid-cols-3">
          {filtered.map(item => (
            <article key={item.id} className="panel overflow-hidden">
              <div className="cover relative h-48 overflow-hidden bg-plum">
                {item.image_url && (
                  <img
                    src={item.image_url}
                    alt={item.title}
                    className="h-full w-full scale-110 object-cover object-top blur-md brightness-75"
                  />
                )}
                <div className="absolute inset-0 z-10 flex flex-col items-center justify-center bg-black/25 backdrop-blur-[2px]">
                  <span className="inline-flex items-center gap-1.5 rounded-full border border-white/20 bg-midnight/75 px-3 py-1 text-xs font-medium text-champagne shadow-lg">
                    <LockKeyhole size={12} />
                    Preview Locked
                  </span>
                </div>
                <span className="absolute left-4 top-4 z-10 rounded-full bg-midnight/80 px-3 py-1 text-xs text-champagne">
                  {item.synthetic ? 'CURATED DROP' : new Date(item.release_at).getTime() < Date.now() ? 'RELEASED' : 'COMING SOON'}
                </span>
              </div>
              <div className="space-y-3 p-5">
                <div className="flex items-center gap-2 text-xs text-champagne">
                  <CalendarDays size={14} />
                  {formatDate(item.release_at)}
                </div>
                <h3 className="font-serif text-3xl">{item.title}</h3>
                <p className="muted text-sm">{item.description}</p>
                <div className="flex items-center justify-between text-xs text-lavender">
                  <span>{item.kind}</span>
                  <span>{item.required_plan}</span>
                </div>
                <div className="flex gap-2">
                  <button
                    disabled={busy}
                    onClick={() => void toggleReminder(item)}
                    className={`btn flex flex-1 items-center justify-center gap-2 text-xs ${
                      item.reminded ? 'btn-outline' : 'btn-primary'
                    }`}
                  >
                    <Bell size={15} />
                    {item.reminded ? 'Remove email reminder' : 'Email me before release'}
                  </button>
                  <Link
                    href={`/chat?prompt=${encodeURIComponent(`Tell me a little preview about ${item.title}`)}`}
                    className="btn btn-outline flex items-center justify-center gap-1.5 text-xs"
                  >
                    <MessageCircle size={14} />
                    Chat
                  </Link>
                </div>
              </div>
            </article>
          ))}
        </div>
      ) : (
        <div className="panel py-20 text-center">
          <p>No releases match your search.</p>
          <button
            className="mt-4 text-blush underline"
            onClick={() => {
              setCategory('All');
              setSearch('');
            }}
          >
            Reset filters
          </button>
        </div>
      )}
    </section>
  );
}
