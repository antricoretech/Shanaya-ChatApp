import { afterEach, describe, expect, it, vi } from 'vitest';
import { NextRequest } from 'next/server';
import { PUT } from '../app/api/v1/[...path]/route';

afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

describe('API proxy', () => {
  it('forwards PUT requests to the fixed API origin with cookies, CSRF, and body', async () => {
    const upstream = vi.fn().mockResolvedValue(Response.json({ saved: true }, { status: 200 }));
    vi.stubGlobal('fetch', upstream);
    vi.stubEnv('SHANAYA_API_URL', 'http://127.0.0.1:8000');
    vi.stubEnv('SHANAYA_PUBLIC_ORIGIN', 'http://localhost:3000');

    const request = new NextRequest('http://localhost:3000/api/v1/releases/interests', {
      method: 'PUT',
      headers: {
        Origin: 'http://localhost:3000',
        'Content-Type': 'application/json',
        Cookie: 'shanaya_session=synthetic-session',
        'X-CSRF-Token': 'synthetic-csrf',
      },
      body: JSON.stringify({ interests: ['stories'] }),
    });

    const response = await PUT(request, { params: Promise.resolve({ path: ['releases', 'interests'] }) });

    expect(response.status).toBe(200);
    await expect(response.json()).resolves.toEqual({ saved: true });
    expect(upstream).toHaveBeenCalledOnce();
    const [url, init] = upstream.mock.calls[0];
    expect(String(url)).toBe('http://127.0.0.1:8000/v1/releases/interests');
    expect(init.method).toBe('PUT');
    expect((init.headers as Headers).get('origin')).toBe('http://localhost:3000');
    expect((init.headers as Headers).get('cookie')).toBe('shanaya_session=synthetic-session');
    expect((init.headers as Headers).get('x-csrf-token')).toBe('synthetic-csrf');
    expect(init.body).toBe(JSON.stringify({ interests: ['stories'] }));
  });
});
