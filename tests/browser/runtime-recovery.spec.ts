// Explicitly authorized synthetic interruption. Run only with other inference paused.
import { test, expect } from '@playwright/test';
import { execFileSync } from 'node:child_process';
import { existsSync, writeFileSync, unlinkSync } from 'node:fs';
import { homedir } from 'node:os';
import { join } from 'node:path';
import { signup } from './helpers';

const lms = join(homedir(), '.lmstudio/bin/lms');
const intentional = '/tmp/shanaya-task0052-intentional-runtime';
test('explicit model unload preserves saved user text and manual recovery persists once', async ({ page, request }) => {
  if (!existsSync('/tmp/shanaya-task0052-model-comparison-active')) throw new Error('Pause all other model submissions before this controlled test');
  if (existsSync(intentional)) throw new Error('Another intentional runtime window is active');
  await signup(page, request, `runtime-${crypto.randomUUID()}@example.com`);
  await page.getByRole('button', { name: 'New conversation', exact: true }).click();
  await expect.poll(async () => (await (await page.request.get('/api/v1/inference/status')).json()).status).toBe('ready');
  writeFileSync(intentional, 'synthetic unload/reload test\n', { flag: 'wx' });
  let unloaded = false;
  try {
    execFileSync(lms, ['unload', 'shanaya-qwen3-14b'], { stdio: 'ignore', timeout: 30000 }); unloaded = true;
    await expect.poll(async () => (await (await page.request.get('/api/v1/inference/status')).json()).status, { timeout: 10000 }).toBe('unavailable');
    await page.getByLabel('Message Shanaya', { exact: true }).fill('Synthetic recovery check: reply with one short kind sentence in English.');
    await page.getByRole('button', { name: 'Send message', exact: true }).click();
    await expect(page.getByRole('alert').filter({ hasText: 'unavailable' })).toBeVisible();
    await expect(page.locator('[data-message-role="user"]')).toHaveCount(1);
    await expect(page.locator('[data-message-role="assistant"]')).toHaveCount(0);
    const conversations = await (await page.request.get('/api/v1/conversations')).json();
    const path = `/api/v1/conversations/${conversations.items[0].id}`;
    expect((await (await page.request.get(`${path}/generations`)).json()).items).toHaveLength(0);
    execFileSync(lms, ['load', 'qwen3-14b', '--context-length', '8192', '--parallel', '1', '--gpu', 'max', '--identifier', 'shanaya-qwen3-14b', '--yes'], { stdio: 'ignore', timeout: 60000 }); unloaded = false;
    await expect.poll(async () => (await (await page.request.get('/api/v1/inference/status')).json()).status, { timeout: 15000 }).toBe('ready');
    // No automatic replay: restoration alone must not create an attempt or reply.
    expect((await (await page.request.get(`${path}/generations`)).json()).items).toHaveLength(0);
    await expect(page.locator('[data-message-role="assistant"]')).toHaveCount(0);
    await page.getByRole('button', { name: 'Retry AI response', exact: true }).click();
    await expect(page.locator('[data-message-role="assistant"]')).toHaveCount(1, { timeout: 95000 });
    await expect(page.getByRole('button', { name: 'Stop generation' })).toHaveCount(0);
    const states = (await (await page.request.get(`${path}/generations`)).json()).items;
    expect(states).toHaveLength(1); expect(states[0].status).toBe('completed');
    const messages = (await (await page.request.get(`${path}/messages`)).json()).items;
    expect(messages.filter((m: { role: string }) => m.role === 'assistant')).toHaveLength(1);
    await page.reload();
    await page.getByRole('navigation', { name: 'Saved conversations' }).getByRole('button').first().click();
    await expect(page.locator('[data-message-role="assistant"]')).toHaveCount(1);
    const recovered = (await (await page.request.get(`${path}/generations`)).json()).items;
    expect(recovered).toHaveLength(1); expect(recovered[0].assistant_message.id).toBe(states[0].assistant_message.id);
  } finally {
    try {
      if (unloaded) execFileSync(lms, ['load', 'qwen3-14b', '--context-length', '8192', '--parallel', '1', '--gpu', 'max', '--identifier', 'shanaya-qwen3-14b', '--yes'], { stdio: 'ignore', timeout: 60000 });
    } finally { unlinkSync(intentional); }
  }
});
