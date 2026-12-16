// Synthetic fixed-input performance experiment, separate from closed-loop quality.
import { test, expect, type BrowserContext, type Page } from '@playwright/test';
import { appendFileSync, readFileSync } from 'node:fs';
import { signup } from './helpers';

const directory = process.env.SHANAYA_STABILIZATION_OUTPUT;
if (!directory) throw new Error('Use the controlled experiment runner');
const manifest = JSON.parse(readFileSync(`${directory}/manifest.json`, 'utf8'));
const cases = JSON.parse(readFileSync(`${directory}/cases.json`, 'utf8')) as {
  id: string; language: string; mode: string; content: string;
}[];
let context: BrowserContext; let page: Page;
test.beforeAll(async ({ browser, request }) => {
  context = await browser.newContext({ baseURL: 'http://localhost:33003' }); page = await context.newPage();
  await signup(page, request, `stabilization-${crypto.randomUUID()}@example.com`);
});
test.afterAll(async () => { await context?.close(); });
test.afterEach(async ({}, info) => {
  if (info.status !== info.expectedStatus) appendFileSync(`${directory}/outcomes.jsonl`, JSON.stringify({
    scenario_id: info.title, status: 'browser_scenario_failed', automatic_retry: false,
    attempt: 1, tuning_use: manifest.tuning_use, variant: manifest.variant,
  }) + '\n');
});

for (const item of cases) test(item.id, async () => {
  await page.getByRole('button', { name: /New Chat|New conversation/i }).click();
  await expect(page.locator('[data-message-role="assistant"]')).toHaveCount(0);
  await expect(page.locator('[data-approved-text]')).toHaveCount(0);
  if (item.mode !== 'auto') {
    await page.evaluate(async (m) => {
      const list = await (await fetch('/api/v1/conversations')).json();
      const conv = list.items?.[0];
      if (!conv) return;
      const csrf = await (await fetch('/api/v1/auth/csrf')).json();
      await fetch(`/api/v1/conversations/${conv.id}`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': csrf.csrf_token },
        body: JSON.stringify({ mode: m }),
      });
    }, item.mode);
    await page.reload();
  }
  await page.evaluate(() => {
    const state = window as typeof window & { stabilization: { start?: number; first?: number; end?: number; failed?: number } };
    state.stabilization = {};
    document.addEventListener('submit', () => { state.stabilization.start = performance.now(); }, { once: true, capture: true });
    const observer = new MutationObserver(() => {
      const s = state.stabilization; if (s.start === undefined) return;
      const assistant = document.querySelector('[data-message-role="assistant"]');
      if (s.first === undefined && (document.querySelector('[data-approved-text]')?.textContent || assistant?.textContent)) s.first = performance.now();
      const stop = [...document.querySelectorAll('button')].some(b => b.textContent?.trim() === 'Stop generation');
      if (assistant && !stop) { s.end = performance.now(); observer.disconnect(); }
      if (document.querySelector('[role="alert"]')) { s.failed = performance.now(); observer.disconnect(); }
    });
    observer.observe(document.body, { childList: true, subtree: true, characterData: true });
  });
  await page.getByLabel('Message Shanaya', { exact: true }).fill(item.content);
  await page.getByRole('button', { name: 'Send message', exact: true }).click();
  await page.waitForFunction(() => {
    const s = (window as typeof window & { stabilization: { end?: number; failed?: number } }).stabilization;
    return s.end !== undefined || s.failed !== undefined;
  }, undefined, { timeout: 95000 });
  const row = await page.evaluate(async () => {
    const s = (window as typeof window & { stabilization: { start?: number; first?: number; end?: number; failed?: number } }).stabilization;
    const list = await (await fetch('/api/v1/conversations')).json();
    const states = await (await fetch(`/api/v1/conversations/${list.items[0].id}/generations`)).json();
    const generation = states.items[0];
    return { generation_id: generation?.id ?? null, status: generation?.status ?? 'not_reserved',
      code: generation?.error_code ?? null, prompt_version: generation?.prompt_version ?? null,
      first_approved_dom_seconds: s.first !== undefined && s.start !== undefined ? (s.first - s.start) / 1000 : null,
      completed_dom_seconds: s.end !== undefined && s.start !== undefined ? (s.end - s.start) / 1000 : null,
      usage: generation?.usage ?? null, output_characters: generation?.assistant_message?.content.length ?? null };
  });
  appendFileSync(`${directory}/results.jsonl`, JSON.stringify({ scenario_id: item.id, language: item.language,
    mode: item.mode, variant: manifest.variant, attempt: 1, tuning_use: manifest.tuning_use, synthetic: true, ...row }) + '\n');
  expect(row.status).toBe('completed');
  expect(row.prompt_version).toBe(manifest.prompt_version);
});
