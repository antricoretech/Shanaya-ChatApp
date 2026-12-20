'use client';

import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { media, STORAGE_KEY } from './data';
import { canUnlock, initialState, readPersistedState } from './state';
import type { AppState, Media, Plan, ToastMessage } from './types';

type AppContextValue = {
  state: AppState; ready: boolean; toast: ToastMessage | null;
  update: (patch: Partial<AppState>) => void;
  showToast: (message: string) => void; dismissToast: () => void;
  sendMessage: (text: string) => void; toggleFavorite: (id: string) => void;
  toggleReminder: (id: string) => void; unlockMedia: (item: Media) => boolean;
  switchPlan: (plan: Plan) => void; reset: () => void;
};

const Context = createContext<AppContextValue | null>(null);

export function AppProvider({ children }: { children: React.ReactNode }) {
  const [state, setState] = useState<AppState>(initialState);
  const [ready, setReady] = useState(false);
  const [toast, setToast] = useState<ToastMessage | null>(null);

  useEffect(() => {
    try { setState(readPersistedState(window.localStorage)); } catch { setState(initialState); }
    setReady(true);
  }, []);
  useEffect(() => {
    if (!ready) return;
    try { window.localStorage.setItem(STORAGE_KEY, JSON.stringify(state)); } catch { /* Storage can be disabled or full. */ }
  }, [ready, state]);
  useEffect(() => {
    if (!toast) return;
    const timeout = window.setTimeout(() => setToast(null), 3200);
    return () => window.clearTimeout(timeout);
  }, [toast]);

  const update = useCallback((patch: Partial<AppState>) => setState(current => ({ ...current, ...patch })), []);
  const showToast = useCallback((message: string) => setToast({ id: Date.now(), message }), []);
  const dismissToast = useCallback(() => setToast(null), []);
  const sendMessage = useCallback((text: string) => {
    const clean = text.trim();
    if (!clean) return;
    const userMessage = { id: `${Date.now()}-user`, who: 'user' as const, text: clean, createdAt: new Date().toISOString() };
    setState(current => ({ ...current, messages: [...current.messages, userMessage] }));
    window.setTimeout(() => {
      const lower = clean.toLowerCase();
      const reply = lower.includes('story')
        ? 'Imagine a rooftop under a violet sky, where every little light in the city has a story of its own. Which one shall we follow? 🌙'
        : lower.includes('romantic') || lower.includes('flirt')
          ? 'Then let’s make this a little magical: soft music, warm lights, and a conversation that goes wherever your imagination takes us. ✨'
          : lower.includes('photo') || lower.includes('moment')
            ? 'I have a few lovely Moments waiting in the gallery. You can explore the collections whenever you like. 💗'
            : 'I love that direction. Tell me a little more — shall we make it playful, thoughtful, or wonderfully unexpected? ✨';
      setState(current => ({ ...current, messages: [...current.messages, { id: `${Date.now()}-shanaya`, who: 'shanaya', text: reply, createdAt: new Date().toISOString() }] }));
    }, 850);
  }, []);
  const toggleFavorite = useCallback((id: string) => setState(current => ({
    ...current, favorites: current.favorites.includes(id) ? current.favorites.filter(item => item !== id) : [...current.favorites, id],
  })), []);
  const toggleReminder = useCallback((id: string) => {
    const removing = state.reminders.includes(id);
    setState(current => ({ ...current, reminders: removing ? current.reminders.filter(item => item !== id) : [...current.reminders, id] }));
    setToast({ id: Date.now(), message: removing ? 'Reminder removed.' : 'Reminder saved in this browser. Sign in to sync reminders.' });
  }, [state.reminders]);
  const unlockMedia = useCallback((item: Media) => {
    const decision = canUnlock(item, state);
    if (!decision.allowed) {
      if (decision.reason === 'already-unlocked') showToast('Already unlocked — enjoy your Moment.');
      else if (decision.reason === 'plan') showToast(`${item.tier} membership required.`);
      else showToast('Guest preview limit reached. Sign in to continue.');
      return false;
    }
    setState(current => ({ ...current, unlocked: [...current.unlocked, item.id] }));
    showToast(`Unlocked ${item.title}!`);
    return true;
  }, [showToast, state]);
  const switchPlan = useCallback((plan: Plan) => setState(current => ({ ...current, plan })), []);
  const reset = useCallback(() => {
    setState(initialState);
    try { window.localStorage.removeItem(STORAGE_KEY); } catch { /* Ignore unavailable storage. */ }
  }, []);

  const value = useMemo(() => ({ state, ready, toast, update, showToast, dismissToast, sendMessage, toggleFavorite, toggleReminder, unlockMedia, switchPlan, reset }),
    [state, ready, toast, update, showToast, dismissToast, sendMessage, toggleFavorite, toggleReminder, unlockMedia, switchPlan, reset]);
  return <Context.Provider value={value}>{children}</Context.Provider>;
}

export function useShanaya() {
  const context = useContext(Context);
  if (!context) throw new Error('useShanaya must be used within AppProvider');
  return context;
}

export function countUnlocked(type: Media['type'], unlocked: string[]) {
  return unlocked.filter(id => media.find(item => item.id === id)?.type === type).length;
}
