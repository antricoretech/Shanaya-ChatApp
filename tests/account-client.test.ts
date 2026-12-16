import { afterEach, describe, expect, it, vi } from 'vitest';
import { AccountTransport } from '../lib/api/account-client';
afterEach(() => vi.unstubAllGlobals());

describe('account transport', () => {
  it('sends cookies and the in-memory CSRF without storing credentials', async () => {
    const fetcher = vi.fn().mockResolvedValueOnce(Response.json({ csrf_token: 'csrf-memory-only' })).mockResolvedValueOnce(Response.json({ saved: true }));
    vi.stubGlobal('fetch', fetcher);
    const transport = new AccountTransport(() => {});
    await transport.request('/me', { method: 'PATCH', body: { display_name: 'Friend' } });
    expect(fetcher.mock.calls[1][1]).toMatchObject({ credentials: 'same-origin', headers: { 'X-CSRF-Token': 'csrf-memory-only' } });
    expect(localStorage.getItem('csrf_token')).toBeNull();
  });
  it('rejects late responses and aborts requests when an account changes', async () => {
    let resolve!: (value: Response) => void;
    const fetcher = vi.fn((_url: string, _options: RequestInit) => new Promise<Response>(done => { resolve = done; }));
    vi.stubGlobal('fetch', fetcher);
    const transport = new AccountTransport(() => {});
    const pending = transport.request('/conversations');
    const rejection = expect(pending).rejects.toMatchObject({ name: 'AbortError' });
    transport.clear(); resolve(Response.json({ items: [{ content: 'private account A' }] }));
    await rejection;
    expect(fetcher.mock.calls[0][1].signal?.aborted).toBe(true);
  });
  it('clears expired account state immediately', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(Response.json({ error: { code: 'authentication_required', message: 'Please sign in again.' } }, { status: 401 })));
    const clear = vi.fn(); const transport = new AccountTransport(clear);
    await expect(transport.request('/me')).rejects.toMatchObject({ status: 401 });
    expect(clear).toHaveBeenCalledOnce();
  });
});

it('cancels a write waiting for CSRF when the account changes', async () => {
  let resolve!: (value: Response) => void;
  const fetcher = vi.fn((_url: string, _options: RequestInit) => new Promise<Response>(done => { resolve = done; }));
  vi.stubGlobal('fetch', fetcher);
  const transport = new AccountTransport(() => {});
  const pending = transport.request('/me', { method: 'PATCH', body: { display_name: 'Old account' } });
  const rejection = expect(pending).rejects.toMatchObject({ name: 'AbortError' });
  transport.clear(); resolve(Response.json({ csrf_token: 'old-account-csrf' }));
  await rejection;
  expect(fetcher).toHaveBeenCalledOnce();
});

it('shares CSRF initialization for simultaneous writes', async () => {
  const fetcher = vi.fn().mockResolvedValueOnce(Response.json({ csrf_token: 'shared' }))
    .mockImplementation(async () => Response.json({ saved: true }));
  vi.stubGlobal('fetch', fetcher);
  const transport = new AccountTransport(() => {});
  await Promise.all([transport.request('/me', { method: 'PATCH' }), transport.request('/me/preferences', { method: 'PATCH' })]);
  expect(fetcher.mock.calls.filter(call => call[0] === '/api/v1/auth/csrf')).toHaveLength(1);
});

it('ignores an old 401 body after switching accounts', async () => {
  let resolve!: (value: unknown) => void;
  const json = new Promise(done => { resolve = done; });
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: false, status: 401, json: () => json }));
  const expired = vi.fn(); const transport = new AccountTransport(expired);
  const pending = transport.request('/me');
  const rejection = expect(pending).rejects.toMatchObject({ name: 'AbortError' });
  await Promise.resolve(); await Promise.resolve();
  transport.clear(); resolve({ error: { code: 'authentication_required' } });
  await rejection;
  expect(expired).not.toHaveBeenCalled();
});
