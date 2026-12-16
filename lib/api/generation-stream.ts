import type { ApiModels } from './account-client';
export type GenerationEvent = ApiModels['PublicGenerationEvent'];
const uuid = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
const terminal = new Set(['generation_completed', 'generation_failed', 'generation_cancelled']);

/** Strict, bounded SSE framing. Browser text is approved text, never provider tokens. */
export class GenerationDecoder {
  private decoder = new TextDecoder('utf-8', { fatal: true });
  private buffer = '';
  private stream = '';
  private sequence = -1;
  private ended = false;
  private duplicates = new Map<number, string>();
  private textBytes = 0;
  constructor(private generation: string) {}
  feed(bytes: Uint8Array): GenerationEvent[] {
    this.buffer += this.decoder.decode(bytes, { stream: true });
    const output: GenerationEvent[] = [];
    let match: RegExpExecArray | null;
    while ((match = /\r?\n\r?\n/.exec(this.buffer))) {
      const block = this.buffer.slice(0, match.index); this.buffer = this.buffer.slice(match.index + match[0].length);
      if (block.length > 65536) throw new Error('Invalid generation stream.');
      let name = ''; const data: string[] = [];
      for (const line of block.split(/\r?\n/)) {
        if (line.startsWith('event:')) name = line.slice(6).trim();
        if (line.startsWith('data:')) data.push(line.slice(5).replace(/^ /, ''));
      }
      if (!data.length) continue;
      const raw = data.join('\n');
      const event: GenerationEvent = JSON.parse(raw);
      if (!event || event.type !== name || event.generation_id !== this.generation || !uuid.test(event.stream_id) || typeof event.request_id !== 'string' || !Number.isSafeInteger(event.sequence) || event.sequence < 0) throw new Error('Invalid generation stream.');
      if (this.duplicates.has(event.sequence)) {
        if (this.duplicates.get(event.sequence) !== raw) throw new Error('Conflicting generation event.');
        continue;
      }
      if (this.ended || event.sequence !== this.sequence + 1 || (this.stream && this.stream !== event.stream_id)) throw new Error('Generation stream order changed.');
      if (event.sequence === 0 && event.type !== 'generation_started') throw new Error('Missing generation start.');
      if (event.type === 'text_delta') {
        if (typeof event.text !== 'string' || !event.text || event.text.length > 8000) throw new Error('Invalid approved text.');
        this.textBytes += new TextEncoder().encode(event.text).length;
        if (this.textBytes > 32768) throw new Error('Generation output exceeded its limit.');
      } else if (event.type === 'generation_started' || event.type === 'generation_completed') {
        if (!event.generation || event.generation.id !== this.generation || (event.type === 'generation_completed' && (event.generation.status !== 'completed' || event.generation.assistant_message?.role !== 'assistant' || event.generation.assistant_message.generation_id !== this.generation))) throw new Error('Invalid generation state.');
      } else if (event.type === 'generation_failed') {
        if (typeof event.code !== 'string' || typeof event.retryable !== 'boolean') throw new Error('Invalid generation failure.');
      } else if (event.type === 'generation_cancelled') {
        if (typeof event.reason !== 'string') throw new Error('Invalid generation cancellation.');
      } else throw new Error('Unsupported generation event.');
      this.stream = event.stream_id; this.sequence = event.sequence; this.ended = terminal.has(event.type);
      this.duplicates.set(event.sequence, raw); output.push(event);
      if (this.duplicates.size > 512) throw new Error('Too many generation events.');
    }
    if (this.buffer.length > 65536) throw new Error('Generation frame exceeded its limit.');
    return output;
  }
  finish() {
    this.buffer += this.decoder.decode();
    if (this.buffer.trim() || !this.ended) throw new Error('Generation connection interrupted. Recover its saved status.');
  }
}
