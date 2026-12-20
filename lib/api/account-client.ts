import { GenerationDecoder, type GenerationEvent } from './generation-stream';
import type { components } from './generated/transport';

export type ApiModels = components['schemas'];
export type AccountUser = ApiModels['UserOutput'];
export type Conversation = ApiModels['ConversationOutput'];
export type SavedMessage = ApiModels['MessageOutput'];
export type ConversationMode = ApiModels['Mode'];

export class ApiFailure extends Error {
  constructor(public status: number, public code: string, message: string) { super(message); }
}

function getClientDeviceId(): string | null {
  try {
    if (typeof window === 'undefined' || !window.localStorage) return null;
    const key = 'shanaya_device_id';
    let id = window.localStorage.getItem(key);
    if (!id) {
      id = typeof crypto !== 'undefined' && crypto.randomUUID ? crypto.randomUUID() : `${Date.now()}-${Math.random().toString(36).slice(2)}`;
      window.localStorage.setItem(key, id);
    }
    return id;
  } catch {
    return null;
  }
}

/** Cookie credentials are never read by JS. CSRF and account data live in memory.
 * Epoch cancellation prevents stale responses crossing an account boundary. */
export class AccountTransport {
  private csrf = '';
  private epoch = 0;
  private csrfLoading: Promise<void> | null = null;
  private pending = new Set<AbortController>();
  constructor(private expired: () => void) {}
  clear() { this.epoch++; this.csrf = ''; this.csrfLoading = null; for (const request of this.pending) request.abort(); this.pending.clear(); }
  setCsrf(value: string) { this.csrf = value; }
  async request<T>(path: string, options: { method?: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE'; body?: unknown } = {}): Promise<T> {
    const generation = this.epoch;
    const ensureCurrent = () => { if (generation !== this.epoch) throw new DOMException('Account changed', 'AbortError'); };
    const method = options.method ?? 'GET';
    if (method !== 'GET' && !this.csrf) {
      this.csrfLoading ??= this.request<ApiModels['CsrfOutput']>('/auth/csrf').then(value => {
        ensureCurrent(); this.csrf = value.csrf_token;
      }).finally(() => { if (generation === this.epoch) this.csrfLoading = null; });
      await this.csrfLoading;
    }
    ensureCurrent();
    const controller = new AbortController();
    this.pending.add(controller);
    try {
      const deviceId = getClientDeviceId();
      const response = await fetch(`/api/v1${path}`, { method, credentials: 'same-origin', cache: 'no-store', signal: controller.signal,
        headers: { 'Content-Type': 'application/json', ...(method !== 'GET' ? { 'X-CSRF-Token': this.csrf } : {}), ...(deviceId ? { 'X-Device-ID': deviceId } : {}) },
        body: options.body === undefined ? undefined : JSON.stringify(options.body) });
      if (generation !== this.epoch) throw new DOMException('Account changed', 'AbortError');
      if (!response.ok) {
        const payload = await response.json().catch(() => ({}));
        ensureCurrent();
        // Failed login is public and must not discard its usable pre-auth CSRF.
        if (response.status === 401 && payload.error?.code === 'authentication_required') this.expired();
        throw new ApiFailure(response.status, payload.error?.code ?? 'request_failed', payload.error?.message ?? 'Please try again.');
      }
      const value = response.status === 204 ? undefined as T : await response.json() as T;
      if (generation !== this.epoch) throw new DOMException('Account changed', 'AbortError');
      return value;
    } finally { this.pending.delete(controller); }
  }
  async streamGeneration(conversation: string, id: string, receive: (event: GenerationEvent) => void, signal: AbortSignal): Promise<void> {
    const epoch = this.epoch;
    const check = () => { if (epoch !== this.epoch || signal.aborted) throw new DOMException('Account changed or stream stopped', 'AbortError'); };
    if (!this.csrf) { await this.request<ApiModels['CsrfOutput']>('/auth/csrf').then(value => { check(); this.csrf = value.csrf_token; }); }
    check();
    const controller = new AbortController();
    const abort = () => controller.abort(); signal.addEventListener('abort', abort, { once: true }); this.pending.add(controller);
    let reader: ReadableStreamDefaultReader<Uint8Array> | undefined;
    try {
      const response = await fetch(`/api/v1/conversations/${encodeURIComponent(conversation)}/generations/${encodeURIComponent(id)}/stream`, { method: 'POST', credentials: 'same-origin', cache: 'no-store', signal: controller.signal,
        headers: { Accept: 'text/event-stream', 'X-CSRF-Token': this.csrf } });
      check();
      if (!response.ok) {
        const body = await response.json().catch(() => ({})); check();
        if (response.status === 401 && body.error?.code === 'authentication_required') this.expired();
        throw new ApiFailure(response.status, body.error?.code ?? 'stream_failed', body.error?.message ?? 'AI connection unavailable. Recover its saved status.');
      }
      if (!response.headers.get('content-type')?.startsWith('text/event-stream') || !response.body) throw new Error('Invalid generation response.');
      const parser = new GenerationDecoder(id); reader = response.body.getReader();
      while (true) {
        const { value, done } = await reader.read(); check();
        if (done) break;
        for (const event of parser.feed(value)) { check(); if (event.type === 'generation_cancelled' && event.reason === 'session_expired') { this.expired(); check(); } receive(event); }
      }
      check(); parser.finish();
    } finally {
      controller.abort(); await reader?.cancel().catch(() => {}); reader?.releaseLock();
      this.pending.delete(controller); signal.removeEventListener('abort', abort);
    }
  }

}
