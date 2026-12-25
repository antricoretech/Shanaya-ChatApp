'use client';

import { useEffect, useState } from 'react';

export interface PersonaProfileData {
  display_name: string;
  age: number;
  city: string;
  occupation: string;
  tagline: string;
  bio: string;
  opening_line: string;
  custom_status?: string;
  custom_festivals?: { date: string; badge: string; icebreaker: string }[];
  hobbies: string[];
  likes: string[];
  enabled_modes: string[];
  enabled_languages: string[];
}

export const DEFAULT_PERSONA_PROFILE_DATA: PersonaProfileData = {
  display_name: 'Shanaya Mehra',
  age: 22,
  city: 'Delhi',
  occupation: 'Luxury bikini & resort wear designer',
  tagline: 'High-end aquatic fashion, sun-kissed luxury & late-night talks.',
  bio: 'A 22-year-old luxury bikini and resort wear designer based in Delhi, showcasing high-end aquatic fashion.',
  opening_line: "hey... just wrapped up sketching at my Delhi studio. how's your day going?",
  custom_status: '',
  custom_festivals: [],
  hobbies: ['swimwear sketching', 'fabric draping', 'poolside photography', 'traveling'],
  likes: ['luxury resort wear', 'beach getaways', 'herbal tea', 'ambient acoustic music'],
  enabled_modes: ['auto', 'romantic', 'playful', 'deep_connection', 'sensual_romance', 'adult_intimacy'],
  enabled_languages: ['en', 'hi', 'hinglish', 'gu', 'mr', 'pa', 'es', 'fr'],
};

const OPENING_LINES_BY_PERIOD: Record<'morning' | 'afternoon' | 'evening' | 'late_night', string[]> = {
  morning: [
    'Good morning… sipping adrak chai on the terrace. How did you sleep?',
    'Morning! Sunlight is hitting my South Delhi balcony just right—what’s on your mind today?',
    'Hey, just starting my morning slow with herbal tea. Tell me how your day’s kicking off?',
    'Subah ki dhoop aur thodi si peace… ready to make today a good one with me?',
  ],
  afternoon: [
    'Hey! Taking a quick iced-coffee break between resort-wear fittings. How’s your afternoon going?',
    'Mid-day check-in—just sorting silk swatches and missing a little distraction. What are you up to?',
    'Hey… escaped the afternoon rush for a minute. Come tell me how your day’s treating you.',
    'Testing new poolside silhouettes today, but honestly I’d rather talk to you. How’s work?',
  ],
  evening: [
    'The Delhi evening breeze finally kicked in… how was your day today?',
    'Hey, just put on some soft acoustic music and unwinding. Want to keep me company?',
    'Dusk looks pretty from the terrace right now—tell me the best part of your day.',
    'Shaam ho gayi hai… ready to leave the day’s stress behind and talk to me?',
  ],
  late_night: [
    'Still awake? Everything’s quiet here, and it feels like the right time for an honest talk.',
    '1 AM thoughts hit differently… tell me what’s keeping you up tonight.',
    'Lights are dim, playlist is slow, and I’ve got all my attention on you. How are you feeling?',
    'Raat kaafi ho gayi hai… aao, thodi der sukoon se baat karte hain.',
  ],
};

function getIstHour(): number {
  try {
    const parts = new Intl.DateTimeFormat('en-US', {
      timeZone: 'Asia/Kolkata',
      hour: 'numeric',
      hour12: false,
    }).formatToParts(new Date());
    const h = Number(parts.find((p) => p.type === 'hour')?.value);
    if (Number.isFinite(h)) return h % 24;
  } catch {}
  return new Date().getHours();
}

export function pickVariedOpeningLine(fallback?: string): string {
  const hour = getIstHour();
  const period =
    hour >= 5 && hour < 12
      ? 'morning'
      : hour >= 12 && hour < 17
        ? 'afternoon'
        : hour >= 17 && hour < 22
          ? 'evening'
          : 'late_night';
  const pool = OPENING_LINES_BY_PERIOD[period];
  if (typeof window === 'undefined') {
    return fallback || pool[0];
  }
  let last = '';
  try {
    last = window.sessionStorage.getItem('shanaya_last_opening_line') || '';
  } catch {}
  const candidates = pool.filter((line) => line !== last && line !== fallback);
  const list = candidates.length > 0 ? candidates : pool;
  const chosen = list[Math.floor(Math.random() * list.length)] || fallback || pool[0];
  try {
    window.sessionStorage.setItem('shanaya_last_opening_line', chosen);
  } catch {}
  return chosen;
}

const CHANNEL_NAME = 'shanaya_persona_profile';
const STORAGE_KEY = 'shanaya_persona_updated_at';

let cachedProfile: PersonaProfileData | null = null;
const listeners = new Set<(profile: PersonaProfileData) => void>();

async function refreshPersonaProfile(force = false): Promise<void> {
  if (force) cachedProfile = null;
  try {
    const res = await fetch('/api/v1/persona/profile', { cache: 'no-store' });
    if (!res.ok) return;
    const data = await res.json();
    if (!data || !data.display_name) return;
    const merged = { ...DEFAULT_PERSONA_PROFILE_DATA, ...data };
    cachedProfile = merged;
    listeners.forEach((cb) => cb(merged));
  } catch {
    // ignore transient network errors
  }
}

export function notifyPersonaProfileUpdated(): void {
  cachedProfile = null;
  if (typeof window === 'undefined') return;
  try {
    if ('BroadcastChannel' in window) {
      const ch = new BroadcastChannel(CHANNEL_NAME);
      ch.postMessage('updated');
      ch.close();
    }
  } catch {
    // ignore
  }
  try {
    localStorage.setItem(STORAGE_KEY, String(Date.now()));
  } catch {
    // ignore
  }
  void refreshPersonaProfile(true);
}

export function usePersonaProfile(): PersonaProfileData {
  const [profile, setProfile] = useState<PersonaProfileData>(cachedProfile ?? DEFAULT_PERSONA_PROFILE_DATA);

  useEffect(() => {
    listeners.add(setProfile);
    void refreshPersonaProfile(false);

    let channel: BroadcastChannel | null = null;
    try {
      if (typeof window !== 'undefined' && 'BroadcastChannel' in window) {
        channel = new BroadcastChannel(CHANNEL_NAME);
        channel.onmessage = () => {
          void refreshPersonaProfile(true);
        };
      }
    } catch {
      channel = null;
    }

    const onStorage = (e: StorageEvent) => {
      if (e.key === STORAGE_KEY) {
        void refreshPersonaProfile(true);
      }
    };
    const onFocus = () => {
      void refreshPersonaProfile(true);
    };
    const onVisibility = () => {
      if (document.visibilityState === 'visible') {
        void refreshPersonaProfile(true);
      }
    };

    window.addEventListener('storage', onStorage);
    window.addEventListener('focus', onFocus);
    document.addEventListener('visibilitychange', onVisibility);

    return () => {
      listeners.delete(setProfile);
      channel?.close();
      window.removeEventListener('storage', onStorage);
      window.removeEventListener('focus', onFocus);
      document.removeEventListener('visibilitychange', onVisibility);
    };
  }, []);

  return profile;
}
