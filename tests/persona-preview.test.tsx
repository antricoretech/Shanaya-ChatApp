import { act, cleanup, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, expect, it, vi } from 'vitest';
import { PersonaPreview } from '../app/components/account/PersonaPreview';
import type { ApiModels } from '../lib/api/account-client';
const { transport } = vi.hoisted(() => ({ transport: { request: vi.fn() } }));
vi.mock('../lib/auth-context', () => ({ useAuth: () => ({ transport }) }));
afterEach(() => { cleanup(); transport.request.mockReset(); });
const conversation = { id: 'conversation-a', version: 1, mode: 'auto' as const };
const preview = (patch: Partial<ApiModels['PersonaState']> = {}): ApiModels['PersonaState'] => ({ selected_mode: 'auto', effective_preview_style: 'balanced', decision_source: 'fallback', persona_version: '1.0.0', prompt_version: '1.0.0', policy_version: '1.0.0', selector_version: '1.0.0', conversation_version: 1, source_message_sequence: null, inference_status: 'disabled', ...patch });

it('labels balanced as a preview and keeps inference explicitly disabled', async () => {
  transport.request.mockResolvedValue(preview());
  render(<PersonaPreview conversation={conversation}/>);
  expect(await screen.findByText('Style preview: Warm & balanced · Paused')).toBeInTheDocument();
  expect(screen.getByText('Auto · Adaptive selection')).toBeInTheDocument();
});

it('does not display a late previous-conversation response', async () => {
  let resolve!: (value: ApiModels['PersonaState']) => void;
  transport.request.mockImplementationOnce(() => new Promise(done => { resolve = done; })).mockResolvedValueOnce(preview({ effective_preview_style: 'playful' }));
  const view = render(<PersonaPreview conversation={conversation}/>);
  view.rerender(<PersonaPreview conversation={{ ...conversation, id: 'conversation-b' }}/>);
  expect(await screen.findByText('Style preview: Playful · Paused')).toBeInTheDocument();
  await act(async () => resolve(preview({ effective_preview_style: 'romantic' })));
  expect(screen.queryByText(/Style preview: Romantic/)).not.toBeInTheDocument();
});

it.each([['version', { conversation_version: 2 }], ['mode', { selected_mode: 'romantic' as const }]] as const)('rejects stale %s metadata', async (_name, patch) => {
  transport.request.mockResolvedValue(preview(patch));
  render(<PersonaPreview conversation={conversation}/>);
  expect(await screen.findByText(/Conversation changed/)).toBeInTheDocument();
  expect(screen.queryByText(/Style preview:/)).not.toBeInTheDocument();
});

it('shows manual selection and preserves it after successful metadata loading', async () => {
  transport.request.mockResolvedValue(preview({ selected_mode: 'deep_connection', effective_preview_style: 'deep_connection', decision_source: 'manual' }));
  render(<PersonaPreview conversation={{ ...conversation, mode: 'deep_connection' }}/>);
  expect(await screen.findByText('Style preview: Deep Connection · Paused')).toBeInTheDocument();
  expect(screen.getByText('Manual · Deep Connection')).toBeInTheDocument();
});

it('offers non-blocking retry when the preview service fails', async () => {
  transport.request.mockRejectedValueOnce(new Error('private upstream error')).mockResolvedValueOnce(preview());
  render(<PersonaPreview conversation={conversation}/>);
  expect(await screen.findByText(/You can still save messages/)).toBeInTheDocument();
  expect(screen.queryByText(/private upstream/)).not.toBeInTheDocument();
  await userEvent.click(screen.getByRole('button', { name: 'Retry style preview' }));
  await waitFor(() => expect(screen.getByText(/Style preview: Warm/)).toBeInTheDocument());
});
