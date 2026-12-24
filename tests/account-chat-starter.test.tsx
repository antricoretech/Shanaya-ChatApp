import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { cleanup, render, screen, waitFor } from '@testing-library/react';
import { CHAT_STARTERS } from '../lib/chat-starters';

const mocks = vi.hoisted(() => {
  const request = vi.fn();
  return { request, transport: { request }, user: { id: 'account-1', display_name: 'Test Friend' } };
});
vi.mock('../lib/auth-context', () => ({ useAuth: () => ({ user: mocks.user, transport: mocks.transport }) }));

import { AccountChat } from '../app/components/account/AccountChat';

afterEach(() => cleanup());
beforeEach(() => {
  mocks.request.mockReset();
  window.history.replaceState({}, '', '/chat');
});

describe('authenticated Home chat starters', () => {
  it.each(CHAT_STARTERS)('starts the $label action in its selected mode with an editable prompt', async starter => {
    const conversation = {
      id: '00000000-0000-4000-8000-000000000020', title: 'New conversation', mode: starter.mode,
      archived_at: null, updated_at: '2026-11-14T00:00:00Z', version: 1,
    };
    mocks.request.mockImplementation(async (path: string, options?: { method?: string }) => {
      if (path === '/conversations' && options?.method === 'POST') return conversation;
      if (path === '/conversations') return { items: [], next_cursor: null };
      if (path === '/me/preferences') return { default_conversation_mode: 'deep_connection' };
      if (path === `/conversations/${conversation.id}`) return conversation;
      if (path === `/conversations/${conversation.id}/messages`) return { items: [], next_before_sequence: null };
      if (path === `/conversations/${conversation.id}/persona-state`) return {
        conversation_version: 1, selected_mode: starter.mode, effective_preview_style: starter.mode === 'auto' ? 'balanced' : starter.mode,
        inference_status: 'disabled',
      };
      throw new Error(`Unexpected account request: ${path}`);
    });
    window.history.replaceState({}, '', `/chat?starter=${starter.id}`);

    render(<AccountChat/>);

    const composer = await screen.findByRole('textbox', { name: 'Message Shanaya' });
    await waitFor(() => expect(mocks.request).toHaveBeenCalledWith('/conversations', {
      method: 'POST', body: expect.objectContaining({ mode: starter.mode, title: 'New conversation' }),
    }));
    await waitFor(() => expect(composer).toHaveValue(starter.message));
    expect(window.location.search).toBe('');
    expect(mocks.request).not.toHaveBeenCalledWith(expect.stringMatching(/\/messages$/), expect.objectContaining({ method: 'POST' }));
  });

  it('ignores unknown starter IDs without creating a conversation', async () => {
    mocks.request.mockImplementation(async (path: string) => {
      if (path === '/conversations') return { items: [], next_cursor: null };
      if (path === '/me/preferences') return { default_conversation_mode: 'auto' };
      return undefined;
    });
    window.history.replaceState({}, '', '/chat?starter=unrecognized');
    render(<AccountChat/>);
    await screen.findByRole('textbox', { name: 'Message Shanaya' });
    await waitFor(() => expect(mocks.request).toHaveBeenCalledWith('/me/preferences'));
    expect(mocks.request).not.toHaveBeenCalledWith('/conversations', expect.objectContaining({ method: 'POST' }));
  });

  it('resumes existing primary conversation and pre-fills Discover prompt without creating a new thread', async () => {
    const existing = {
      id: '00000000-0000-4000-8000-000000000099', title: 'Main Chat', mode: 'romantic',
      archived_at: null, updated_at: '2026-12-24T00:00:00Z', version: 3,
    };
    mocks.request.mockImplementation(async (path: string, options?: { method?: string }) => {
      if (path === '/conversations' && !options?.method) return { items: [existing], next_cursor: null };
      if (path === '/me/preferences') return { default_conversation_mode: 'romantic' };
      if (path === `/conversations/${existing.id}`) return existing;
      if (path === `/conversations/${existing.id}/messages`) {
        return {
          items: [{ id: 'm1', role: 'assistant', content: 'Previous chat message!', sequence: 1, created_at: '2026-12-24T00:00:00Z' }],
          next_before_sequence: null,
        };
      }
      if (path === `/conversations/${existing.id}/persona-state`) return {
        conversation_version: 3, selected_mode: 'romantic', effective_preview_style: 'romantic',
        inference_status: 'ready',
      };
      throw new Error(`Unexpected account request: ${path}`);
    });
    window.history.replaceState({}, '', '/chat?prompt=Tell%20me%20about%20this%20look');

    render(<AccountChat/>);

    expect(await screen.findByText('Previous chat message!')).toBeInTheDocument();
    const composer = await screen.findByRole('textbox', { name: 'Message Shanaya' });
    await waitFor(() => expect(composer).toHaveValue('Tell me about this look'));
    expect(mocks.request).not.toHaveBeenCalledWith('/conversations', expect.objectContaining({ method: 'POST' }));
  });
});
