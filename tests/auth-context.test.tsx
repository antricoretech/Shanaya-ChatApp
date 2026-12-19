import { afterEach, describe, expect, it, vi } from 'vitest';
import { cleanup, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { AuthProvider } from '../lib/auth-context';
import { AuthForm } from '../app/components/account/AuthForm';

function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>(done => { resolve = done; });
  return { promise, resolve };
}

function response(status: number, payload: unknown): Response {
  return { ok: status >= 200 && status < 300, status, json: async () => payload } as Response;
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe('authentication request lifecycle', () => {
  it('keeps registration alive when the initial guest session check returns 401', async () => {
    const me = deferred<Response>();
    const csrf = deferred<Response>();
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const path = String(input);
      if (path.endsWith('/me')) return me.promise;
      if (path.endsWith('/auth/csrf')) return csrf.promise;
      if (path.endsWith('/auth/register')) {
        return response(200, {
          user: {
            id: '00000000-0000-0000-0000-000000000001',
            email: 'new-user@example.com',
            display_name: 'Niraj',
            email_verified: true,
            status: 'active',
            eligibility: 'self_attested',
            created_at: new Date().toISOString(),
          },
          session: {
            id: '00000000-0000-0000-0000-000000000002',
            created_at: new Date().toISOString(),
            last_seen_at: new Date().toISOString(),
            expires_at: new Date(Date.now() + 86400000).toISOString(),
            is_current: true,
          },
          csrf_token: 'synthetic-csrf-token',
        });
      }
      throw new Error(`Unexpected request: ${path}`);
    });
    vi.stubGlobal('fetch', fetchMock);

    const user = userEvent.setup();
    render(<AuthProvider><AuthForm screen="register"/></AuthProvider>);
    await user.type(screen.getByLabelText('Your Name'), 'Niraj');
    await user.type(screen.getByLabelText('Email (User ID)'), 'new-user@example.com');
    await user.type(screen.getByLabelText('Password'), 'SecurePass123');
    const checkboxes = screen.getAllByRole('checkbox') as HTMLInputElement[];
    for (const box of checkboxes) {
      if (!box.checked) await user.click(box);
    }
    await user.click(await screen.findByRole('button', { name: 'Create Account' }));

    await waitFor(() => expect(fetchMock).toHaveBeenCalledWith('/api/v1/auth/csrf', expect.anything()));
    me.resolve(response(401, { error: { code: 'authentication_required', message: 'Sign in required.' } }));
    csrf.resolve(response(200, { csrf_token: 'synthetic-csrf-token' }));

    await waitFor(() =>
      expect(fetchMock).toHaveBeenCalledWith('/api/v1/auth/register', expect.objectContaining({ method: 'POST' }))
    );
  });
});
