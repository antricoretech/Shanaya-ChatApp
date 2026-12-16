'use client';

import { FormEvent, useEffect, useRef, useState } from 'react';
import { ArrowUp, Camera, Lock, RotateCcw } from 'lucide-react';
import { useShanaya } from '../../lib/app-context';
import { usePersonaProfile } from '../../lib/use-persona-profile';
import { getDynamicLiveStatus } from '../../lib/live-status';
import { MessageBubble } from './MessageBubble';

export function ChatInterface() {
  const personaProfile = usePersonaProfile();
  const liveStatus = getDynamicLiveStatus({
    userSeed: 'guest',
    customOverride: personaProfile.custom_status,
    customFestivals: personaProfile.custom_festivals,
  });
  const { state, sendMessage, update } = useShanaya();
  const [draft, setDraft] = useState('');
  const [typing, setTyping] = useState(false);
  const endRef = useRef<HTMLDivElement>(null);
  useEffect(() => { endRef.current?.scrollIntoView({ behavior: 'smooth' }); }, [state.messages, typing]);
  const send = (text = draft) => {
    if (!text.trim() || typing) return;
    const trimmed = text.trim();
    sendMessage(trimmed);
    setDraft('');
    setTyping(true);
    const delay = Math.min(5500, 2800 + trimmed.length * 20);
    window.setTimeout(() => setTyping(false), delay);
  };
  const onSubmit = (event: FormEvent<HTMLFormElement>) => { event.preventDefault(); send(); };
  return (
    <div className="relative mx-auto flex h-[calc(100dvh-10.5rem)] min-h-[500px] max-w-[920px] flex-col overflow-hidden rounded-[28px] border border-white/10 bg-gradient-to-b from-[#221a2d]/95 via-[#1a1423]/95 to-[#17131e] shadow-[0_24px_80px_rgba(0,0,0,0.55)] lg:h-[calc(100dvh-9.5rem)]">
      <div className="relative flex items-center justify-between border-b border-white/10 bg-[#231b2c]/85 px-4 py-3.5 backdrop-blur-xl sm:px-5">
        <div className="pointer-events-none absolute -left-8 -top-8 h-24 w-44 rounded-full bg-[#C77D96]/15 blur-2xl" />
        <div className="flex items-center gap-3 min-w-0">
          <div className="relative shrink-0">
            <img src="/shanaya-portrait.jpg" alt="Shanaya" className="h-10 w-10 rounded-full object-cover ring-2 ring-[#C77D96]/50" />
            <span className="absolute bottom-0 right-0 h-2.5 w-2.5 rounded-full border-2 border-[#231b2c] bg-emerald-400" />
          </div>
          <div className="min-w-0">
            <div className="flex items-center gap-2">
              <p className="truncate text-sm font-semibold text-ivory">{personaProfile.display_name}</p>
              <button
                type="button"
                title="Tap to ask about this"
                onClick={() => setDraft(liveStatus.icebreaker)}
                className="inline-flex max-w-[160px] sm:max-w-none truncate items-center rounded-full border border-white/10 bg-white/5 px-2.5 py-0.5 text-[10px] text-champagne transition hover:border-rose/40 hover:bg-white/10"
              >
                {liveStatus.badge}
              </button>
            </div>
            <p className="truncate text-[11px] text-emerald-300/90">{typing ? 'Typing…' : 'Online'}</p>
          </div>
        </div>
        <button
          title="Clear conversation"
          aria-label="Clear conversation"
          onClick={() => { if (window.confirm('Clear the demo conversation?')) update({ messages: [{ id: 'welcome', who: 'shanaya', text: personaProfile.opening_line }] }); }}
          className="rounded-xl border border-white/10 bg-white/5 p-2 text-lavender hover:text-ivory transition"
        >
          <RotateCcw size={16}/>
        </button>
      </div>

      <div className="scrollbar flex-1 space-y-5 overflow-y-auto p-4 sm:p-6">
        <div className="mx-auto flex w-fit items-center gap-1.5 rounded-full border border-white/10 bg-white/[0.04] px-3 py-1 text-[11px] text-lavender/90">
          <Lock size={11} className="text-champagne" />
          <span>Private conversation with {personaProfile.display_name}</span>
        </div>
        {state.messages.map(message => <MessageBubble key={message.id} message={message}/>)}
        {typing && (
          <div className="flex items-end justify-start gap-2" role="status" aria-label="Shanaya is typing">
            <img src="/shanaya-portrait.jpg" alt="Shanaya" className="mb-1 h-7 w-7 shrink-0 rounded-full border border-rose/30 object-cover"/>
            <div className="inline-flex items-center gap-1.5 rounded-[22px] rounded-tl-md border border-white/10 bg-[#2b2038]/90 px-4 py-3.5 text-xs text-blush shadow-sm">
              <span className="h-2 w-2 animate-bounce rounded-full bg-blush [animation-delay:-0.3s]"/>
              <span className="h-2 w-2 animate-bounce rounded-full bg-blush [animation-delay:-0.15s]"/>
              <span className="h-2 w-2 animate-bounce rounded-full bg-blush"/>
            </div>
          </div>
        )}
        <div ref={endRef}/>
      </div>

      <div className="border-t border-white/5 px-3.5 py-3 pb-[calc(0.75rem+env(safe-area-inset-bottom))] sm:px-5">
        <div className="scrollbar mb-2.5 flex gap-2 overflow-x-auto pb-1">
          {[
            { label: '☕ Chai check-in', prompt: 'Hey Shanaya, how is your evening going?' },
            { label: '✨ Flirt a little', prompt: 'Make it playful' },
            { label: '💗 Romance', prompt: 'Tell me something romantic' },
            { label: '🌙 Surprise me', prompt: 'Surprise me' },
          ].map(item => (
            <button
              key={item.label}
              type="button"
              onClick={() => send(item.prompt)}
              disabled={typing}
              className="shrink-0 rounded-full border border-white/10 bg-white/[0.04] px-3 py-1.5 text-[11px] text-blush transition hover:border-rose/40 hover:bg-white/10"
            >
              {item.label}
            </button>
          ))}
        </div>
        <form onSubmit={onSubmit} className="flex items-center gap-2 rounded-full border border-white/15 bg-[#130f1a]/90 p-1.5 pl-3 transition focus-within:border-[#C77D96]/60 focus-within:shadow-[0_0_24px_rgba(199,125,150,0.2)]">
          <button
            type="button"
            title="Ask for a photo"
            aria-label="Ask for a photo"
            onClick={() => setDraft('Can you send me a cute candid selfie?')}
            className="grid h-9 w-9 shrink-0 place-items-center rounded-full text-lavender hover:bg-white/10 hover:text-blush transition"
          >
            <Camera size={17}/>
          </button>
          <input
            value={draft}
            onChange={event => setDraft(event.target.value)}
            placeholder="Message Shanaya…"
            aria-label="Message Shanaya"
            className="min-w-0 flex-1 bg-transparent py-2 text-sm text-ivory outline-none placeholder:text-lavender/50"
          />
          <button
            type="submit"
            disabled={!draft.trim() || typing}
            aria-label="Send message"
            className="grid h-10 w-10 shrink-0 place-items-center rounded-full bg-gradient-to-br from-[#C77D96] to-[#a95f7a] text-[#17131E] shadow-md transition hover:brightness-110 disabled:opacity-40"
          >
            <ArrowUp size={18}/>
          </button>
        </form>
        <p className="mt-1.5 text-center text-[10px] text-lavender/60">Guest preview · Sign in to save your conversations</p>
      </div>
    </div>
  );
}
