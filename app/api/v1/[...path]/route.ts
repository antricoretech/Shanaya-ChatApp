import { NextRequest } from 'next/server';

export const dynamic = 'force-dynamic';
const methods = new Set(['GET', 'POST', 'PUT', 'PATCH', 'DELETE']);

async function proxy(request: NextRequest, context: { params: Promise<{ path: string[] }> }) {
  const { path } = await context.params;
  const headers = new Headers({
    'Cache-Control': 'no-store',
    'Referrer-Policy': 'no-referrer',
    'X-Content-Type-Options': 'nosniff',
  });
  const failure = (status: number, code: string, message = 'Request could not be completed.') =>
    Response.json({ error: { code, message } }, { status, headers });

  if (!methods.has(request.method) || path.some(segment => !/^[a-zA-Z0-9_-]+(?:\.(?:jpg|jpeg|png|webp|svg|mp4|webm|mov|mp3|wav|m4a|ogg))?$/.test(segment))) {
    return failure(400, 'invalid_proxy_path', 'Invalid proxy path.');
  }

  // A fixed server setting is the sole upstream destination. No client header,
  // query, path, or redirect can select a different host.
  const upstream = new URL(process.env.SHANAYA_API_URL ?? 'http://127.0.0.1:8000');
  if (!['http:', 'https:'].includes(upstream.protocol) || upstream.username || upstream.password || upstream.pathname !== '/' || upstream.search || upstream.hash) {
    return failure(503, 'proxy_configuration', 'Invalid API proxy upstream configuration.');
  }

  const configuredOrigin = process.env.SHANAYA_PUBLIC_ORIGIN ?? request.nextUrl.origin;
  const origin = request.headers.get('origin');

  const isAllowedOrigin = (testOrigin: string | null): boolean => {
    if (!testOrigin) return false;
    if (testOrigin === request.nextUrl.origin) return true;
    if (configuredOrigin && testOrigin === configuredOrigin) return true;
    try {
      const parsed = new URL(testOrigin);
      const isLoopback = (host: string) => host === 'localhost' || host === '127.0.0.1' || host === '::1';
      const reqParsed = new URL(request.nextUrl.origin);
      if (parsed.protocol === reqParsed.protocol && parsed.port === reqParsed.port && isLoopback(parsed.hostname) && isLoopback(reqParsed.hostname)) {
        return true;
      }
      if (configuredOrigin) {
        const confParsed = new URL(configuredOrigin);
        if (parsed.protocol === confParsed.protocol && parsed.port === confParsed.port && isLoopback(parsed.hostname) && isLoopback(confParsed.hostname)) {
          return true;
        }
      }
    } catch {}
    return false;
  };

  if (request.method !== 'GET' && !isAllowedOrigin(origin)) {
    return failure(403, 'origin_rejected', 'Cross-origin request rejected. Access the app using its local URL.');
  }

  upstream.pathname = `/v1/${path.map(encodeURIComponent).join('/')}`;
  upstream.search = request.nextUrl.search;
  const forwarded = new Headers();
  for (const name of ['content-type', 'cookie', 'x-csrf-token', 'x-admin-csrf-token', 'x-request-id', 'x-device-id', 'accept', 'authorization']) {
    const value = request.headers.get(name);
    if (value) forwarded.set(name, value);
  }
  // Upstream FastAPI validates Origin against its configured CORS origins.
  // Use configured origin if set (or request.nextUrl.origin) to guarantee upstream compatibility.
  forwarded.set('origin', configuredOrigin);

  // Never trust a browser-supplied X-Forwarded-For. With the current local proxy,
  // abuse limits conservatively share the proxy IP plus separate account buckets.
  const isMediaUpload =
    ['POST', 'PUT', 'PATCH'].includes(request.method) &&
    path[0] === 'admin' &&
    (request.headers.get('content-type') ?? '').toLowerCase().includes('multipart/form-data');
  const isMediaGet =
    request.method === 'GET' &&
    (path[0] === 'media' || (path[0] === 'discover' && path[1] === 'media') || (path[0] === 'public' && path[1] === 'launch-media'));
  const isLongRunning =
    isMediaUpload ||
    isMediaGet ||
    (path.at(-1) === 'stream' && request.method === 'POST') ||
    (path[0] === 'admin' && (path.at(-1) === 'generate-daily' || path.at(-1) === 'test-llm'));
  const controller = new AbortController();
  const abort = () => controller.abort(); request.signal.addEventListener('abort', abort, { once: true });
  const configuredTimeout = Number(process.env.SHANAYA_STREAM_PROXY_TIMEOUT_MS ?? 150000);
  const timeout = setTimeout(abort, isLongRunning && Number.isFinite(configuredTimeout) ? Math.min(600000, Math.max(1000, configuredTimeout)) : 10000);
  const cleanup = () => { clearTimeout(timeout); request.signal.removeEventListener('abort', abort); };
  let handedOff = false;
  try {
    const maxBytes = isMediaUpload ? 60 * 1024 * 1024 : 65536;
    const contentLength = Number(request.headers.get('content-length') ?? 0);
    if (contentLength > maxBytes) return failure(413, 'request_too_large', 'Request payload exceeds maximum allowed size.');
    let body: BodyInit | undefined;
    if (request.method !== 'GET' && request.body) {
      const reader = request.body.getReader();
      const chunks: Uint8Array[] = []; let size = 0;
      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        size += value.byteLength;
        if (size > maxBytes) { await reader.cancel(); return failure(413, 'request_too_large', 'Request payload exceeds maximum allowed size.'); }
        chunks.push(value);
      }
      body = isMediaUpload ? Buffer.concat(chunks) : Buffer.concat(chunks).toString('utf8');
    }
    const response = await fetch(upstream, { method: request.method, headers: forwarded, body: body || undefined, redirect: 'manual', cache: 'no-store', signal: controller.signal });
    if (response.status >= 300 && response.status < 400) return failure(502, 'upstream_redirect', 'Upstream returned an unexpected redirect.');
    for (const name of ['content-type', 'x-request-id', 'retry-after', 'content-length', 'etag']) {
      const value = response.headers.get(name);
      if (value) headers.set(name, value);
    }
    const upstreamCc = response.headers.get('cache-control');
    if (upstreamCc && upstreamCc.toLowerCase().startsWith('public,')) {
      headers.set('Cache-Control', upstreamCc);
    }
    for (const value of response.headers.getSetCookie()) headers.append('set-cookie', value);
    const isSSE = response.headers.get('content-type')?.startsWith('text/event-stream');
    if (isSSE) { headers.set('Cache-Control', 'no-store, no-transform'); headers.set('X-Accel-Buffering', 'no'); }
    if (!response.body) return new Response(null, { status: response.status, headers });
    const reader = response.body.getReader(); handedOff = true;
    const bodyStream = new ReadableStream<Uint8Array>({
      async pull(target) {
        try { const { value, done } = await reader.read(); if (done) { cleanup(); reader.releaseLock(); target.close(); } else target.enqueue(value); }
        catch { cleanup(); controller.abort(); target.error(new Error('Upstream connection interrupted.')); }
      },
      async cancel() { cleanup(); controller.abort(); await reader.cancel().catch(() => {}); },
    });
    return new Response(bodyStream, { status: response.status, headers });
  } catch {
    return failure(503, 'api_unavailable');
  } finally { if (!handedOff) cleanup(); }
}

export { proxy as GET, proxy as POST, proxy as PUT, proxy as PATCH, proxy as DELETE };
