import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { cleanup, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

const mocks = vi.hoisted(() => {
  const request = vi.fn();
  const setCsrf = vi.fn();
  const clear = vi.fn();
  return {
    request,
    setCsrf,
    clear,
    transport: { request, setCsrf },
    user: { id: 'user-mem-1', email: 'mem@example.com', display_name: 'Memory Tester' },
  };
});

vi.mock('../lib/auth-context', () => ({
  useAuth: () => ({
    user: mocks.user,
    transport: mocks.transport,
    refresh: vi.fn(),
    logout: vi.fn(),
    clear: mocks.clear,
  }),
}));

import { AccountPrivateMemory } from '../app/components/account/AccountPrivateMemory';

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

beforeEach(() => {
  mocks.request.mockReset();
  mocks.setCsrf.mockReset();
  mocks.clear.mockReset();
});

describe('Always-On Private Memory UX', () => {
  const consentedStatus = {
    available: true,
    consented: true,
    policy_version: 'private-memory-local-v2',
    retrieval_active: true,
    stored_count: 2,
    semantic_available: false,
    semantic_consented: false,
    semantic_policy_version: 'private-memory-semantic-local-v1',
    automatic_memory_enabled: true,
  };

  const sampleMemories = [
    {
      id: 'mem-1',
      title: 'Coffee Preference',
      content: 'Likes pour-over Ethiopian coffee with oat milk.',
      category: 'preference',
      origin: 'user_authored',
      created_at: '2026-11-15T00:00:00Z',
      updated_at: '2026-11-15T00:00:00Z',
    },
    {
      id: 'mem-2',
      title: 'Home City',
      content: 'From Jaipur.',
      category: 'fact',
      origin: 'auto_extracted',
      created_at: '2026-11-15T00:00:00Z',
      updated_at: '2026-11-15T00:00:00Z',
    },
  ];

  it('shows private memory and automatic preference memory as always active without a turn-off option', async () => {
    mocks.request.mockImplementation(async (path: string) => {
      if (path === '/private-memory/status') return consentedStatus;
      if (path === '/private-memory') return sampleMemories;
      return undefined;
    });

    render(<AccountPrivateMemory />);
    expect(await screen.findByText('Coffee Preference')).toBeInTheDocument();
    expect(screen.getByText('Home City')).toBeInTheDocument();
    expect(screen.getByText('Always Active')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Turn off and delete all saved notes' })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Auto-Memory:/i })).not.toBeInTheDocument();
  });

  it('still allows reviewing and deleting individual saved memories', async () => {
    vi.stubGlobal('confirm', () => true);
    const user = userEvent.setup();
    mocks.request.mockImplementation(async (path: string, init?: { method?: string }) => {
      if (path === '/private-memory/status') return consentedStatus;
      if (path === '/private-memory') return sampleMemories;
      if (path === '/private-memory/mem-1' && init?.method === 'DELETE') return undefined;
      return undefined;
    });

    render(<AccountPrivateMemory />);
    await screen.findByText('Coffee Preference');
    const deleteButtons = screen.getAllByRole('button', { name: 'Delete' });
    expect(deleteButtons).toHaveLength(2);
    await user.click(deleteButtons[0]);
    expect(mocks.request).toHaveBeenCalledWith('/private-memory/mem-1', { method: 'DELETE' });
  });
});
