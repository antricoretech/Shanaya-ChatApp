import type { ConversationMode } from './api/account-client';

export const CHAT_STARTERS = [
  { id: 'adult_intimacy', label: 'Adult Intimacy', emoji: '🔥', mode: 'adult_intimacy', message: 'Shanaya, tell me honestly about how you view passion and vulnerability in relationships.' },
  { id: 'sensual', label: 'Sensual Romance', emoji: '💋', mode: 'sensual_romance', message: 'Stay close with me tonight... tell me what you find irresistible about our conversations.' },
  { id: 'romance', label: 'Romantic Noir', emoji: '🌹', mode: 'romantic', message: 'The night is quiet. Stay close with me and tell me something romantic.' },
  { id: 'whisper', label: 'Whisper Sweet', emoji: '✨', mode: 'romantic', message: 'Kuch pyaar bhari baat kaho… tell me something only for us tonight.' },
  { id: 'late-night', label: 'Late-night talk', emoji: '🌙', mode: 'deep_connection', message: 'I would love a thoughtful late-night conversation.' },
  { id: 'surprise', label: 'Surprise me', emoji: '💫', mode: 'auto', message: 'Surprise me with a warm conversation.' },
] as const satisfies readonly { id: string; label: string; emoji: string; mode: ConversationMode; message: string }[];

export type ChatStarter = (typeof CHAT_STARTERS)[number];
