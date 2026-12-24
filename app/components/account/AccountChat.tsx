'use client';
import { FormEvent, useEffect, useMemo, useRef, useState } from 'react';
import Link from 'next/link';
import { PersonaPreview } from './PersonaPreview';
import { ArrowDown, ArrowLeft, ArrowUp, Camera, CheckCheck, Download, Lock, MoreHorizontal, Sparkles, Trash2, Square, Images, X, Archive, ArchiveRestore } from 'lucide-react';
import { useAuth } from '../../../lib/auth-context';
import type { ApiModels, Conversation, ConversationMode, SavedMessage } from '../../../lib/api/account-client';
import type { CreditSummary } from '../../../lib/api/credits-client';
import { MonetizationStatusBanner } from '../monetization/MonetizationStatusBanner';
import { CHAT_STARTERS, type ChatStarter } from '../../../lib/chat-starters';
import { usePersonaProfile } from '../../../lib/use-persona-profile';
import { getDynamicLiveStatus, isLikelyPhotoRequest } from '../../../lib/live-status';
import { detectConversationLanguage, pickNextImagePrompt, pickQuickReplies } from '../../../lib/chat-prompt-pools';

const PORTRAIT_LOOKS = [
  { src: '/shanaya-portrait.jpg', label: 'Studio Portrait' },
  { src: '/shanaya-home-1.jpg', label: 'Delhi Atelier' },
  { src: '/shanaya-home-3.jpg', label: 'Poolside Resort' },
  { src: '/shanaya-home-4.jpg', label: 'Golden Hour' },
];

const modes: { value: ConversationMode; label: string }[] = [
  { value: 'auto', label: 'Auto' },
  { value: 'romantic', label: 'Romantic' },
  { value: 'sensual_romance', label: 'Sensual Romance' },
  { value: 'adult_intimacy', label: 'Adult Intimacy (18+)' },
  { value: 'playful', label: 'Playful' },
  { value: 'deep_connection', label: 'Deep Connection' },
];

const IMAGE_MARKDOWN_RE = /!\[([^\]]*)\]\((\/api\/v1\/conversations\/[a-f0-9-]+\/generated-images\/[a-f0-9]{32}\.(?:jpg|png|webp|svg))\)/g;

function extractConversationImages(messages: SavedMessage[], approvedText: string): { src: string; alt: string }[] {
  const seen = new Set<string>();
  const found: { src: string; alt: string }[] = [];
  const scan = (text: string) => {
    IMAGE_MARKDOWN_RE.lastIndex = 0;
    let match: RegExpExecArray | null;
    while ((match = IMAGE_MARKDOWN_RE.exec(text)) !== null) {
      const src = match[2];
      if (!seen.has(src)) {
        seen.add(src);
        found.push({ src, alt: match[1] || 'Shanaya' });
      }
    }
  };
  for (const m of messages) scan(m.content);
  if (approvedText) scan(approvedText);
  return found;
}

type MessageSegment =
  | { kind: 'text'; text: string }
  | { kind: 'image'; src: string; alt: string };

function splitMessageSegments(content: string): MessageSegment[] {
  IMAGE_MARKDOWN_RE.lastIndex = 0;
  const segments: MessageSegment[] = [];
  let lastIndex = 0;
  let match: RegExpExecArray | null;
  while ((match = IMAGE_MARKDOWN_RE.exec(content)) !== null) {
    const beforeText = content.slice(lastIndex, match.index).trim();
    if (beforeText) {
      segments.push({ kind: 'text', text: beforeText });
    }
    segments.push({ kind: 'image', src: match[2], alt: match[1] || 'Shanaya' });
    lastIndex = match.index + match[0].length;
  }
  const tail = content.slice(lastIndex).trim();
  if (tail) {
    segments.push({ kind: 'text', text: tail });
  }
  return segments.length > 0 ? segments : [{ kind: 'text', text: content }];
}

export function AccountChat() {
  const personaProfile = usePersonaProfile();
  const { user, transport } = useAuth();
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [defaultMode, setDefaultMode] = useState<ConversationMode>('auto');
  const [adultOptIn, setAdultOptIn] = useState(false);
  const [showOptInModal, setShowOptInModal] = useState(false);
  const [pendingMode, setPendingMode] = useState<ConversationMode | null>(null);
  const [cursor, setCursor] = useState<string | null>(null);
  const [current, setCurrent] = useState<Conversation | null>(null);
  const [messages, setMessages] = useState<SavedMessage[]>([]);
  const [before, setBefore] = useState<number | null>(null);
  const [draft, setDraft] = useState('');
  const [busy, setBusy] = useState(false);
  const [historyLoading, setHistoryLoading] = useState(false);
  const [error, setError] = useState('');
  const [attempt, setAttempt] = useState<ApiModels['GenerationOutput'] | null>(null);
  const [approvedText, setApprovedText] = useState('');
  const [lightboxImage, setLightboxImage] = useState<{ src: string; alt: string } | null>(null);
  const [showProfileRail, setShowProfileRail] = useState(false);
  const [portraitIndex, setPortraitIndex] = useState(0);
  useEffect(() => {
    if (lightboxImage) return;
    const id = window.setInterval(() => {
      setPortraitIndex(prev => (prev + 1) % PORTRAIT_LOOKS.length);
    }, 4500);
    return () => window.clearInterval(id);
  }, [lightboxImage]);
  const toggleReaction = async (messageId: string, emoji: string) => {
    if (!current) return;
    const target = messages.find(m => m.id === messageId);
    const previous = target?.reaction ?? null;
    const nextReaction = previous === emoji ? null : emoji;
    setMessages(prev => prev.map(m => (m.id === messageId ? { ...m, reaction: nextReaction } : m)));
    try {
      const updated = await transport.request<SavedMessage>(`/conversations/${current.id}/messages/${messageId}/reaction`, {
        method: 'PATCH',
        body: { reaction: nextReaction },
      });
      if (alive.current) {
        setMessages(prev => prev.map(m => (m.id === messageId ? updated : m)));
      }
    } catch (reason) {
      if (alive.current) {
        setMessages(prev => prev.map(m => (m.id === messageId ? { ...m, reaction: previous } : m)));
      }
      report(reason);
    }
  };
  const [readingPhase, setReadingPhase] = useState(false);
  const [pacingHold, setPacingHold] = useState(false);
  const [showJumpToBottom, setShowJumpToBottom] = useState(false);
  const [showMoreMenu, setShowMoreMenu] = useState(false);
  const [chipSeed, setChipSeed] = useState(0);
  const [creditSummary, setCreditSummary] = useState<CreditSummary | null>(null);
  const composerRef = useRef<HTMLTextAreaElement | null>(null);
  useEffect(() => {
    if (!lightboxImage && !showProfileRail && !showOptInModal) return;
    const onEsc = (e: KeyboardEvent) => {
      if (e.key !== 'Escape') return;
      if (lightboxImage) setLightboxImage(null);
      else if (showProfileRail) setShowProfileRail(false);
      else if (showOptInModal) { setShowOptInModal(false); setPendingMode(null); }
    };
    window.addEventListener('keydown', onEsc);
    return () => window.removeEventListener('keydown', onEsc);
  }, [lightboxImage, showProfileRail, showOptInModal]);
  const [statusTick, setStatusTick] = useState(0);
  useEffect(() => {
    const id = window.setInterval(() => setStatusTick(t => t + 1), 60000);
    return () => window.clearInterval(id);
  }, []);
  const liveStatus = useMemo(
    () =>
      getDynamicLiveStatus({
        userSeed: user?.id ?? current?.id ?? 'guest',
        customOverride: personaProfile.custom_status,
        customFestivals: personaProfile.custom_festivals,
      }),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [user?.id, current?.id, personaProfile.custom_status, personaProfile.custom_festivals, statusTick]
  );
  const lastUserContent = useMemo(() => {
    for (let i = messages.length - 1; i >= 0; i--) {
      if (messages[i].role === 'user') return messages[i].content;
    }
    return '';
  }, [messages]);
  const expectingPhoto = isLikelyPhotoRequest(lastUserContent);
  const conversationImages = useMemo(() => extractConversationImages(messages, approvedText), [messages, approvedText]);
  const stream = useRef<AbortController | null>(null);
  const scroll = useRef<HTMLDivElement | null>(null);
  const nearBottom = useRef(true);
  const activeAttempt = !!attempt && ['pending', 'running', 'cancelling'].includes(attempt.status);
  useEffect(() => {
    if (nearBottom.current && scroll.current) {
      scroll.current.scrollTop = scroll.current.scrollHeight;
    }
  }, [messages, approvedText, activeAttempt, readingPhase, pacingHold, expectingPhoto, attempt?.status]);
  useEffect(() => {
    if (!user) return;
    let active = true;
    void transport.request<CreditSummary>('/credits/summary').then(res => {
      if (active) {
        setCreditSummary(res);
        window.dispatchEvent(new CustomEvent('shanaya:credits-updated', { detail: { balance: res.balance } }));
      }
    }).catch(() => {});
    return () => { active = false; };
  }, [user, transport, busy, activeAttempt]);
  const selection = useRef(0);
  const alive = useRef(true);
  const retry = useRef<{ id: string; content: string } | null>(null);
  const creation = useRef<string | null>(null);
  const requestedConversation = useRef('');
  const requestedStarter = useRef('');
  const report = (reason: unknown) => { if (alive.current && !(reason instanceof DOMException && reason.name === 'AbortError')) setError(reason instanceof Error ? reason.message : 'Please try again.'); };
  const list = async (next?: string) => {
    const page = await transport.request<ApiModels['ConversationPage']>(`/conversations${next ? `?cursor=${encodeURIComponent(next)}` : ''}`);
    if (!alive.current) return page;
    setConversations(previous => next ? [...previous, ...page.items] : page.items); setCursor(page.next_cursor);
    return page;
  };
  useEffect(() => { alive.current = true; void Promise.all([list(), transport.request<ApiModels['PreferencesOutput']>('/me/preferences')])
    .then(([page, preferences]) => {
      if (alive.current) {
        setDefaultMode(preferences.default_conversation_mode);
        setAdultOptIn(Boolean(preferences.adult_intimacy_opt_in));
        const params = new URLSearchParams(window.location.search);
        const requested = params.get('conversation');
        const starterId = params.get('starter');
        const promptParam = params.get('prompt');
        let pendingMessage: string | undefined;
        let pendingMode: ConversationMode | undefined;
        let unrecognizedStarter = false;
        if (starterId && !requested && requestedStarter.current !== starterId) {
          requestedStarter.current = starterId;
          const starter = CHAT_STARTERS.find(item => item.id === starterId);
          window.history.replaceState(window.history.state, '', window.location.pathname);
          if (starter) {
            pendingMessage = starter.message;
            pendingMode = starter.mode;
          } else {
            unrecognizedStarter = true;
          }
        } else if (promptParam && !requested && requestedStarter.current !== promptParam) {
          requestedStarter.current = promptParam;
          pendingMessage = promptParam;
          window.history.replaceState(window.history.state, '', window.location.pathname);
        }

        if (!requested && page && page.items.length > 0) {
          const primary = page.items.find(item => !item.archived_at) ?? page.items[0];
          void open(primary, pendingMessage);
        } else if (!requested && (!page || page.items.length === 0) && !unrecognizedStarter) {
          void create({ mode: pendingMode ?? preferences.default_conversation_mode, message: pendingMessage });
        }
      }
    }).catch(report);
    return () => { alive.current = false; selection.current++; stream.current?.abort(); }; }, [transport]); // eslint-disable-line react-hooks/exhaustive-deps
  const open = async (conversation: Conversation, initialDraft?: string) => {
    nearBottom.current = true; stream.current?.abort(); setAttempt(null); setApprovedText('');
    const generation = ++selection.current;
    requestedConversation.current = conversation.id;
    setCurrent(conversation); setMessages([]); setBefore(null); setDraft(initialDraft ?? ''); retry.current = null; setError(''); setHistoryLoading(true);
    if (typeof window !== 'undefined' && !initialDraft) {
      window.history.replaceState(window.history.state, '', `/chat?conversation=${encodeURIComponent(conversation.id)}`);
    }
    try {
      const [detail, history] = await Promise.all([transport.request<Conversation>(`/conversations/${conversation.id}`), transport.request<ApiModels['MessagePage']>(`/conversations/${conversation.id}/messages`)]);
      if (alive.current && generation === selection.current) { setCurrent(detail); setMessages(history.items); setBefore(history.next_before_sequence);
        const latest = history.items.at(-1);
        if (latest?.role === 'user') {
          const attempts = await transport.request<ApiModels['GenerationPage']>(`/conversations/${conversation.id}/generations?user_message_id=${latest.id}`);
          if (alive.current && generation === selection.current) setAttempt(attempts.items[0] ?? null);
        }
      }
    } catch (reason) { if (generation === selection.current) report(reason); }
    finally { if (alive.current && generation === selection.current) setHistoryLoading(false); }
  };
  useEffect(() => {
    const requested = new URLSearchParams(window.location.search).get('conversation');
    if (!requested || requestedConversation.current === requested) return;
    requestedConversation.current = requested;
    const existing = conversations.find(item => item.id === requested);
    const resolve = existing ? Promise.resolve(existing) : transport.request<Conversation>(`/conversations/${encodeURIComponent(requested)}`);
    void resolve.then(open).catch(() => {
      if (!alive.current) return;
      requestedConversation.current = '';
      if (typeof window !== 'undefined') {
        window.history.replaceState(window.history.state, '', '/chat');
      }
      if (conversations.length > 0) {
        const primary = conversations.find(item => !item.archived_at) ?? conversations[0];
        void open(primary);
      } else {
        void create({ mode: defaultMode });
      }
    });
  }, [conversations, current?.id, transport]); // eslint-disable-line react-hooks/exhaustive-deps
  const create = async (starter?: { message?: string; mode?: ConversationMode }) => {
    setBusy(true); setError('');
    creation.current ??= crypto.randomUUID();
    try {
      const value = await transport.request<Conversation>('/conversations', { method: 'POST', body: { client_request_id: creation.current, mode: starter?.mode ?? defaultMode, title: 'New conversation' } satisfies ApiModels['ConversationInput'] });
      creation.current = null;
      if (!alive.current) return;
      await list(); await open(value);
      if (starter && alive.current) {
        if (starter?.message) setDraft(starter.message);
        if (typeof window !== 'undefined') {
          window.history.replaceState(window.history.state, '', '/chat');
        }
      }
    } catch (reason) { report(reason); } finally { if (alive.current) setBusy(false); }
  };
  const syncAttempt = async (value: ApiModels['GenerationOutput'], conversation: Conversation, selected: number) => {
    if (!alive.current || selected !== selection.current) return;
    setAttempt(value);
    if (value.status === 'completed' && value.assistant_message) {
      const message = value.assistant_message;
      setMessages(previous => previous.some(item => item.id === message.id) ? previous : [...previous, message]); setApprovedText('');
      const detail = await transport.request<Conversation>(`/conversations/${conversation.id}`);
      if (alive.current && selected === selection.current) setCurrent(detail);
      await list();
    }
  };
  const recover = async (conversation = current) => {
    if (!conversation) return;
    const selected = selection.current;
    const values = await transport.request<ApiModels['GenerationPage']>(`/conversations/${conversation.id}/generations`);
    if (!alive.current || selected !== selection.current) return;
    if (values.items[0]) await syncAttempt(values.items[0], conversation, selected);
  };
  useEffect(() => {
    if (!activeAttempt || !current || stream.current) return;
    const timer = setInterval(() => { void recover().catch(report); }, 1500);
    return () => clearInterval(timer);
  }, [attempt?.id, attempt?.status, current?.id, busy]); // eslint-disable-line react-hooks/exhaustive-deps
  const generate = async (conversation: Conversation, message: SavedMessage, prior: ApiModels['GenerationOutput'] | null = null) => {
    const selected = selection.current;
    const available = await transport.request<ApiModels['InferenceStatus']>('/inference/status');
    if (!alive.current || selected !== selection.current) return;
    if (available.status === 'disabled') return;
    if (available.status !== 'ready') throw new Error('Your message is saved. Shanaya is temporarily unavailable — retry in a moment.');
    let value = prior?.status === 'pending' ? prior : await transport.request<ApiModels['GenerationOutput']>(`/conversations/${conversation.id}/generations`, { method: 'POST', body: {
      client_generation_id: crypto.randomUUID(), user_message_id: message.id, expected_conversation_version: conversation.version,
      ...(prior && ['failed', 'cancelled'].includes(prior.status) ? { retry_of_generation_id: prior.id } : {}),
    } satisfies ApiModels['GenerationInput'] });
    if (!alive.current || selected !== selection.current) return;
    const startedAt = performance.now();
    const jitter = (min: number, max: number) => min + Math.random() * (max - min);
    const readDelayMs = Math.round(
      Math.min(3800, 1200 + message.content.trim().length * 18) * jitter(0.85, 1.15)
    );
    setReadingPhase(true);
    setPacingHold(true);
    const readTimer = window.setTimeout(() => {
      if (alive.current) setReadingPhase(false);
    }, readDelayMs);
    setAttempt(value); setApprovedText('');
    const controller = new AbortController(); stream.current = controller;
    try {
      await transport.streamGeneration(conversation.id, value.id, event => {
        if (!alive.current || selected !== selection.current) return;
        if (event.type === 'text_delta') {
          setApprovedText(previous => previous + event.text);
          if (isLikelyPhotoRequest(message.content)) {
            setReadingPhase(false);
            setPacingHold(false);
          }
        }
        else if (event.type === 'generation_started') setAttempt(event.generation);
        else if (event.type === 'generation_completed') { value = event.generation; }
        else if (event.type === 'generation_failed') { setError("Shanaya couldn't reply right now. Please tap Retry reply in a moment."); }
        else if (event.type === 'generation_cancelled') setError(`Generation stopped (${event.reason}).`);
      }, controller.signal);
    } finally {
      window.clearTimeout(readTimer);
      if (stream.current === controller) stream.current = null;
      if (alive.current && selected === selection.current) {
        const saved = await transport.request<ApiModels['GenerationOutput']>(`/conversations/${conversation.id}/generations/${value.id}`);
        if (saved.status === 'completed' && saved.assistant_message && !isLikelyPhotoRequest(message.content)) {
          const cleanReplyLen = saved.assistant_message.content.replace(/!\[[^\]]*\]\([^)]+\)/g, '').trim().length;
          const typingMs = Math.round((1800 + cleanReplyLen * 42) * jitter(0.85, 1.15));
          const targetMs = Math.min(16500, Math.max(3500, readDelayMs + typingMs));
          const remaining = targetMs - (performance.now() - startedAt);
          if (remaining > 0) {
            if (alive.current) setReadingPhase(false);
            await new Promise(resolve => window.setTimeout(resolve, remaining));
          }
        }
        if (alive.current) {
          setReadingPhase(false);
          setPacingHold(false);
        }
        await syncAttempt(saved, conversation, selected);
      }
    }
  };
  const sendText = async (rawContent: string) => {
    if (!current || !rawContent.trim() || busy || activeAttempt) return;
    const selected = selection.current; const conversation = current; const content = rawContent;
    if (!retry.current || retry.current.content !== content) retry.current = { id: crypto.randomUUID(), content };
    setBusy(true); setError(''); setAttempt(null); setApprovedText(''); nearBottom.current = true;
    try {
      const message = await transport.request<SavedMessage>(`/conversations/${conversation.id}/messages`, { method: 'POST', body: { client_message_id: retry.current.id, content } satisfies ApiModels['MessageInput'] });
      if (!alive.current || selected !== selection.current) return;
      setMessages(previous => previous.some(item => item.id === message.id) ? previous : [...previous, message]);
      if (rawContent === draft) setDraft('');
      retry.current = null;
      const detail = await transport.request<Conversation>(`/conversations/${conversation.id}`);
      if (!alive.current || selected !== selection.current) return;
      setCurrent(detail); await list(); await generate(detail, message);
    } catch (reason) { if (selected === selection.current) { report(reason); void recover(conversation).catch(report); } }
    finally { if (alive.current && selected === selection.current) setBusy(false); }
  };
  const send = async (event: FormEvent) => {
    event.preventDefault();
    await sendText(draft);
  };
  const retryGeneration = async () => {
    const last = messages.at(-1); if (!current || last?.role !== 'user' || busy) return;
    setBusy(true); setError('');
    try {
      const detail = await transport.request<Conversation>(`/conversations/${current.id}`);
      const latest = await transport.request<ApiModels['GenerationPage']>(`/conversations/${current.id}/generations?user_message_id=${last.id}`);
      const saved = latest.items[0] ?? null;
      if (saved?.status === 'running' || saved?.status === 'cancelling' || saved?.status === 'completed') await syncAttempt(saved, detail, selection.current);
      else await generate(detail, last, saved);
    } catch (reason) { report(reason); } finally { if (alive.current) setBusy(false); }
  };
  const stop = async () => {
    if (!current || !attempt) return;
    const controller = stream.current; const selected = selection.current;
    try { const result = await transport.request<ApiModels['GenerationOutput']>(`/conversations/${current.id}/generations/${attempt.id}/cancel`, { method: 'POST' }); if (alive.current && selected === selection.current) setAttempt(result); }
    catch (reason) { report(reason); }
    finally { controller?.abort(); }
  };
  const change = async (patch: Pick<ApiModels['ConversationUpdate'], 'mode' | 'archived'>) => {
    if (!current) return; setBusy(true); setError('');
    try {
      if (activeAttempt) await stop();
      const detail = await transport.request<Conversation>(`/conversations/${current.id}`);
      const value = await transport.request<Conversation>(`/conversations/${current.id}`, { method: 'PATCH', body: { expected_version: detail.version, ...patch } satisfies ApiModels['ConversationUpdate'] });
      if (alive.current) { setCurrent(value); setApprovedText(''); await recover(value); await list(); }
    } catch (reason) { report(reason); } finally { if (alive.current) setBusy(false); }
  };
  const handleModeChange = (newMode: ConversationMode) => {
    if (newMode === 'adult_intimacy' && !adultOptIn) {
      setPendingMode(newMode);
      setShowOptInModal(true);
      return;
    }
    void change({ mode: newMode });
  };
  const confirmAdultOptIn = async () => {
    try {
      await transport.request<ApiModels['PreferencesOutput']>('/me/preferences', {
        method: 'PATCH',
        body: {
          release_notifications: false,
          default_conversation_mode: defaultMode,
          language_preference: 'auto',
          adult_intimacy_opt_in: true,
        },
      });
      setAdultOptIn(true);
      setShowOptInModal(false);
      if (pendingMode) {
        void change({ mode: pendingMode });
        setPendingMode(null);
      }
    } catch (reason) { report(reason); }
  };
  const erase = async () => {
    if (!current || !window.confirm('Permanently delete this conversation and its messages?')) return;
    setBusy(true); setError('');
    try {
      await transport.request<void>(`/conversations/${current.id}`, { method: 'DELETE' });
      if (alive.current) {
        selection.current++;
        requestedConversation.current = '';
        if (typeof window !== 'undefined') {
          window.history.replaceState(window.history.state, '', '/chat');
        }
        setCurrent(null); setMessages([]); setDraft('');
        const page = await list();
        if (alive.current && page && page.items.length > 0) {
          const nextConv = page.items.find(item => !item.archived_at) ?? page.items[0];
          await open(nextConv);
        } else if (alive.current) {
          await create({ mode: defaultMode });
        }
      }
    } catch (reason) { report(reason); } finally { if (alive.current) setBusy(false); }
  };
  const older = async () => {
    if (!current || before === null) return;
    const generation = selection.current; setHistoryLoading(true);
    try {
      const page = await transport.request<ApiModels['MessagePage']>(`/conversations/${current.id}/messages?before_sequence=${before}`);
      if (alive.current && generation === selection.current) { setMessages(previous => [...page.items, ...previous]); setBefore(page.next_before_sequence); }
    } catch (reason) { report(reason); } finally { if (alive.current && generation === selection.current) setHistoryLoading(false); }
  };
  const formatTime = (iso?: string) => {
    if (!iso) return '';
    try {
      return new Intl.DateTimeFormat('en-IN', { hour: 'numeric', minute: '2-digit' }).format(new Date(iso));
    } catch {
      return '';
    }
  };
  const getDayKey = (iso?: string) => {
    if (!iso) return '';
    const d = new Date(iso);
    return Number.isNaN(d.getTime()) ? '' : `${d.getFullYear()}-${d.getMonth()}-${d.getDate()}`;
  };
  const formatDayLabel = (iso?: string) => {
    if (!iso) return '';
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return '';
    const now = new Date();
    const todayKey = `${now.getFullYear()}-${now.getMonth()}-${now.getDate()}`;
    const yest = new Date(now);
    yest.setDate(now.getDate() - 1);
    const yestKey = `${yest.getFullYear()}-${yest.getMonth()}-${yest.getDate()}`;
    const key = `${d.getFullYear()}-${d.getMonth()}-${d.getDate()}`;
    if (key === todayKey) return 'Today';
    if (key === yestKey) return 'Yesterday';
    return new Intl.DateTimeFormat('en-IN', { day: 'numeric', month: 'short' }).format(d);
  };
  useEffect(() => {
    const el = composerRef.current;
    if (!el) return;
    el.style.height = 'auto';
    el.style.height = `${Math.min(el.scrollHeight, 120)}px`;
  }, [draft]);
  const activeLook = PORTRAIT_LOOKS[portraitIndex % PORTRAIT_LOOKS.length];
  const triggerRailPrompt = (prompt: string) => {
    if (!current || current.archived_at || historyLoading) return;
    setShowProfileRail(false);
    if (!busy && !activeAttempt) {
      void sendText(prompt);
    } else {
      setDraft(prompt);
    }
  };
  const railPrompts = [
    { icon: '👙', label: 'Studio sketch', prompt: 'What are you sketching in your Delhi studio today?' },
    { icon: '✨', label: 'Resort look', prompt: 'Tell me about your favourite luxury resort wear piece.' },
    { icon: '🌙', label: 'Right now', prompt: liveStatus.icebreaker },
  ];
  const profileRailContent = (
    <div className="space-y-3.5">
      <div className="group relative overflow-hidden rounded-2xl border border-border bg-surface shadow-lg">
        <div className="absolute inset-x-2.5 top-2.5 z-10 flex gap-1">
          {PORTRAIT_LOOKS.map((look, idx) => (
            <button
              key={look.src}
              type="button"
              aria-label={`View ${look.label}`}
              onClick={() => setPortraitIndex(idx)}
              className={`h-1 flex-1 rounded-full transition-all ${idx === portraitIndex ? 'bg-[#F2EDE9] shadow-[0_0_8px_rgba(242,237,233,0.7)]' : 'bg-white/30 hover:bg-white/60'}`}
            />
          ))}
        </div>
        <button
          type="button"
          onClick={() => setPortraitIndex(prev => (prev + 1) % PORTRAIT_LOOKS.length)}
          className="block w-full text-left"
          title="Tap to switch look"
        >
          <img
            src={activeLook.src}
            alt={`${personaProfile.display_name} — ${activeLook.label}`}
            className="aspect-[4/5] w-full object-cover object-top transition duration-500 group-hover:scale-[1.03]"
          />
        </button>
        <div className="pointer-events-none absolute inset-x-0 bottom-0 h-32 bg-gradient-to-t from-black/85 via-black/50 to-transparent" />
        <button
          type="button"
          aria-label="Expand portrait"
          onClick={() => setLightboxImage({ src: activeLook.src, alt: `${personaProfile.display_name} — ${activeLook.label}` })}
          className="absolute right-2.5 top-5 z-10 rounded-full border border-white/20 bg-black/45 px-2 py-0.5 text-[10px] font-medium text-white/95 backdrop-blur-md transition hover:border-rose/50 hover:bg-black/65"
        >
          {activeLook.label}
        </button>
        <div className="absolute inset-x-3 bottom-3 z-10 space-y-1.5">
          <div className="flex items-center justify-between gap-2">
            <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-400/25 bg-emerald-500/20 px-2 py-0.5 text-[10px] font-medium text-emerald-200 backdrop-blur-md">
              <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-emerald-400" />
              Online
            </span>
            <button
              type="button"
              onClick={() => triggerRailPrompt(liveStatus.icebreaker)}
              className="max-w-[155px] truncate rounded-full border border-white/20 bg-black/45 px-2 py-0.5 text-[10px] text-amber-200 backdrop-blur-md transition hover:border-rose/50 hover:text-white"
              title="Tap to ask about this"
            >
              {liveStatus.badge}
            </button>
          </div>
          <div>
            <h3 className="font-serif text-xl leading-tight text-white drop-shadow">
              {personaProfile.display_name}, {personaProfile.age}
            </h3>
            <p className="text-[11px] font-medium text-[#F7DCE6]">{personaProfile.city} · Swimwear &amp; Resort Designer</p>
          </div>
        </div>
      </div>

      <div className="rounded-2xl border border-[var(--border)] bg-[var(--raised)]/60 p-3 space-y-2.5">
        <p className="text-xs leading-relaxed text-[var(--text)]/85">{personaProfile.bio}</p>
        <div className="flex flex-wrap gap-1.5">
          {railPrompts.map(item => (
            <button
              key={item.label}
              type="button"
              disabled={!current || !!current.archived_at || historyLoading}
              onClick={() => triggerRailPrompt(item.prompt)}
              className="inline-flex items-center gap-1 rounded-full border border-border bg-surface px-2.5 py-1 text-[11px] font-medium text-text transition hover:border-accent/50 hover:bg-selected hover:text-accent disabled:opacity-40"
            >
              <span>{item.icon}</span>
              <span>{item.label}</span>
            </button>
          ))}
        </div>
      </div>

      <div className="rounded-2xl border border-border bg-raised/50 p-3 space-y-2.5">
        <div className="flex items-center justify-between text-xs">
          <span className="font-medium text-text">Chat Photos ({conversationImages.length})</span>
          <a href="/moments" className="text-[11px] font-medium text-accent hover:underline">All Moments →</a>
        </div>
        {conversationImages.length > 0 ? (
          <div className="grid grid-cols-2 gap-2">
            {conversationImages.map(img => (
              <button
                key={img.src}
                type="button"
                onClick={() => setLightboxImage(img)}
                className="group overflow-hidden rounded-xl border border-border transition hover:border-rose/50"
              >
                <img src={img.src} alt={img.alt} className="aspect-[3/4] w-full object-cover transition duration-300 group-hover:scale-105" />
              </button>
            ))}
          </div>
        ) : (
          <button
            type="button"
            disabled={!current || !!current.archived_at || historyLoading}
            onClick={() => triggerRailPrompt('Can you send me a cute candid selfie right now?')}
            className="flex w-full items-center gap-3 rounded-xl border border-dashed border-accent/35 bg-surface/80 p-3 text-left transition hover:border-accent/70 disabled:opacity-40"
          >
            <span className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-selected text-accent">
              <Camera size={16} />
            </span>
            <span className="min-w-0">
              <span className="block text-xs font-medium text-text">Ask for a candid selfie</span>
              <span className="block text-[11px] text-muted">Tap to start your private gallery</span>
            </span>
          </button>
        )}
      </div>

      <div className="grid grid-cols-2 gap-2">
        <a
          href="/moments"
          className="flex items-center justify-center gap-1.5 rounded-xl border border-border bg-raised/50 px-3 py-2 text-xs font-medium text-text transition hover:border-accent/40 hover:bg-selected"
        >
          <Images size={13} className="text-accent" />
          <span>Moments</span>
        </a>
        <a
          href="/discover"
          className="flex items-center justify-center gap-1.5 rounded-xl border border-border bg-raised/50 px-3 py-2 text-xs font-medium text-text transition hover:border-champagne/40 hover:bg-selected"
        >
          <Sparkles size={13} className="text-champagne" />
          <span>Discover</span>
        </a>
      </div>
    </div>
  );
  return <div className="-mx-4 -mt-4 grid h-[calc(100dvh-6.25rem)] min-h-[420px] max-w-6xl gap-4 sm:mx-auto sm:mt-0 md:h-[calc(100dvh-10.5rem)] xl:grid-cols-[1fr_280px]">
    <section className="relative flex min-h-0 flex-col overflow-hidden rounded-none border-b border-border bg-surface shadow-glow sm:rounded-[28px] sm:border">
      <header className="relative z-20 flex flex-nowrap items-center justify-between gap-2 border-b border-border bg-surface/90 px-3 py-2.5 backdrop-blur-xl sm:px-5 sm:py-3">
        <div className="pointer-events-none absolute -left-8 -top-8 h-24 w-44 rounded-full bg-[#C77D96]/15 blur-2xl" />
        <div className="flex min-w-0 flex-1 items-center gap-2 sm:gap-2.5">
          <Link
            href="/home"
            aria-label="Back to home"
            className="grid h-8 w-8 shrink-0 place-items-center rounded-full border border-border bg-[var(--color-surface-elevated)] text-[var(--color-text)] md:hidden"
          >
            <ArrowLeft size={15} />
          </Link>
          <div className="relative shrink-0">
            <img src="/shanaya-portrait.jpg" alt="Shanaya" className="h-9 w-9 rounded-full object-cover ring-2 ring-[#C77D96]/50 sm:h-10 sm:w-10"/>
            <span className="absolute bottom-0 right-0 h-2.5 w-2.5 rounded-full border-2 border-[var(--surface)] bg-emerald-400"/>
          </div>
          <div className="min-w-0">
            <div className="flex items-center gap-2">
              <p className="truncate font-serif text-sm font-semibold text-[var(--color-text)] sm:text-base">{personaProfile.display_name}</p>
              <button
                type="button"
                title="Tap to ask about this"
                onClick={() => { if (current && !current.archived_at) setDraft(liveStatus.icebreaker); }}
                className="hidden sm:inline-flex max-w-[180px] truncate items-center rounded-full border border-border bg-raised/50 px-2.5 py-0.5 text-[10px] text-champagne transition hover:border-rose/40 hover:bg-raised"
              >
                {liveStatus.badge}
              </button>
            </div>
            <p className="truncate text-[11px] text-[var(--color-text-muted)]">
              {activeAttempt && !readingPhase && (!approvedText || pacingHold)
                ? expectingPhoto
                  ? 'sending photo…'
                  : 'typing…'
                : 'Online · South Delhi'}
            </p>
            <div className="sr-only">{current && <PersonaPreview conversation={current}/>}</div>
          </div>
        </div>
        <div className="relative flex shrink-0 items-center gap-1.5">
          {creditSummary && (
            <Link
              href="/credits"
              className="inline-flex items-center gap-1 rounded-full border border-[#D5AE78]/45 bg-[#D5AE78]/10 px-2.5 py-1 text-[11px] font-semibold text-[#D5AE78] transition hover:bg-[#D5AE78]/20"
            >
              <span>{creditSummary.balance} cr</span>
            </Link>
          )}
          <button
            type="button"
            aria-label="Conversation options"
            aria-expanded={showMoreMenu}
            onClick={() => setShowMoreMenu((prev) => !prev)}
            className="grid h-9 w-9 place-items-center rounded-full border border-border bg-[var(--color-surface-elevated)] text-[var(--color-text-muted)] transition hover:border-rose/40 hover:text-[var(--color-text)]"
          >
            <MoreHorizontal size={17} />
          </button>

          {showMoreMenu && (
            <>
              <div className="fixed inset-0 z-30" onClick={() => setShowMoreMenu(false)} aria-hidden="true" />
              <div className="absolute right-0 top-11 z-40 w-48 overflow-hidden rounded-2xl border border-border bg-surface p-1.5 text-xs shadow-2xl">
                <button
                  type="button"
                  onClick={() => { setShowMoreMenu(false); setShowProfileRail(true); }}
                  className="xl:hidden flex w-full items-center gap-2.5 rounded-xl px-3 py-2 text-left text-[var(--color-text)] transition hover:bg-raised"
                >
                  <Images size={14} className="text-[var(--color-accent)]" />
                  <span>Gallery {conversationImages.length > 0 ? `(${conversationImages.length})` : ''}</span>
                </button>
                {current && (
                  <>
                    <button
                      type="button"
                      aria-label={current.archived_at ? 'Restore conversation' : 'Archive conversation'}
                      disabled={historyLoading || (busy && !activeAttempt)}
                      onClick={() => { setShowMoreMenu(false); void change({ archived: !current.archived_at }); }}
                      className="flex w-full items-center gap-2.5 rounded-xl px-3 py-2 text-left text-[var(--color-text)] transition hover:bg-raised disabled:opacity-50"
                    >
                      {current.archived_at ? <ArchiveRestore size={14} /> : <Archive size={14} />}
                      <span>{current.archived_at ? 'Restore chat' : 'Archive chat'}</span>
                    </button>
                    <button
                      type="button"
                      aria-label="Delete conversation"
                      disabled={busy}
                      onClick={() => { setShowMoreMenu(false); void erase(); }}
                      className="flex w-full items-center gap-2.5 rounded-xl px-3 py-2 text-left text-danger transition hover:bg-rose/10 disabled:opacity-50"
                    >
                      <Trash2 size={14} />
                      <span>Clear chat</span>
                    </button>
                  </>
                )}
              </div>
            </>
          )}
        </div>
      </header>

      <div
        ref={scroll}
        onScroll={() => {
          const node = scroll.current;
          if (!node) return;
          const distFromBottom = node.scrollHeight - node.scrollTop - node.clientHeight;
          nearBottom.current = distFromBottom < 100;
          setShowJumpToBottom(distFromBottom > 240);
        }}
        style={{ backgroundImage: 'radial-gradient(rgba(233,198,181,0.05) 1px, transparent 1px)', backgroundSize: '20px 20px' }}
        className="scrollbar relative min-h-0 flex-1 overflow-y-auto px-3.5 py-4 sm:px-6"
        aria-live="polite"
      >
        <div className="mx-auto w-full max-w-3xl">
          {messages.length > 0 && (
            <div className="mx-auto mb-4 flex w-fit items-center gap-1.5 rounded-full border border-border bg-white/[0.04] px-3 py-1 text-[11px] text-lavender/90 backdrop-blur-sm">
              <Lock size={11} className="text-champagne" />
              <span>Private conversation with {personaProfile.display_name}</span>
            </div>
          )}
          {!current && <p className="muted text-center text-sm">Loading your private conversation with Shanaya…</p>}
          {historyLoading && <p role="status" className="muted text-center text-sm">Loading messages…</p>}
          {before !== null && <button className="mx-auto mb-3 block text-xs text-blush hover:underline" disabled={historyLoading} onClick={() => void older()}>Load earlier messages</button>}

          {/* Centered Welcome Card + 3 One-Tap Starters (Empty State) */}
          {current && !historyLoading && messages.length === 0 && !activeAttempt && (
            <div className="mx-auto my-6 flex max-w-sm flex-col items-center text-center space-y-4">
              <div className="relative">
                <img
                  src="/shanaya-portrait.jpg"
                  alt={personaProfile.display_name}
                  className="h-20 w-20 rounded-full object-cover ring-2 ring-[#C77D96]/60 shadow-lg"
                />
                <span className="absolute bottom-1 right-1 h-3 w-3 rounded-full border-2 border-[var(--surface)] bg-emerald-400" />
              </div>
              <div className="space-y-1">
                <h2 className="font-serif text-xl font-semibold text-[var(--color-text)]">{personaProfile.display_name}</h2>
                <p className="text-xs text-[var(--color-text-muted)]">
                  Private conversation
                  {creditSummary && creditSummary.free_messages_remaining > 0
                    ? ` · ${creditSummary.free_messages_remaining} free messages`
                    : ''}
                </p>
              </div>
              <div className="flex w-full flex-col gap-2 pt-1">
                {[
                  "How's your evening going?",
                  'What are you wearing today?',
                  'Send me a candid selfie',
                ].map((promptText) => (
                  <button
                    key={promptText}
                    type="button"
                    disabled={!!current.archived_at || busy}
                    onClick={() => {
                      setDraft(promptText);
                      composerRef.current?.focus();
                    }}
                    className="w-full rounded-full border border-border bg-raised/70 px-4 py-2.5 text-xs font-medium text-[var(--color-text)] transition hover:border-[#C77D96]/60 hover:bg-raised disabled:opacity-50"
                  >
                    {promptText}
                  </button>
                ))}
              </div>
            </div>
          )}
        {messages.map((message, index) => {
          const isAssistant = message.role === 'assistant';
          const prev = messages[index - 1];
          const next = messages[index + 1];
          const dayKey = getDayKey(message.created_at);
          const showDayDivider = Boolean(dayKey && dayKey !== getDayKey(prev?.created_at));
          const sameAsPrev = Boolean(!showDayDivider && prev && prev.role === message.role);
          const sameAsNext = Boolean(next && next.role === message.role && getDayKey(next.created_at) === dayKey);
          const isGroupEnd = !sameAsNext;
          const ts = formatTime(message.created_at);
          const reacted = message.reaction || '';
          const segments = splitMessageSegments(message.content);
          return (
            <div key={message.id}>
              {showDayDivider && (
                <div className="my-4 flex justify-center">
                  <span className="rounded-full border border-border bg-surface/90 px-3 py-0.5 text-[10px] font-medium tracking-wide text-lavender/85 backdrop-blur-sm">
                    {formatDayLabel(message.created_at)}
                  </span>
                </div>
              )}
              <div
                data-message-role={message.role}
                className={`group animate-chat-in flex items-end gap-2 ${sameAsPrev ? 'mt-1.5' : 'mt-4'} ${isAssistant ? 'justify-start' : 'justify-end'}`}
              >
                {isAssistant && (
                  isGroupEnd
                    ? <img src="/shanaya-portrait.jpg" alt="Shanaya" className="mb-1 h-7 w-7 shrink-0 rounded-full border border-rose/30 object-cover"/>
                    : <span className="w-7 shrink-0" aria-hidden="true" />
                )}
                <div className={`relative max-w-[85%] space-y-1.5 sm:max-w-[74%] ${isAssistant ? 'items-start' : 'items-end'} flex flex-col`}>
                  {segments.map((seg, idx) => {
                    const isLastSeg = idx === segments.length - 1;
                    const badge = isAssistant && isLastSeg && reacted ? (
                      <button
                        type="button"
                        title="Remove reaction"
                        aria-label={`Selected reaction ${reacted}, click to remove`}
                        onClick={(e) => { e.stopPropagation(); void toggleReaction(message.id, reacted); }}
                        className="absolute -bottom-2.5 right-2 z-10 inline-flex h-6 min-w-6 items-center justify-center rounded-full border border-rose/50 bg-surface px-1.5 text-xs shadow-md transition hover:scale-110"
                      >
                        {reacted}
                      </button>
                    ) : null;

                    return seg.kind === 'text' ? (
                      <div
                        key={idx}
                        onDoubleClick={isAssistant ? () => void toggleReaction(message.id, '❤️') : undefined}
                        className={`relative whitespace-pre-wrap break-words rounded-[22px] px-4 py-2.5 text-[15px] leading-[1.45] tracking-[-0.01em] shadow-sm ${
                          isAssistant
                            ? 'rounded-tl-md border border-border bg-raised/75 text-text'
                            : 'rounded-tr-md bg-accent font-medium text-on-accent shadow-md'
                        }`}
                      >
                        <div>{seg.text}</div>
                        {ts && isLastSeg && (
                          <span className={`mt-1 flex items-center gap-1 text-[10px] ${isAssistant ? 'text-lavender/60' : 'justify-end text-on-accent/75'}`}>
                            <span>{ts}</span>
                            {!isAssistant && <CheckCheck size={12} className="opacity-80" aria-hidden="true" />}
                          </span>
                        )}
                        {badge}
                      </div>
                    ) : (
                      <div key={`${idx}:${seg.src}`} className="group/img relative" onDoubleClick={isAssistant ? () => void toggleReaction(message.id, '❤️') : undefined}>
                        <div className="relative overflow-hidden rounded-[22px] rounded-tl-md border border-border bg-surface p-1.5 shadow-lg transition hover:border-rose/50">
                          <button
                            type="button"
                            onClick={() => setLightboxImage({ src: seg.src, alt: seg.alt })}
                            className="block text-left focus:outline-none"
                          >
                            <img
                              src={seg.src}
                              alt={seg.alt}
                              className="block aspect-[3/4] max-h-80 w-auto rounded-[16px] object-cover transition group-hover/img:brightness-105"
                            />
                          </button>
                          <a
                            href={seg.src}
                            download={`shanaya-${message.id}.jpg`}
                            onClick={(e) => e.stopPropagation()}
                            className="absolute right-3 top-3 inline-flex items-center gap-1 rounded-full border border-white/20 bg-black/55 px-2.5 py-1 text-[11px] font-medium text-white backdrop-blur-md transition hover:bg-black/75"
                          >
                            <Download size={11} />
                            <span>Save</span>
                          </a>
                          {ts && isLastSeg && (
                            <span className="mt-1 block px-1.5 pb-0.5 text-[10px] text-lavender/65">{ts}</span>
                          )}
                        </div>
                        {badge}
                      </div>
                    );
                  })}
                  {isAssistant && (
                    <div className={`flex items-center gap-1 pt-0.5 transition-opacity ${reacted ? 'opacity-0 group-hover:opacity-100' : 'opacity-80 sm:opacity-0 sm:group-hover:opacity-100'}`}>
                      {['❤️', '✨', '🔥'].map(emoji => (
                        <button
                          key={emoji}
                          type="button"
                          onClick={() => void toggleReaction(message.id, emoji)}
                          className={`rounded-full px-1.5 py-0.5 text-[11px] transition ${
                            reacted === emoji ? 'bg-rose/25 ring-1 ring-rose/50' : 'bg-raised/50 hover:bg-raised'
                          }`}
                        >
                          {emoji}
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            </div>
          );
        })}
        {approvedText && (!readingPhase && (!pacingHold || expectingPhoto)) && (
          <div data-approved-text className="flex items-end gap-2 justify-start mt-4">
            <img src="/shanaya-portrait.jpg" alt="Shanaya" className="mb-1 h-7 w-7 shrink-0 rounded-full border border-rose/30 object-cover"/>
            <div className="flex max-w-[84%] flex-col items-start space-y-2 sm:max-w-[74%]">
              {splitMessageSegments(approvedText).map((seg, idx) =>
                seg.kind === 'text' ? (
                  <div key={idx} className="whitespace-pre-wrap break-words rounded-[22px] rounded-tl-md border border-border bg-raised/75 px-4 py-2.5 text-sm leading-6 text-text">
                    {seg.text}
                  </div>
                ) : (
                  <button
                    key={`${idx}:${seg.src}`}
                    type="button"
                    onClick={() => setLightboxImage({ src: seg.src, alt: seg.alt })}
                    className="block overflow-hidden rounded-[22px] rounded-tl-md border border-border bg-surface p-1.5 text-left shadow-lg"
                  >
                    <img src={seg.src} alt={seg.alt} className="block max-h-80 w-auto rounded-[16px] object-cover"/>
                  </button>
                )
              )}
            </div>
          </div>
        )}
        {activeAttempt && !readingPhase && (!approvedText || pacingHold || expectingPhoto) && (
          <div role="status" className="flex items-end gap-2 justify-start mt-2">
            <img src="/shanaya-portrait.jpg" alt="Shanaya" className="mb-1 h-7 w-7 shrink-0 rounded-full border border-rose/30 object-cover"/>
            {attempt.status === 'cancelling' ? (
              <div className="inline-flex items-center gap-1.5 rounded-[22px] rounded-tl-md border border-border bg-raised/75 px-4 py-2.5 text-xs text-lavender">
                <span>Stopping…</span>
              </div>
            ) : expectingPhoto ? (
              <div className="inline-flex items-center gap-2 rounded-[22px] rounded-tl-md border border-border bg-raised/75 px-4 py-3 text-xs text-blush shadow-sm">
                <Camera size={14} className="animate-pulse text-rose" />
                <span>Sending photo</span>
                <span className="inline-flex items-center gap-1">
                  <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-blush [animation-delay:-0.3s]"/>
                  <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-blush [animation-delay:-0.15s]"/>
                  <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-blush"/>
                </span>
              </div>
            ) : (
              <div className="inline-flex items-center gap-1.5 rounded-[22px] rounded-tl-md border border-border bg-raised/75 px-4 py-3.5 text-xs text-lavender shadow-sm" aria-label="Shanaya is typing">
                <span className="h-2 w-2 animate-bounce rounded-full bg-blush [animation-delay:-0.3s]"/>
                <span className="h-2 w-2 animate-bounce rounded-full bg-blush [animation-delay:-0.15s]"/>
                <span className="h-2 w-2 animate-bounce rounded-full bg-blush"/>
              </div>
            )}
          </div>
        )}
        </div>
      </div>

      {showJumpToBottom && (
        <div className="pointer-events-none relative z-20 flex justify-center">
          <button
            type="button"
            onClick={() => {
              if (scroll.current) scroll.current.scrollTo({ top: scroll.current.scrollHeight, behavior: 'smooth' });
              setShowJumpToBottom(false);
            }}
            className="pointer-events-auto -mt-10 mb-2 inline-flex items-center gap-1.5 rounded-full border border-rose/40 bg-surface/95 px-3 py-1.5 text-xs font-medium text-text shadow-lg backdrop-blur-md transition hover:border-rose/70 hover:bg-raised"
          >
            <span>Jump to latest</span>
            <ArrowDown size={13} className="text-blush" />
          </button>
        </div>
      )}
      {error && <p role="alert" className="px-4 py-2 text-xs text-danger bg-rose/10 border-t border-rose/20">{error}</p>}
      {((messages.at(-1)?.role === 'user' && !busy) || error) && (
        <div className="flex flex-wrap gap-4 border-t border-border px-4 py-1.5 text-xs text-blush">
          {messages.at(-1)?.role === 'user' && !busy && (!activeAttempt || attempt?.status === 'pending') && <button type="button" onClick={() => void retryGeneration()}>{attempt?.status === 'pending' ? 'Continue reply' : 'Retry reply'}</button>}
          {current && (error || attempt?.status === 'pending') && <button type="button" onClick={() => void recover().catch(report)}>Refresh status</button>}
        </div>
      )}

      <form onSubmit={send} className="relative mx-auto w-full max-w-3xl px-3.5 py-2 sm:px-5 sm:py-2.5">
        {/* Rotating Romantic & Intimate Quick-Reply Chips (Active Thread) */}
        {current && messages.length > 0 && !activeAttempt && !busy && !current.archived_at && (
          <div className="mb-2 flex items-center gap-2 overflow-x-auto pb-0.5 no-scrollbar">
            {pickQuickReplies(messages.length + chipSeed, 8, detectConversationLanguage(messages)).map((chip) => (
              <button
                key={chip.label}
                type="button"
                onClick={() => {
                  setDraft(chip.prompt);
                  setChipSeed((s) => s + 1);
                  composerRef.current?.focus();
                }}
                className="shrink-0 rounded-full border border-border bg-raised/70 px-3 py-1 text-[11px] font-medium text-[var(--color-text)] transition hover:border-[#C77D96]/60 hover:bg-raised"
              >
                {chip.label}
              </button>
            ))}
          </div>
        )}

        <div className="flex items-end gap-1.5 rounded-[26px] border border-border bg-[var(--surface)]/95 p-1.5 shadow-sm backdrop-blur-md transition focus-within:border-[var(--accent)]/60 focus-within:shadow-[0_0_24px_rgba(199,125,150,0.2)]">
          <button
            type="button"
            title={`Request photo (${creditSummary?.image_request_cost ?? 5} credits)`}
            aria-label="Request photo"
            disabled={!current || !!current.archived_at || historyLoading}
            onClick={() => {
              setDraft((prev) => pickNextImagePrompt(prev));
              composerRef.current?.focus();
            }}
            className="relative grid h-10 w-10 shrink-0 place-items-center rounded-full border border-[#C77D96]/45 bg-[#C77D96]/10 text-[#C77D96] transition hover:bg-[#C77D96]/20 disabled:opacity-40"
          >
            <Camera size={17} />
            <span className="absolute -bottom-1 rounded-full bg-[#17131E] px-1 text-[8px] font-bold text-[#D5AE78] ring-1 ring-[#D5AE78]/40">
              {creditSummary?.image_request_cost ?? 5}cr
            </span>
          </button>
          <textarea
            ref={composerRef}
            rows={1}
            aria-label="Message Shanaya"
            placeholder={current?.archived_at ? 'Restore this conversation to write' : 'Message Shanaya…'}
            className="scrollbar max-h-[120px] min-h-[40px] min-w-0 flex-1 resize-none bg-transparent px-1.5 py-2 text-base sm:text-[15px] leading-snug text-[var(--text)] outline-none focus:outline-none focus-visible:!outline-none placeholder:text-[var(--muted)]"
            maxLength={8000}
            value={draft}
            onChange={e => setDraft(e.target.value)}
            onKeyDown={e => {
              if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                if (current && !current.archived_at && draft.trim() && !busy && !activeAttempt && !historyLoading) {
                  e.currentTarget.form?.requestSubmit();
                }
              }
            }}
            disabled={!current || !!current.archived_at || historyLoading}
          />
          {activeAttempt ? (
            <button type="button" title="Stop generation" aria-label="Stop generation" onClick={() => void stop()} className="grid h-10 w-10 shrink-0 place-items-center rounded-full border border-rose/40 bg-rose/15 text-blush transition hover:bg-rose/25"><Square size={15}/></button>
          ) : (
            <button aria-label="Send message" className="grid h-10 w-10 shrink-0 place-items-center rounded-full bg-gradient-to-br from-[#C77D96] to-[#a95f7a] text-[#17131E] shadow-md transition hover:brightness-110 disabled:opacity-40" disabled={!current || !!current.archived_at || !draft.trim() || busy || activeAttempt || historyLoading}><ArrowUp size={18}/></button>
          )}
        </div>
        {creditSummary && (creditSummary.balance <= 10 || creditSummary.free_messages_remaining <= 3) && (
          <div className="mt-1.5 flex items-center justify-between gap-2 px-2 text-[11px] text-[var(--muted)]">
            <span>
              {creditSummary.free_messages_remaining > 0
                ? `${creditSummary.free_messages_remaining} free messages left`
                : `${creditSummary.balance} credits remaining`}
            </span>
            <Link href="/credits" className="font-medium text-[var(--accent)] hover:underline">
              Buy credits →
            </Link>
          </div>
        )}
        <div className="mt-1.5 px-2">
          <MonetizationStatusBanner feature="chat" />
        </div>
      </form>
      {showOptInModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4">
          <div className="max-w-md rounded-2xl border border-white/20 bg-[#211a28] p-6 text-ivory space-y-4 shadow-2xl">
            <h3 className="font-serif text-2xl text-rose flex items-center gap-2">🔥 Adult Intimacy Mode (18+)</h3>
            <p className="text-sm text-[#e0d1df] leading-relaxed">
              Adult Intimacy mode is a consensual 18+ experience designed for mature relationship discussions, romantic and sensual intimacy, and open conversation.
            </p>
            <ul className="text-xs text-lavender space-y-1 list-disc list-inside">
              <li>Strictly consensual, non-graphic, and adheres to adult safety boundaries.</li>
              <li>No explicit anatomical graphics or clinical descriptions.</li>
              <li>Respects boundaries immediately if you ask to stop or change topics.</li>
              <li>You can withdraw your consent at any time in Profile settings.</li>
            </ul>
            <div className="flex gap-3 pt-2">
              <button
                className="btn btn-primary flex-1"
                onClick={() => void confirmAdultOptIn()}
              >
                Confirm & Enable (18+)
              </button>
              <button
                className="btn btn-outline flex-1"
                onClick={() => { setShowOptInModal(false); setPendingMode(null); }}
              >
                Cancel
              </button>
            </div>
          </div>
        </div>
      )}
    </section>
    <aside className="hidden xl:block scrollbar max-h-[calc(100dvh-10.5rem)] overflow-y-auto rounded-[28px] border border-border bg-surface p-3.5 shadow-sm">{profileRailContent}</aside>
    {showProfileRail && (
      <div className="fixed inset-0 z-50 flex justify-end xl:hidden bg-black/75" onClick={() => setShowProfileRail(false)}>
        <div className="scrollbar h-full w-80 max-w-[88vw] overflow-y-auto border-l border-border bg-surface p-4 shadow-2xl" onClick={e => e.stopPropagation()}>
          <div className="mb-3 flex items-center justify-between"><span className="font-serif text-lg text-text">Shanaya &amp; Gallery</span><button type="button" onClick={() => setShowProfileRail(false)} className="rounded-lg p-1 text-muted hover:text-text"><X size={16}/></button></div>
          {profileRailContent}
        </div>
      </div>
    )}
    {lightboxImage && (
      <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/85 p-4" onClick={() => setLightboxImage(null)}>
        <div className="relative max-h-[90vh] max-w-3xl" onClick={e => e.stopPropagation()}>
          <button type="button" aria-label="Close photo" onClick={() => setLightboxImage(null)} className="absolute -right-2 -top-2 rounded-full bg-charcoal p-2 text-ivory shadow-lg border border-white/20"><X size={16}/></button>
          <img src={lightboxImage.src} alt={lightboxImage.alt} className="max-h-[85vh] w-auto rounded-2xl border border-border object-contain shadow-2xl"/>
        </div>
      </div>
    )}
    </div>;
}
