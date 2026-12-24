'use client';

import React, { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import { ArrowRight, Sparkles } from 'lucide-react';
import { MonetizationStatusBanner } from '../components/monetization/MonetizationStatusBanner';

interface PublicOffer {
  id: string;
  slug: string;
  title: string;
  description: string;
  badge_text: string | null;
  cta_label: string;
  cta_url: string;
  creative_url: string | null;
  starts_at: string | null;
  ends_at: string | null;
}

export default function OffersPage() {
  const router = useRouter();
  const [items, setItems] = useState<PublicOffer[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    let active = true;
    const load = async () => {
      try {
        const res = await fetch('/api/v1/promotions/offers?page=/offers', { cache: 'no-store' });
        if (!res.ok) throw new Error('Unable to load offers right now.');
        const data = (await res.json()) as { items?: PublicOffer[] };
        if (!active) return;
        const list = data.items || [];
        setItems(list);
        for (const o of list) {
          void fetch('/api/v1/promotions/events', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              entity_type: 'offer',
              entity_id: o.id,
              event_type: 'impression',
              device_type: window.innerWidth < 640 ? 'mobile' : 'desktop',
              page_path: '/offers',
            }),
          }).catch(() => {});
        }
      } catch (e: unknown) {
        if (active) setError(e instanceof Error ? e.message : 'Unable to load offers.');
      } finally {
        if (active) setLoading(false);
      }
    };
    void load();
    return () => { active = false; };
  }, []);

  const handleCta = (offer: PublicOffer) => {
    void fetch('/api/v1/promotions/events', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        entity_type: 'offer',
        entity_id: offer.id,
        event_type: 'click',
        device_type: window.innerWidth < 640 ? 'mobile' : 'desktop',
        page_path: '/offers',
      }),
    }).catch(() => {});
    if (offer.cta_url.startsWith('/')) {
      router.push(offer.cta_url);
    } else {
      window.open(offer.cta_url, '_blank', 'noopener,noreferrer');
    }
  };

  return (
    <div className="mx-auto max-w-5xl px-4 py-8 space-y-6">
      <div className="space-y-2">
        <div className="inline-flex items-center gap-2 rounded-full border border-[var(--border)] bg-[var(--surface)] px-3 py-1 text-xs font-medium text-[var(--accent)]">
          <Sparkles size={13} /> Featured Announcements &amp; Offers
        </div>
        <h1 className="font-serif text-3xl sm:text-4xl font-semibold text-[var(--text)]">
          Shanaya OfferWall
        </h1>
        <p className="text-sm text-[var(--text)]/70 max-w-2xl">
          Explore current announcements, seasonal highlights, and special access showcases.
        </p>
        <div className="flex flex-wrap gap-2 pt-1">
          <MonetizationStatusBanner feature="chat" />
          <MonetizationStatusBanner feature="image_requests" />
        </div>
      </div>

      {error && (
        <div className="rounded-2xl border border-rose-500/30 bg-rose-500/10 p-4 text-xs text-rose-300">
          {error}
        </div>
      )}

      {loading ? (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
          {[1, 2].map((n) => (
            <div key={n} className="h-64 rounded-3xl border border-[var(--border)] bg-[var(--surface)] animate-pulse" />
          ))}
        </div>
      ) : items.length === 0 ? (
        <div className="rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-10 text-center space-y-2">
          <p className="font-serif text-xl text-[var(--text)]">No active offers right now</p>
          <p className="text-xs text-[var(--text)]/65">Check back soon for upcoming Shanaya announcements and highlights.</p>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
          {items.map((o) => (
            <article key={o.id} className="rounded-3xl border border-[var(--border)] bg-[var(--surface)] overflow-hidden flex flex-col justify-between transition hover:border-[var(--accent)]">
              {o.creative_url && (
                <img src={o.creative_url} alt={o.title} className="w-full h-auto max-h-64 object-contain bg-[#17131E]" />
              )}
              <div className="p-6 space-y-3 flex-1 flex flex-col justify-between">
                <div className="space-y-2">
                  {o.badge_text && (
                    <span className="inline-block rounded-full bg-[var(--accent)]/15 px-2.5 py-0.5 text-[11px] font-semibold text-[var(--accent)]">
                      {o.badge_text}
                    </span>
                  )}
                  <h2 className="font-serif text-2xl font-semibold text-[var(--text)]">{o.title}</h2>
                  <p className="text-sm text-[var(--text)]/75 leading-relaxed">{o.description}</p>
                </div>
                <div className="pt-3">
                  <button
                    type="button"
                    onClick={() => handleCta(o)}
                    className="inline-flex items-center gap-2 rounded-full bg-[var(--accent)] px-5 py-2.5 text-xs font-semibold text-white transition hover:brightness-110"
                  >
                    {o.cta_label} <ArrowRight size={14} />
                  </button>
                </div>
              </div>
            </article>
          ))}
        </div>
      )}
    </div>
  );
}
