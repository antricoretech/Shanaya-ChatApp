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
