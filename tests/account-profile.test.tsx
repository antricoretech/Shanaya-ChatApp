import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { cleanup, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

const mocks = vi.hoisted(() => {
  const request = vi.fn(); const setCsrf = vi.fn(); const clear = vi.fn();
  return { request, setCsrf, clear, transport: { request, setCsrf },
    user: { id: 'account-1', email: 'person@example.com', display_name: 'Test Friend' } };
});
vi.mock('../lib/auth-context', () => ({ useAuth: () => ({ user: mocks.user, transport: mocks.transport, refresh: vi.fn(), logout: vi.fn(), clear: mocks.clear }) }));

import { AccountProfile } from '../app/components/account/AccountProfile';

afterEach(() => { cleanup(); vi.restoreAllMocks(); vi.unstubAllGlobals(); });
beforeEach(() => {
  mocks.request.mockReset(); mocks.setCsrf.mockReset(); mocks.clear.mockReset();
  vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {});
  vi.stubGlobal('URL', { ...URL, createObjectURL: vi.fn(() => 'blob:export'), revokeObjectURL: vi.fn() });
});

describe('account profile privacy controls', () => {
  it('persists language and conversation preferences through the API', async () => {
    const preferences = { release_notifications: false, default_conversation_mode: 'auto', language_preference: 'auto' };
    mocks.request.mockImplementation(async (path: string, options?: { method?: string; body?: typeof preferences }) => {
      if (path === '/auth/sessions') return [];
      if (path === '/private-memory/status') return { available: false, consented: false, policy_version: 'private-memory-local-v2', retrieval_active: false, stored_count: 0, semantic_available: false, semantic_consented: false, semantic_policy_version: 'private-memory-semantic-local-v1' };
      if (path === '/me/preferences' && options?.method === 'PATCH') return options.body;
      if (path === '/me/preferences') return preferences;
      return undefined;
    });
    const user = userEvent.setup(); render(<AccountProfile/>);
    await user.selectOptions(await screen.findByLabelText('Preferred language'), 'hindi');
    await waitFor(() => expect(mocks.request).toHaveBeenCalledWith('/me/preferences', {
      method: 'PATCH', body: { adult_intimacy_opt_in: false, release_notifications: false, default_conversation_mode: 'auto', language_preference: 'hindi' },
    }));
    await user.selectOptions(screen.getByLabelText('Default conversation mode'), 'playful');
    await waitFor(() => expect(mocks.request).toHaveBeenLastCalledWith('/me/preferences', {
      method: 'PATCH', body: { adult_intimacy_opt_in: false, release_notifications: false, default_conversation_mode: 'playful', language_preference: 'hindi' },
    }));
  });

  it('requires password reauthentication before exporting and downloads a data-only JSON file', async () => {
    mocks.request.mockImplementation(async (path: string) => {
      if (path === '/auth/sessions') return [];
      if (path === '/private-memory/status') return { available: false, consented: false, policy_version: 'private-memory-local-v2', retrieval_active: false, stored_count: 0, semantic_available: false, semantic_consented: false, semantic_policy_version: 'private-memory-semantic-local-v1' };
      if (path === '/me/preferences') return { release_notifications: false, default_conversation_mode: 'auto', language_preference: 'auto' };
      if (path === '/auth/reauthenticate') return { csrf_token: 'fresh-csrf' };
      if (path === '/me/export') return { format: 'shanaya-account-export-v1', messages: [] };
      return undefined;
    });
    const user = userEvent.setup(); render(<AccountProfile/>);
    await screen.findByRole('button', { name: 'Download my data' });
    await user.type(screen.getByLabelText('Confirm current password'), 'Current password 452!');
    await user.click(screen.getByRole('button', { name: 'Download my data' }));
    await waitFor(() => expect(mocks.request).toHaveBeenCalledWith('/auth/reauthenticate', {
      method: 'POST', body: { password: 'Current password 452!' },
    }));
    await waitFor(() => expect(mocks.request).toHaveBeenCalledWith('/me/export'));
    expect(mocks.setCsrf).toHaveBeenCalledWith('fresh-csrf');
    expect(URL.createObjectURL).toHaveBeenCalled();
    expect(await screen.findByText('Your account export has been downloaded.')).toHaveAttribute('role', 'status');
  });

  it('keeps private memory unavailable until the owner privacy gate is approved', async () => {
    mocks.request.mockImplementation(async (path: string) => {
      if (path === '/auth/sessions') return [];
      if (path === '/me/preferences') return { release_notifications: false, default_conversation_mode: 'auto', language_preference: 'auto' };
      if (path === '/private-memory/status') return { available: false, consented: false, policy_version: 'private-memory-local-v2', retrieval_active: false, stored_count: 0, semantic_available: false, semantic_consented: false, semantic_policy_version: 'private-memory-semantic-local-v1' };
      return undefined;
    });
    render(<AccountProfile/>);
    expect(await screen.findByText(/Not available yet/)).toBeInTheDocument();
    expect(screen.getByText(/Private memory is optional and stores only notes you enter yourself/)).toBeInTheDocument();
    expect(screen.getByText(/Category and origin metadata are not encrypted/)).toBeInTheDocument();
    expect(screen.getByText(/not used in Shanaya’s AI responses, chat, or retrieval/)).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Opt in to private memory' })).not.toBeInTheDocument();
    expect(mocks.request).not.toHaveBeenCalledWith('/private-memory/consent', expect.anything());
  });

  it('requires reauthentication and separate consent before local semantic search', async () => {
    const memory = { id: 'memory-1', title: 'Quiet walks', content: 'I enjoy quiet walks.', category: 'preference', origin: 'user_authored', created_at: '2026-01-01T00:00:00Z', updated_at: '2026-01-01T00:00:00Z' };
    const initial = { available: true, consented: true, policy_version: 'private-memory-local-v2', retrieval_active: false, stored_count: 1, semantic_available: true, semantic_consented: false, semantic_policy_version: 'private-memory-semantic-local-v1' };
    const enabled = { ...initial, semantic_consented: true };
    mocks.request.mockImplementation(async (path: string, options?: { method?: string }) => {
      if (path === '/auth/sessions') return [];
      if (path === '/me/preferences') return { release_notifications: false, default_conversation_mode: 'auto', language_preference: 'auto' };
      if (path === '/private-memory/status') return initial;
      if (path === '/private-memory') return [memory];
      if (path === '/auth/reauthenticate') return { csrf_token: 'fresh-csrf' };
      if (path === '/private-memory/semantic-consent' && options?.method === 'PUT') return enabled;
      if (path === '/private-memory/search') return [{ memory, similarity: 0.82 }];
      return undefined;
    });
    const user = userEvent.setup(); render(<AccountProfile/>);
    await user.type(await screen.findByLabelText('Confirm current password to enable semantic processing'), 'Current password 452!');
    await user.click(screen.getByRole('button', { name: 'Enable local semantic search' }));
    await waitFor(() => expect(mocks.request).toHaveBeenCalledWith('/private-memory/semantic-consent', {
      method: 'PUT', body: { enabled: true, policy_version: 'private-memory-semantic-local-v1' },
    }));
    expect(mocks.setCsrf).toHaveBeenCalledWith('fresh-csrf');
    await user.type(screen.getByLabelText('Search your saved notes'), 'quiet walks');
    await user.click(screen.getByRole('button', { name: 'Search notes' }));
    await waitFor(() => expect(mocks.request).toHaveBeenCalledWith('/private-memory/search', {
      method: 'POST', body: { query: 'quiet walks', limit: 3 },
    }));
    expect(await screen.findAllByText('I enjoy quiet walks.')).toHaveLength(2);
  });
});
