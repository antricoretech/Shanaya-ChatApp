'use client';
import { useEffect, useState } from 'react';
import { useAuth } from '../../../lib/auth-context';
import type { ApiModels, Conversation } from '../../../lib/api/account-client';

type Preview = ApiModels['PersonaState'];
const labels: Record<Preview['effective_preview_style'], string> = { balanced: 'Warm & balanced', romantic: 'Romantic', sensual_romance: 'Sensual Romance', adult_intimacy: 'Adult Intimacy', playful: 'Playful', deep_connection: 'Deep Connection' };

export function PersonaPreview({ conversation }: { conversation: Pick<Conversation, 'id' | 'version' | 'mode'> }) {
  const { transport } = useAuth();
  const [result, setResult] = useState<{ id: string; state: Preview } | null>(null);
  const [failure, setFailure] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);
  const { id, version, mode } = conversation;
  useEffect(() => {
    let active = true;
    setResult(null); setFailure(null);
    void transport.request<Preview>(`/conversations/${id}/persona-state`).then(state => {
      if (active) {
        if (state.conversation_version !== version || state.selected_mode !== mode) setFailure('Conversation changed. Reopen it to refresh the preview.');
        else setResult({ id, state });
      }
    }).catch(reason => {
      if (active && !(reason instanceof DOMException && reason.name === 'AbortError')) setFailure('Style preview unavailable. You can still save messages.');
    });
    return () => { active = false; };
  }, [id, version, mode, transport, attempt]);
  const valid = result?.id === id && result.state.conversation_version === version && result.state.selected_mode === mode;
  return <div className="space-y-1 text-xs text-lavender"><p>{mode === 'auto' ? 'Auto · Adaptive selection' : `Manual · ${labels[mode]}`}</p>
    <p role="status">{valid ? `Style preview: ${labels[result.state.effective_preview_style]} · ${result.state.inference_status === 'disabled' ? 'Paused' : result.state.inference_status === 'ready' ? 'Online' : 'Offline'}` : failure ?? 'Preparing style preview…'}</p>
    {failure && <button type="button" className="text-blush underline" onClick={() => setAttempt(value => value + 1)}>Retry style preview</button>}
  </div>;
}
