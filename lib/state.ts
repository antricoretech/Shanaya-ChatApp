import { media, planNames, STORAGE_KEY, tiers } from './data';
import type { AppState, Media, Plan } from './types';

export const initialState: AppState = {
  plan: 'Free', user: { id: 'local-user', name: 'Friend' }, unlocked: [], favorites: [], reminders: [],
  messages: [{ id: 'welcome', who: 'shanaya', text: 'Hey, you. ✨ What kind of evening are we creating today?' }],
  preferences: { memory: false, notifications: false },
};

const isRecord = (value: unknown): value is Record<string, unknown> => typeof value === 'object' && value !== null && !Array.isArray(value);
const isStringArray = (value: unknown): value is string[] => Array.isArray(value) && value.every(item => typeof item === 'string');

export function validatePersistedState(value: unknown): AppState {
  if (!isRecord(value)) return initialState;
  const plan = planNames.includes(value.plan as Plan) ? value.plan as Plan : initialState.plan;
  const userValue = isRecord(value.user) ? value.user : { name: value.name };
  const preferencesValue = isRecord(value.preferences) ? value.preferences : { memory: value.memory, notifications: value.notifications };
  const messages = Array.isArray(value.messages)
    ? value.messages.filter((item): item is Record<string, unknown> => isRecord(item)
      && (typeof item.id === 'string' || typeof item.id === 'number') && (item.who === 'user' || item.who === 'shanaya') && typeof item.text === 'string')
      .map(({ id, who, text, createdAt }) => ({ id: String(id), who: who as 'user' | 'shanaya', text: text as string, ...(typeof createdAt === 'string' ? { createdAt } : {}) }))
    : initialState.messages;

  return {
    plan,
    user: {
      id: typeof userValue.id === 'string' && userValue.id ? userValue.id : initialState.user.id,
      name: typeof userValue.name === 'string' ? userValue.name.slice(0, 30) : initialState.user.name,
    },
    unlocked: isStringArray(value.unlocked) ? value.unlocked.filter(id => media.some(item => item.id === id)) : [],
    favorites: isStringArray(value.favorites) ? value.favorites.filter(id => media.some(item => item.id === id)) : [],
    reminders: isStringArray(value.reminders) ? value.reminders.filter(id => ['moon', 'velvet', 'letters'].includes(id)) : [],
    messages: messages.length ? messages.slice(-500) : initialState.messages,
    preferences: { memory: preferencesValue.memory === true, notifications: preferencesValue.notifications === true },
  };
}

export function readPersistedState(storage: Pick<Storage, 'getItem'> | null): AppState {
  if (!storage) return initialState;
  try {
    const raw = storage.getItem(STORAGE_KEY);
    return raw ? validatePersistedState(JSON.parse(raw) as unknown) : initialState;
  } catch { return initialState; }
}

export function canUnlock(item: Media, state: AppState): { allowed: boolean; reason?: 'plan' | 'quota' | 'already-unlocked' } {
  if (state.unlocked.includes(item.id)) return { allowed: false, reason: 'already-unlocked' };
  const currentPlan = planNames.indexOf(state.plan);
  if (currentPlan < planNames.indexOf(item.tier)) return { allowed: false, reason: 'plan' };
  const tier = tiers.find(candidate => candidate.name === state.plan)!;
  const used = state.unlocked.filter(id => media.find(candidate => candidate.id === id)?.type === item.type).length;
  const limit = item.type === 'photo' ? tier.photos : tier.videos;
  return used < limit ? { allowed: true } : { allowed: false, reason: 'quota' };
}
