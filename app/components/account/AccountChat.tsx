'use client';
import { FormEvent, useEffect, useMemo, useRef, useState } from 'react';
import Link from 'next/link';
import { PersonaPreview } from './PersonaPreview';
import { ArrowDown, ArrowUp, Camera, CheckCheck, Lock, Sparkles, Trash2, Square, Images, X, Archive, ArchiveRestore } from 'lucide-react';
import { useAuth } from '../../../lib/auth-context';
import type { ApiModels, Conversation, ConversationMode, SavedMessage } from '../../../lib/api/account-client';
import type { CreditSummary } from '../../../lib/api/credits-client';
import { CHAT_STARTERS, type ChatStarter } from '../../../lib/chat-starters';
import { usePersonaProfile } from '../../../lib/use-persona-profile';
import { getDynamicLiveStatus, isLikelyPhotoRequest } from '../../../lib/live-status';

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
  const [showSparks, setShowSparks] = useState(false);
  const [creditSummary, setCreditSummary] = useState<CreditSummary | null>(null);
  const sparksRef = useRef<HTMLDivElement | null>(null);
  const composerRef = useRef<HTMLTextAreaElement | null>(null);
  useEffect(() => {
    if (!showSparks) return;
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') setShowSparks(false); };
    const onClickOutside = (e: MouseEvent) => {
      if (sparksRef.current && !sparksRef.current.contains(e.target as Node)) setShowSparks(false);
    };
    window.addEventListener('keydown', onKey);
    window.addEventListener('mousedown', onClickOutside);
    return () => { window.removeEventListener('keydown', onKey); window.removeEventListener('mousedown', onClickOutside); };
  }, [showSparks]);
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
  const instantActions = [
    { emoji: '📸', label: 'Snap a Selfie', sub: '1-tap photo', prompt: 'Can you send me a cute candid selfie right now?', style: 'from-rose/18 to-transparent border-rose/25 hover:border-rose/60 hover:from-rose/28' },
    { emoji: '🔥', label: 'Bold Flirt', sub: 'Playful tease', prompt: 'Tell me something bold, playful, and romantic tonight', style: 'from-pink-500/18 to-transparent border-pink-400/25 hover:border-pink-400/60 hover:from-pink-500/28' },
    { emoji: '🎲', label: 'Truth or Dare', sub: 'Fun game', prompt: 'Let’s play Truth or Dare — you go first!', style: 'from-amber-400/15 to-transparent border-champagne/25 hover:border-champagne/60 hover:from-amber-400/25' },
    { emoji: '💬', label: 'Hinglish Vibe', sub: 'Switch style', prompt: 'Hinglish mein baat karte hain, aaj mood kaisa hai?', style: 'from-purple-500/18 to-transparent border-purple-400/25 hover:border-purple-400/60 hover:from-purple-500/28' },
  ];
  const contextPrompts = useMemo(() => {
    const istHour = Number(
      new Intl.DateTimeFormat('en-GB', { timeZone: 'Asia/Kolkata', hour: 'numeric', hour12: false }).format(new Date())
    );
    if (istHour >= 6 && istHour < 12) {
      return [
        { label: '👙 Bikini sketch', prompt: 'Show me the luxury swimwear piece you’re sketching this morning!' },
        { label: '☕ Studio chai', prompt: 'Good morning Shanaya! Having iced matcha or herbal tea at your Delhi studio?' },
      ];
    }
    if (istHour >= 12 && istHour < 18) {
      return [
        { label: '✨ Resort look', prompt: 'What resort-wear outfit are you styling today in Delhi?' },
        { label: '📸 Mirror selfie', prompt: 'Send me a quick mirror selfie from your studio!' },
      ];
    }
    return [
      { label: '🌃 Delhi tonight', prompt: 'How’s your evening going in Delhi tonight?' },
      { label: '🌙 Stay up with me', prompt: 'Stay up with me for a quiet late-night talk' },
    ];
  }, [statusTick]);
  const stream = useRef<AbortController | null>(null);
  const scroll = useRef<HTMLDivElement | null>(null);
  const nearBottom = useRef(true);
  const activeAttempt = !!attempt && ['pending', 'running', 'cancelling'].includes(attempt.status);
  useEffect(() => { if (nearBottom.current && scroll.current) scroll.current.scrollTop = scroll.current.scrollHeight; }, [messages, approvedText, activeAttempt]);
  useEffect(() => {
    if (!user) return;
    let active = true;
    void transport.request<CreditSummary>('/credits/summary').then(res => {
      if (active) setCreditSummary(res);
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
        if (!requested && page && page.items.length > 0) {
          const primary = page.items.find(item => !item.archived_at) ?? page.items[0];
          void open(primary);
        } else if (!requested && (!page || page.items.length === 0) && !requestedStarter.current && !params.has('starter') && !params.has('prompt')) {
          void create({ mode: preferences.default_conversation_mode });
        }
      }
    }).catch(report);
    return () => { alive.current = false; selection.current++; stream.current?.abort(); }; }, [transport]); // eslint-disable-line react-hooks/exhaustive-deps
  const open = async (conversation: Conversation) => {
    nearBottom.current = true; stream.current?.abort(); setAttempt(null); setApprovedText('');
    const generation = ++selection.current;
    requestedConversation.current = conversation.id;
    setCurrent(conversation); setMessages([]); setBefore(null); setDraft(''); retry.current = null; setError(''); setHistoryLoading(true);
    if (typeof window !== 'undefined') {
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
  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const id = params.get('starter');
    const promptParam = params.get('prompt');
    if (id && !params.has('conversation') && requestedStarter.current !== id) {
      requestedStarter.current = id;
      const starter = CHAT_STARTERS.find(item => item.id === id);
      window.history.replaceState(window.history.state, '', window.location.pathname);
      if (starter) void create(starter);
      return;
    }
    if (promptParam && !params.has('conversation') && requestedStarter.current !== promptParam) {
      requestedStarter.current = promptParam;
      window.history.replaceState(window.history.state, '', window.location.pathname);
      void create({ mode: defaultMode, message: promptParam });
    }
  }, []); // eslint-disable-line react-hooks/exhaustive-deps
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
    setReadingPhase(true);
    setPacingHold(true);
    const readTimer = window.setTimeout(() => {
      if (alive.current) setReadingPhase(false);
    }, 600);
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
        if (saved.status === 'completed' && saved.assistant_message) {
          const replyLen = saved.assistant_message.content.length;
          const targetMs = Math.min(6000, 2800 + replyLen * 18);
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
    setShowSparks(false);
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
              className={`h-1 flex-1 rounded-full transition-all ${idx === portraitIndex ? 'bg-[#F2EDE9] shadow-[0_0_8px_rgba(242,237,233,0.7)]' : 'bg-white/30 hover:bg-raised/505'}`}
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
          className="absolute right-2.5 top-5 z-10 rounded-full border border-border bg-black/40 px-2 py-0.5 text-[10px] font-medium text-ivory/90 backdrop-blur-md transition hover:border-rose/50 hover:bg-black/65"
        >
          {activeLook.label}
        </button>
        <div className="absolute inset-x-3 bottom-3 z-10 space-y-1.5">
          <div className="flex items-center justify-between gap-2">
            <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-400/25 bg-emerald-500/15 px-2 py-0.5 text-[10px] font-medium text-emerald-300 backdrop-blur-md">
              <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-emerald-400" />
              Online
            </span>
            <button
              type="button"
              onClick={() => triggerRailPrompt(liveStatus.icebreaker)}
              className="max-w-[155px] truncate rounded-full border border-border bg-black/45 px-2 py-0.5 text-[10px] text-champagne backdrop-blur-md transition hover:border-rose/50 hover:text-ivory"
              title="Tap to ask about this"
            >
              {liveStatus.badge}
            </button>
          </div>
          <div>
            <h3 className="font-serif text-xl leading-tight text-ivory drop-shadow">
              {personaProfile.display_name}, {personaProfile.age}
            </h3>
            <p className="text-[11px] font-medium text-blush/90">{personaProfile.city} · Swimwear &amp; Resort Designer</p>
          </div>
        </div>
      </div>

      <div className="rounded-2xl border border-border bg-bg/70 p-3 space-y-2.5">
        <p className="text-xs leading-relaxed text-muted">{personaProfile.bio}</p>
        <div className="flex flex-wrap gap-1.5">
          {railPrompts.map(item => (
            <button
              key={item.label}
              type="button"
              disabled={!current || !!current.archived_at || historyLoading}
              onClick={() => triggerRailPrompt(item.prompt)}
              className="inline-flex items-center gap-1 rounded-full border border-[#C77D96]/25 bg-raised/70 px-2.5 py-1 text-[11px] font-medium text-ivory/90 transition hover:border-[#C77D96]/60 hover:bg-selected hover:text-ivory disabled:opacity-40"
            >
              <span>{item.icon}</span>
              <span>{item.label}</span>
            </button>
          ))}
        </div>
      </div>

      <div className="rounded-2xl border border-border bg-bg/70 p-3 space-y-2.5">
        <div className="flex items-center justify-between text-xs">
          <span className="font-medium text-ivory">Chat Photos ({conversationImages.length})</span>
          <a href="/moments" className="text-[11px] font-medium text-blush hover:underline">All Moments →</a>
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
            className="flex w-full items-center gap-3 rounded-xl border border-dashed border-[#C77D96]/35 bg-raised/55 p-3 text-left transition hover:border-[#C77D96]/70 hover:from-[#C77D96]/20 disabled:opacity-40"
          >
            <span className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-[#C77D96]/20 text-blush">
              <Camera size={16} />
            </span>
            <span className="min-w-0">
              <span className="block text-xs font-medium text-ivory">Ask for a candid selfie</span>
              <span className="block text-[11px] text-lavender/80">Tap to start your private gallery</span>
            </span>
          </button>
        )}
      </div>

      <div className="grid grid-cols-2 gap-2">
        <a
          href="/moments"
          className="flex items-center justify-center gap-1.5 rounded-xl border border-border bg-bg/70 px-3 py-2 text-xs font-medium text-ivory/90 transition hover:border-rose/40 hover:bg-raised/60"
        >
          <Images size={13} className="text-blush" />
          <span>Moments</span>
        </a>
        <a
          href="/discover"
          className="flex items-center justify-center gap-1.5 rounded-xl border border-border bg-bg/70 px-3 py-2 text-xs font-medium text-ivory/90 transition hover:border-champagne/40 hover:bg-raised/60"
        >
          <Sparkles size={13} className="text-champagne" />
          <span>Discover</span>
        </a>
      </div>
    </div>
  );
  return <div className="mx-auto grid h-[calc(100dvh-11.5rem)] md:h-[calc(100dvh-10.5rem)] min-h-[440px] max-w-6xl gap-4 xl:grid-cols-[1fr_280px]">
    <section className="relative flex min-h-0 flex-col overflow-hidden rounded-[28px] border border-border bg-surface shadow-glow">
      <header className="relative flex flex-wrap items-center justify-between gap-2 border-b border-border bg-surface/90 px-4 py-3 backdrop-blur-xl">
        <div className="pointer-events-none absolute -left-8 -top-8 h-24 w-44 rounded-full bg-[#C77D96]/15 blur-2xl" />
        <div className="flex items-center gap-2.5 min-w-0">
          <div className="relative shrink-0">
            <img src="/shanaya-portrait.jpg" alt="Shanaya" className="h-10 w-10 rounded-full object-cover ring-2 ring-[#C77D96]/50"/>
            <span className="absolute bottom-0 right-0 h-2.5 w-2.5 rounded-full border-2 border-[#231b2c] bg-emerald-400"/>
          </div>
          <div className="min-w-0">
            <div className="flex items-center gap-2">
              <p className="truncate text-sm font-semibold text-[var(--color-text)]">{personaProfile.display_name}</p>
              <button
                type="button"
                title="Tap to ask about this"
                onClick={() => { if (current && !current.archived_at) setDraft(liveStatus.icebreaker); }}
                className="inline-flex max-w-[160px] sm:max-w-none truncate items-center rounded-full border border-border bg-raised/50 px-2.5 py-0.5 text-[10px] text-champagne transition hover:border-rose/40 hover:bg-raised"
              >
                {liveStatus.badge}
              </button>
            </div>
            <p className="truncate text-[11px] text-[var(--color-text-muted)]">
              {activeAttempt && !readingPhase && (!approvedText || pacingHold)
                ? expectingPhoto
                  ? 'sending photo…'
                  : 'typing…'
                : 'Available'}
            </p>
            <div className="sr-only">{current && <PersonaPreview conversation={current}/>}</div>
          </div>
        </div>
        <div className="flex min-h-[40px] shrink-0 items-center gap-1.5 sm:gap-2">
          {current && (
            <>
              <button
                type="button"
                title={current.archived_at ? 'Restore' : 'Archive'}
                aria-label={current.archived_at ? 'Restore conversation' : 'Archive conversation'}
                disabled={historyLoading || (busy && !activeAttempt)}
                onClick={() => void change({ archived: !current.archived_at })}
                className="grid min-h-10 min-w-10 place-items-center rounded-lg border border-border bg-[var(--color-surface-elevated)] p-2 text-[var(--color-text-muted)] hover:text-[var(--color-text)]"
              >
                {current.archived_at ? <ArchiveRestore size={14}/> : <Archive size={14}/>}
              </button>
              <button
                type="button"
                title="Delete conversation"
                aria-label="Delete conversation"
                disabled={busy}
                onClick={() => void erase()}
                className="grid min-h-10 min-w-10 place-items-center rounded-lg border border-border bg-[var(--color-surface-elevated)] p-2 text-danger hover:bg-rose/10"
              >
                <Trash2 size={14}/>
              </button>
            </>
          )}
          <button type="button" onClick={() => setShowProfileRail(true)} aria-label="Open profile and gallery" className="xl:hidden inline-flex min-h-10 items-center gap-1 rounded-lg border border-border bg-[var(--color-surface-elevated)] px-3 py-2 text-xs text-[var(--color-accent)]">
            <Images size={13}/><span className="hidden sm:inline">Gallery</span>{conversationImages.length > 0 && <span>({conversationImages.length})</span>}
          </button>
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
        <div className="mx-auto mb-4 flex w-fit items-center gap-1.5 rounded-full border border-border bg-white/[0.04] px-3 py-1 text-[11px] text-lavender/90 backdrop-blur-sm">
          <Lock size={11} className="text-champagne" />
          <span>Private conversation with {personaProfile.display_name}</span>
        </div>
        {!current && <p className="muted text-center text-sm">Loading your private conversation with Shanaya…</p>}
        {historyLoading && <p role="status" className="muted text-center text-sm">Loading messages…</p>}
        {current && !historyLoading && messages.length === 0 && !activeAttempt && (
          <div className="mx-auto my-6 max-w-md rounded-2xl border border-border bg-bg/70 p-4 text-center space-y-3">
            <p className="font-serif text-xl text-ivory">Pick your vibe with {personaProfile.display_name}</p>
            <p className="text-xs text-lavender">Choose a preferred chat language or tap a starter below to begin.</p>
            <div className="flex flex-wrap justify-center gap-2">
              {([
                { code: 'hinglish', label: 'Hinglish' },
                { code: 'english', label: 'English' },
                { code: 'hindi', label: 'Hindi' },
              ] as const).map(lang => (
                <button
                  key={lang.code}
                  type="button"
                  onClick={() => {
                    void transport.request('/me/preferences', {
                      method: 'PATCH',
                      body: {
                        release_notifications: false,
                        default_conversation_mode: defaultMode,
                        language_preference: lang.code,
                        adult_intimacy_opt_in: adultOptIn,
                      },
                    });
                    void sendText(
                      lang.code === 'hinglish'
                        ? 'Hey Shanaya! Let us chat in Hinglish today.'
                        : lang.code === 'hindi'
                        ? 'Hey Shanaya! Aaj Hindi mein baat karte hain.'
                        : 'Hey Shanaya! How is your day going in Delhi?'
                    );
                  }}
                  className="rounded-full border border-[#C77D96]/35 bg-[#2b1f35]/80 px-3.5 py-1.5 text-xs font-medium text-ivory transition hover:border-[#C77D96] hover:bg-[#3a2848]"
                >
                  {lang.label}
                </button>
              ))}
            </div>
          </div>
        )}
        {before !== null && <button className="mx-auto mb-3 block text-xs text-blush hover:underline" disabled={historyLoading} onClick={() => void older()}>Load earlier messages</button>}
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
                      <div key={`${idx}:${seg.src}`} className="relative" onDoubleClick={isAssistant ? () => void toggleReaction(message.id, '❤️') : undefined}>
                        <button
                          type="button"
                          onClick={() => setLightboxImage({ src: seg.src, alt: seg.alt })}
                          className="group/img relative block overflow-hidden rounded-[22px] rounded-tl-md border border-border bg-surface p-1.5 text-left shadow-lg transition hover:border-rose/50 focus:outline-none"
                        >
                          <img
                            src={seg.src}
                            alt={seg.alt}
                            className="block max-h-80 w-auto rounded-[16px] object-cover transition group-hover/img:brightness-105"
                          />
                          {ts && isLastSeg && (
                            <span className="mt-1 block px-1.5 pb-0.5 text-[10px] text-lavender/65">{ts}</span>
                          )}
                        </button>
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

      {showJumpToBottom && (
        <div className="pointer-events-none relative z-20 flex justify-center">
          <button
            type="button"
            onClick={() => {
              if (scroll.current) scroll.current.scrollTo({ top: scroll.current.scrollHeight, behavior: 'smooth' });
              setShowJumpToBottom(false);
            }}
            className="pointer-events-auto -mt-10 mb-2 inline-flex items-center gap-1.5 rounded-full border border-rose/40 bg-surface/95 px-3 py-1.5 text-xs font-medium text-ivory shadow-lg backdrop-blur-md transition hover:border-rose/70 hover:bg-raised"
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

      <form ref={sparksRef as unknown as React.RefObject<HTMLFormElement>} onSubmit={send} className="relative px-3.5 py-3 pb-[calc(0.75rem+env(safe-area-inset-bottom))] sm:px-5">
        {showSparks && current && !current.archived_at && (
          <div className="animate-chat-in absolute bottom-full left-3.5 z-30 mb-2.5 w-[calc(100%-1.75rem)] max-w-[360px] rounded-[22px] border border-border bg-surface/95 p-3 shadow-[0_20px_55px_rgba(0,0,0,0.72)] ring-1 ring-rose/15 backdrop-blur-xl sm:left-5">
            <div className="mb-2.5 flex items-center justify-between px-0.5">
              <span className="inline-flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-[0.14em] text-champagne">
                <Sparkles size={12} />
                <span>Quick Sparks</span>
              </span>
              <button
                type="button"
                aria-label="Close quick sparks"
                onClick={() => setShowSparks(false)}
                className="rounded-full p-1 text-lavender/70 transition hover:bg-raised hover:text-ivory"
              >
                <X size={13} />
              </button>
            </div>
            <div className="grid grid-cols-2 gap-2">
              {instantActions.map(action => (
                <button
                  key={action.label}
                  type="button"
                  disabled={busy || activeAttempt || historyLoading}
                  onClick={() => void sendText(action.prompt)}
                  className={`group flex items-center gap-2.5 rounded-2xl border bg-gradient-to-br p-2.5 text-left transition-all duration-200 hover:-translate-y-0.5 ${action.style}`}
                >
                  <span className="grid h-8 w-8 shrink-0 place-items-center rounded-xl bg-black/30 text-base shadow-inner transition-transform duration-200 group-hover:scale-110">
                    {action.emoji}
                  </span>
                  <span className="min-w-0">
                    <span className="block truncate text-xs font-semibold text-ivory">{action.label}</span>
                    <span className="block truncate text-[10px] text-lavender/75">{action.sub}</span>
                  </span>
                </button>
              ))}
            </div>
            <div className="mt-2.5 flex flex-wrap items-center gap-1.5 border-t border-border pt-2.5">
              <span className="text-[10px] font-medium uppercase tracking-wider text-lavender/65 mr-0.5">Delhi:</span>
              {contextPrompts.map(item => (
                <button
                  key={item.label}
                  type="button"
                  disabled={busy || activeAttempt || historyLoading}
                  onClick={() => { setDraft(item.prompt); setShowSparks(false); composerRef.current?.focus(); }}
                  className="rounded-full border border-border bg-white/[0.05] px-2.5 py-1 text-[11px] text-blush transition hover:border-rose/50 hover:bg-rose/15"
                >
                  {item.label}
                </button>
              ))}
            </div>
          </div>
        )}
        <div className="flex items-end gap-1.5 rounded-[26px] border border-border bg-[var(--surface)] p-1.5 pl-2.5 shadow-sm transition focus-within:border-[var(--accent)]/60 focus-within:shadow-[0_0_24px_rgba(199,125,150,0.2)]">
          <button
            type="button"
            title="Quick Sparks & 1-Tap Actions"
            aria-label="Toggle Quick Sparks"
            aria-expanded={showSparks}
            disabled={!current || !!current.archived_at || historyLoading}
            onClick={() => setShowSparks(prev => !prev)}
            className={`grid h-9 w-9 shrink-0 place-items-center rounded-full transition ${
              showSparks
                ? 'bg-rose/25 text-blush ring-1 ring-rose/50'
                : 'text-champagne hover:bg-raised hover:text-blush'
            }`}
          >
            <Sparkles size={17}/>
          </button>
          <button
            type="button"
            title={creditSummary ? `Image Request (${creditSummary.image_request_cost} credits)` : 'Image Request'}
            aria-label="Image Request"
            disabled={!current || !!current.archived_at || historyLoading}
            onClick={() => setDraft('Can you send me a cute candid selfie right now?')}
            className="grid h-9 w-9 shrink-0 place-items-center rounded-full text-lavender hover:bg-raised hover:text-blush transition"
          >
            <Camera size={17}/>
          </button>
          <textarea
            ref={composerRef}
            rows={1}
            aria-label="Message Shanaya"
            placeholder={current?.archived_at ? 'Restore this conversation to write' : 'Message Shanaya…'}
            className="scrollbar max-h-[120px] min-h-[36px] min-w-0 flex-1 resize-none bg-transparent py-2 text-[15px] leading-snug text-[var(--text)] outline-none placeholder:text-[var(--muted)]"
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
            <button type="button" title="Stop generation" aria-label="Stop generation" onClick={() => void stop()} className="grid h-10 w-10 shrink-0 place-items-center rounded-full border border-rose/40 bg-rose/15 text-blush transition hover:bg-rose/25"><Square size={14}/></button>
          ) : (
            <button aria-label="Send message" className="grid h-10 w-10 shrink-0 place-items-center rounded-full bg-gradient-to-br from-[#C77D96] to-[#a95f7a] text-[#17131E] shadow-md transition hover:brightness-110 disabled:opacity-40" disabled={!current || !!current.archived_at || !draft.trim() || busy || activeAttempt || historyLoading}><ArrowUp size={18}/></button>
          )}
        </div>
        <div className="mt-1.5 flex min-h-[34px] flex-wrap items-center justify-between gap-2 px-3 text-[11px] text-[var(--muted)] sm:min-h-[18px]">
          {creditSummary ? (
            <>
              <span>
                {creditSummary.subscription.chat_remaining > 0
                  ? `${creditSummary.subscription.chat_remaining} subscription chat messages left`
                  : creditSummary.free_messages_remaining > 0
                  ? `${creditSummary.free_messages_remaining} of ${creditSummary.free_messages_limit} free messages remaining`
                  : `${creditSummary.chat_message_cost} credit per message`}
                {' · '}
                <span className="font-medium text-[var(--text)]">Image Request: {creditSummary.image_request_cost} credits</span>
              </span>
              <Link href="/credits" className="font-medium text-[var(--accent)] hover:underline">
                {creditSummary.balance} credits · Buy packs →
              </Link>
            </>
          ) : (
            <span className="opacity-60">Loading message rates…</span>
          )}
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
    <aside className="hidden xl:block scrollbar max-h-[calc(100dvh-10.5rem)] overflow-y-auto rounded-[28px] border border-border bg-gradient-to-b from-[#221a2d]/95 via-[#1a1423]/95 to-[#17131e] p-3.5 shadow-[0_24px_80px_rgba(0,0,0,0.45)]">{profileRailContent}</aside>
    {showProfileRail && (
      <div className="fixed inset-0 z-50 flex justify-end xl:hidden bg-black/75" onClick={() => setShowProfileRail(false)}>
        <div className="scrollbar h-full w-80 max-w-[88vw] overflow-y-auto border-l border-border bg-[#1b1621] p-4 shadow-2xl" onClick={e => e.stopPropagation()}>
          <div className="mb-3 flex items-center justify-between"><span className="font-serif text-lg text-ivory">Shanaya &amp; Gallery</span><button type="button" onClick={() => setShowProfileRail(false)} className="rounded-lg p-1 text-lavender hover:text-ivory"><X size={16}/></button></div>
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
