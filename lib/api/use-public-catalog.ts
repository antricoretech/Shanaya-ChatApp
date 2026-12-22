'use client';

import { useEffect, useState } from 'react';
import { media as fallbackMedia, releases as fallbackReleases } from '../data';
import type { Media, Plan, Release } from '../types';
import type { MediaRecord, ReleaseRecord } from './catalog-client';

function mapMediaRecord(record: MediaRecord): Media {
  return {
    id: record.id,
    title: record.title,
    type: record.kind === 'video' ? 'video' : 'photo',
    collection: record.collection,
    tier: (record.required_plan as Plan) || 'Free',
    image: record.image_url,
    description: record.description,
    duration: record.duration ?? undefined,
  };
}

function mapReleaseRecord(record: ReleaseRecord): Release {
  return {
    id: record.id,
    title: record.title,
    type: record.kind,
    date: record.release_at,
    tier: (record.required_plan as Plan) || 'Free',
    image: record.image_url || '/shanaya-home-4.jpg',
    description: record.description,
  };
}

export function usePublicCatalog() {
  const [media, setMedia] = useState<Media[]>(fallbackMedia);
  const [releases, setReleases] = useState<Release[]>(fallbackReleases);

  useEffect(() => {
    let active = true;
    const load = async () => {
      const [mediaRes, releaseRes] = await Promise.allSettled([
        fetch('/api/v1/media/public', { cache: 'no-store' }),
        fetch('/api/v1/releases?upcoming_only=true', { cache: 'no-store' }),
      ]);
      if (!active) return;

      if (mediaRes.status === 'fulfilled' && mediaRes.value.ok) {
        try {
          const rows = (await mediaRes.value.json()) as MediaRecord[];
          if (Array.isArray(rows) && rows.length > 0) {
            setMedia(rows.map(mapMediaRecord));
          }
        } catch {
          // keep fallback
        }
      }

      if (releaseRes.status === 'fulfilled' && releaseRes.value.ok) {
        try {
          const page = (await releaseRes.value.json()) as { items?: ReleaseRecord[] };
          if (Array.isArray(page?.items) && page.items.length > 0) {
            setReleases(page.items.map(mapReleaseRecord));
          }
        } catch {
          // keep fallback
        }
      }
    };
    void load();
    return () => {
      active = false;
    };
  }, []);

  return { media, releases };
}
