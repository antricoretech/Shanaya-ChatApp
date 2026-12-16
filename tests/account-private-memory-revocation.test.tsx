import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { cleanup, render, screen, waitFor } from '@testing-library/react';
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

describe('Safe Private-Memory Revocation UX', () => {
  const consentedStatus = {
    available: true,
    consented: true,
    policy_version: 'private-memory-local-v2',
    retrieval_active: true,
    stored_count: 2,
    semantic_available: false,
    semantic_consented: false,
    semantic_policy_version: 'private-memory-semantic-local-v1',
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
      title: 'Writing Hobby',
      content: 'Writes science fiction short stories on weekends.',
      category: 'fact',
      origin: 'user_authored',
      created_at: '2026-11-15T00:00:00Z',
      updated_at: '2026-11-15T00:00:00Z',
    },
  ];

  it('does not open confirmation dialog initially and renders trigger button', async () => {
    mocks.request.mockImplementation(async (path: string) => {
      if (path === '/private-memory/status') return consentedStatus;
      if (path === '/private-memory') return sampleMemories;
      return undefined;
    });

    render(<AccountPrivateMemory />);
    expect(await screen.findByText('Coffee Preference')).toBeInTheDocument();
    expect(screen.getByText('Writing Hobby')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Turn off and delete all saved notes' })).toBeInTheDocument();
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
  });

  it('opens confirmation dialog on trigger with complete disclosure copy', async () => {
    mocks.request.mockImplementation(async (path: string) => {
      if (path === '/private-memory/status') return consentedStatus;
      if (path === '/private-memory') return sampleMemories;
      return undefined;
    });

    const user = userEvent.setup();
    render(<AccountPrivateMemory />);
    await screen.findByText('Coffee Preference');

    await user.click(screen.getByRole('button', { name: 'Turn off and delete all saved notes' }));

    const dialog = screen.getByRole('dialog');
    expect(dialog).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Turn off private memory?' })).toBeInTheDocument();

    // Verify required disclosures
    expect(screen.getByText(/Warning: This action permanently deletes your personal data/)).toBeInTheDocument();
    expect(screen.getByText(/Disabling private memory immediately and permanently deletes all saved personal memory notes from primary account storage/)).toBeInTheDocument();
    expect(screen.getByText(/This deletion cannot be undone or restored through the application/)).toBeInTheDocument();
    expect(screen.getByText(/Shanaya will no longer have access to or use these memory notes in future conversations/)).toBeInTheDocument();
    expect(screen.getByText(/Your existing chat history is a separate data category and is not deleted/)).toBeInTheDocument();

    // Verify two explicit buttons
    expect(screen.getByRole('button', { name: 'Cancel' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Permanently delete memories and turn off' })).toBeInTheDocument();
  });

  it('clicking Cancel closes dialog and makes zero backend requests', async () => {
    mocks.request.mockImplementation(async (path: string) => {
      if (path === '/private-memory/status') return consentedStatus;
      if (path === '/private-memory') return sampleMemories;
      return undefined;
    });

    const user = userEvent.setup();
    render(<AccountPrivateMemory />);
    await screen.findByText('Coffee Preference');

    await user.click(screen.getByRole('button', { name: 'Turn off and delete all saved notes' }));
    expect(screen.getByRole('dialog')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'Cancel' }));
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();

    // Backend consent endpoint was NOT called
    expect(mocks.request).not.toHaveBeenCalledWith('/private-memory/consent', expect.anything());
    // Notes remain
    expect(screen.getByText('Coffee Preference')).toBeInTheDocument();
    expect(screen.getByText('Writing Hobby')).toBeInTheDocument();
  });

  it('pressing Escape closes dialog and makes zero backend requests', async () => {
    mocks.request.mockImplementation(async (path: string) => {
      if (path === '/private-memory/status') return consentedStatus;
      if (path === '/private-memory') return sampleMemories;
      return undefined;
    });

    const user = userEvent.setup();
    render(<AccountPrivateMemory />);
    await screen.findByText('Coffee Preference');

    await user.click(screen.getByRole('button', { name: 'Turn off and delete all saved notes' }));
    expect(screen.getByRole('dialog')).toBeInTheDocument();

    await user.keyboard('{Escape}');
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();

    // Backend consent endpoint was NOT called
    expect(mocks.request).not.toHaveBeenCalledWith('/private-memory/consent', expect.anything());
    // Notes remain
    expect(screen.getByText('Coffee Preference')).toBeInTheDocument();
  });

  it('confirming permanent deletion calls API, displays loading state, and cleans up UI', async () => {
    let resolveConsent: (val: any) => void;
    const consentPromise = new Promise((resolve) => {
      resolveConsent = resolve;
    });

    const revokedStatus = {
      ...consentedStatus,
      consented: false,
      retrieval_active: false,
      stored_count: 0,
    };

    mocks.request.mockImplementation(async (path: string, options?: { method?: string; body?: any }) => {
      if (path === '/private-memory/status') return consentedStatus;
      if (path === '/private-memory') return sampleMemories;
      if (path === '/private-memory/consent' && options?.method === 'PUT') {
        await consentPromise;
        return revokedStatus;
      }
      return undefined;
    });

    const user = userEvent.setup();
    render(<AccountPrivateMemory />);
    await screen.findByText('Coffee Preference');

    await user.click(screen.getByRole('button', { name: 'Turn off and delete all saved notes' }));
    const confirmBtn = screen.getByRole('button', { name: 'Permanently delete memories and turn off' });
    const cancelBtn = screen.getByRole('button', { name: 'Cancel' });

    // Click confirm
    await user.click(confirmBtn);

    // Verify loading state
    expect(screen.getByRole('button', { name: 'Deleting memories…' })).toBeDisabled();
    expect(cancelBtn).toBeDisabled();

    // Resolve API request
    resolveConsent!(revokedStatus);

    await waitFor(() => {
      expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
    });

    // Verify API called with enabled: false
    expect(mocks.request).toHaveBeenCalledWith('/private-memory/consent', {
      method: 'PUT',
      body: { enabled: false },
    });

    // Verify notes removed from DOM
    expect(screen.queryByText('Coffee Preference')).not.toBeInTheDocument();
    expect(screen.queryByText('Writing Hobby')).not.toBeInTheDocument();

    // Verify status notice
    expect(await screen.findByText('Private memory was turned off and all saved notes were permanently deleted.')).toBeInTheDocument();
    // Verify opt-in prompt returns
    expect(screen.getByRole('button', { name: 'Opt in to private memory' })).toBeInTheDocument();
  });

  it('handles API failure gracefully with alert and preserves state', async () => {
    mocks.request.mockImplementation(async (path: string, options?: { method?: string }) => {
      if (path === '/private-memory/status') return consentedStatus;
      if (path === '/private-memory') return sampleMemories;
      if (path === '/private-memory/consent' && options?.method === 'PUT') {
        throw new Error('Database connection failed during purge.');
      }
      return undefined;
    });

    const user = userEvent.setup();
    render(<AccountPrivateMemory />);
    await screen.findByText('Coffee Preference');

    await user.click(screen.getByRole('button', { name: 'Turn off and delete all saved notes' }));
    await user.click(screen.getByRole('button', { name: 'Permanently delete memories and turn off' }));

    // Dialog stays open and displays error
    expect(await screen.findByRole('alert')).toHaveTextContent('Database connection failed during purge.');
    expect(screen.getByRole('dialog')).toBeInTheDocument();

    // Buttons re-enabled for retry or cancel
    expect(screen.getByRole('button', { name: 'Permanently delete memories and turn off' })).toBeEnabled();
    expect(screen.getByRole('button', { name: 'Cancel' })).toBeEnabled();

    // User can cancel out safely
    await user.click(screen.getByRole('button', { name: 'Cancel' }));
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();

    // Notes still intact
    expect(screen.getByText('Coffee Preference')).toBeInTheDocument();
  });
});
