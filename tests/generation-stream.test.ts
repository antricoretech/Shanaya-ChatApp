import { afterEach, expect, it, vi } from 'vitest';
import { GenerationDecoder } from '../lib/api/generation-stream';
import { AccountTransport } from '../lib/api/account-client';
const id = '11111111-1111-4111-8111-111111111111';
const stream = '22222222-2222-4222-8222-222222222222';
const base = { generation_id: id, stream_id: stream, request_id: 'correlation', sequence: 0 };
const start = { ...base, type: 'generation_started', generation: { id, status: 'running' } };
const end = { ...base, sequence: 2, type: 'generation_completed', generation: { id, status: 'completed', assistant_message: { id: 'message', role: 'assistant', generation_id: id } } };
const frame = (event: object) => `event: ${(event as { type: string }).type}\r\ndata: ${JSON.stringify(event)}\r\n\r\n`;
afterEach(() => vi.unstubAllGlobals());

it('decodes one-byte UTF-8 fragments, comments and terminal state', () => {
  const parser = new GenerationDecoder(id); const events = [];
  const data = new TextEncoder().encode(': composing\r\n\r\n' + frame(start) + frame({ ...base, sequence: 1, type: 'text_delta', text: 'હેલો 💜' }) + frame(end));
  for (const byte of data) events.push(...parser.feed(new Uint8Array([byte])));
  parser.finish(); expect(events).toHaveLength(3); expect(events[1]).toMatchObject({ text: 'હેલો 💜' });
});
it('ignores identical duplicate events but rejects changed duplicates', () => {
  const parser = new GenerationDecoder(id);
  expect(parser.feed(new TextEncoder().encode(frame(start) + frame(start)))).toHaveLength(1);
  expect(() => parser.feed(new TextEncoder().encode(frame({ ...start, request_id: 'different' })))).toThrow();
});
it.each([
  { ...base, type: 'text_delta', text: 'no start' },
  { ...start, generation_id: 'other' },
  { ...start, sequence: 2 },
  { ...start, type: 'reasoning_delta' },
])('rejects ambiguous or foreign stream events %#', event => {
  expect(() => new GenerationDecoder(id).feed(new TextEncoder().encode(frame(event)))).toThrow();
});
it('requires a terminal event and bounds incomplete frames', () => {
  const parser = new GenerationDecoder(id); parser.feed(new TextEncoder().encode(frame(start)));
  expect(() => parser.finish()).toThrow(/interrupted/);
  expect(() => new GenerationDecoder(id).feed(new TextEncoder().encode('x'.repeat(65537)))).toThrow();
});
it('rejects output after terminal and invalid UTF-8', () => {
  const parser = new GenerationDecoder(id);
  parser.feed(new TextEncoder().encode(frame(start) + frame({ ...base, sequence: 1, type: 'generation_cancelled', reason: 'user_cancelled' })));
  expect(() => parser.feed(new TextEncoder().encode(frame({ ...base, sequence: 2, type: 'text_delta', text: 'late' })))).toThrow();
  expect(() => new GenerationDecoder(id).feed(new Uint8Array([255]))).toThrow();
});
it('keeps the stream account-scoped after headers have arrived', async () => {
  let deliver!: (data: Uint8Array) => void;
  const body = new ReadableStream<Uint8Array>({ start(controller) { deliver = value => { controller.enqueue(value); controller.close(); }; } });
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(body, { headers: { 'Content-Type': 'text/event-stream' } })));
  const transport = new AccountTransport(() => {}); transport.setCsrf('memory'); const receive = vi.fn();
  const pending = transport.streamGeneration('conversation', id, receive, new AbortController().signal);
  const rejection = expect(pending).rejects.toMatchObject({ name: 'AbortError' });
  await Promise.resolve(); await Promise.resolve(); transport.clear(); deliver(new TextEncoder().encode(frame(start)));
  await rejection; expect(receive).not.toHaveBeenCalled();
});
it('clears an expired session from an in-band cancellation', async () => {
  const body = frame(start) + frame({ ...base, sequence: 1, type: 'generation_cancelled', reason: 'session_expired' });
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(body, { headers: { 'Content-Type': 'text/event-stream' } })));
  const expired = vi.fn(); const transport = new AccountTransport(expired); transport.setCsrf('memory');
  await transport.streamGeneration('conversation', id, () => {}, new AbortController().signal);
  expect(expired).toHaveBeenCalledOnce();
});
