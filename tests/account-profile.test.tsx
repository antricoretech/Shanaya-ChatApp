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
    user: { id: 'account-1', email: 'person@example.com', display_name: 'Test Friend' },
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

import { AccountProfile } from '../app/components/account/AccountProfile';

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

describe('account profile controls', () => {
  it('updates display name and password through the API', async () => {
    mocks.request.mockImplementation(async (path: string) => {
      if (path === '/auth/sessions') return [];
      if (path === '/me/summary') return null;
      if (path === '/me') return { ...mocks.user, display_name: 'Updated Name' };
      if (path === '/me/password') return { message: 'Password updated. Other sessions have been signed out.' };
      return undefined;
    });

    const user = userEvent.setup();
    render(<AccountProfile />);

    await user.click(await screen.findByRole('button', { name: /Personal Details/i }));
    const nameInput = await screen.findByLabelText('Display name');
    await user.clear(nameInput);
    await user.type(nameInput, 'Updated Name');
    await user.click(screen.getByRole('button', { name: 'Save profile' }));

    await waitFor(() =>
      expect(mocks.request).toHaveBeenCalledWith('/me', {
        method: 'PATCH',
        body: { display_name: 'Updated Name' },
      })
    );

    await user.keyboard('{Escape}');
    await user.click(screen.getByRole('button', { name: /Security/i }));
    await user.type(screen.getByLabelText('Current password'), 'OldPass123!');
    await user.type(screen.getByLabelText('New password (min 8 characters)'), 'NewPass123!');
    await user.click(screen.getByRole('button', { name: 'Update password' }));

    await waitFor(() =>
      expect(mocks.request).toHaveBeenCalledWith('/me/password', {
        method: 'POST',
        body: { current_password: 'OldPass123!', new_password: 'NewPass123!' },
      })
    );
  });

  it('requires password reauthentication before deactivating or deleting account', async () => {
    mocks.request.mockImplementation(async (path: string) => {
      if (path === '/auth/sessions') return [];
      if (path === '/me/summary') return null;
      if (path === '/auth/reauthenticate') return { csrf_token: 'fresh-csrf' };
      if (path === '/me/deactivate') return undefined;
      return undefined;
    });

    const user = userEvent.setup();
    render(<AccountProfile />);

    await user.click(await screen.findByRole('button', { name: /Privacy/i }));
    await screen.findByRole('button', { name: 'Deactivate account' });
    await user.type(screen.getByLabelText('Confirm current password'), 'Current password 452!');
    await user.click(screen.getByRole('button', { name: 'Deactivate account' }));
    await user.click(await screen.findByRole('button', { name: 'Confirm Deactivate' }));

    await waitFor(() =>
      expect(mocks.request).toHaveBeenCalledWith('/auth/reauthenticate', {
        method: 'POST',
        body: { password: 'Current password 452!' },
      })
    );
    await waitFor(() => expect(mocks.request).toHaveBeenCalledWith('/me/deactivate', { method: 'POST' }));
    expect(mocks.setCsrf).toHaveBeenCalledWith('fresh-csrf');
    expect(mocks.clear).toHaveBeenCalledWith(true);
  });
});
