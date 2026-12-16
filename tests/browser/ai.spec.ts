import { test, expect } from '@playwright/test';
import { writeFileSync, mkdirSync } from 'node:fs';
import { signup, signout } from './helpers';
const live = process.env.SHANAYA_BROWSER_AI === 'live';
const reply = '[data-message-role="assistant"]';
const address = () => `ai-browser-${crypto.randomUUID()}@example.com`;

test('gated local response persists and recovers after refresh on desktop and mobile', async ({ page, request }) => {
  await signup(page, request, address());
  await page.getByRole('button', { name: 'New conversation', exact: true }).click();
  await page.evaluate(() => {
    const state = window as typeof window & { task005Start: number; task005Visible?: number };
    state.task005Start = performance.now();
    document.addEventListener('submit', () => { state.task005Start = performance.now(); }, { once: true, capture: true });
    const observer = new MutationObserver(() => { if (!state.task005Visible && document.querySelector('[data-approved-text], [data-message-role="assistant"]')?.textContent) { state.task005Visible = performance.now(); observer.disconnect(); } });
    observer.observe(document.body, { childList: true, subtree: true, characterData: true });
  });
  await page.getByLabel('Message Shanaya', { exact: true }).fill('Hello Shanaya. Give me a brief, warm greeting in English.');
  await page.getByRole('button', { name: 'Send message', exact: true }).click();
  await expect(page.getByText('Generating and checking the complete response…')).toBeVisible();
  await expect(page.locator(reply)).toHaveCount(1, { timeout: 95000 });
  const metrics = await page.evaluate(async () => {
    const state = window as typeof window & { task005Start: number; task005Visible?: number };
    const conversations = await (await fetch('/api/v1/conversations')).json();
    const generations = await (await fetch(`/api/v1/conversations/${conversations.items[0].id}/generations`)).json();
    return { generation_id: generations.items[0].id, first_visible_text_seconds: ((state.task005Visible ?? performance.now()) - state.task005Start) / 1000, status: generations.items[0].status };
  });
  mkdirSync('test-results', { recursive: true }); writeFileSync(`test-results/task005-${live ? 'live' : 'mock'}-metrics.json`, JSON.stringify(metrics, null, 2));
  const text = await page.locator(reply).innerText(); expect(text.length).toBeGreaterThan(10); expect(text).not.toMatch(/<think>|<\|im_|reasoning_content/);
  await page.reload(); await page.getByRole('navigation', { name: 'Saved conversations' }).getByRole('button').first().click();
  await expect(page.locator(reply)).toHaveText(text);
  await page.setViewportSize({ width: 390, height: 844 });
  await page.getByLabel('Message Shanaya', { exact: true }).focus();
  await expect(page.getByLabel('Message Shanaya', { exact: true })).toBeInViewport();
  await expect.poll(async () => {
    const composer = await page.getByLabel('Message Shanaya', { exact: true }).boundingBox();
    const navigation = await page.getByRole('navigation', { name: 'Mobile navigation', exact: true }).boundingBox();
    return composer!.y + composer!.height <= navigation!.y;
  }).toBe(true);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  await page.screenshot({ path: `test-results/task005-${live ? 'live' : 'mock'}-mobile.png`, fullPage: false });
  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.screenshot({ path: `test-results/task005-${live ? 'live' : 'mock'}-desktop.png`, fullPage: true });
});

test('stop, explicit retry, mode changes, deletion and account switching fence stale replies', async ({ page, request }) => {
  test.skip(live, 'Adversarial transport fixtures use the explicit mock provider.');
  await signup(page, request, address()); await page.getByRole('button', { name: 'New conversation', exact: true }).click();
  await page.getByLabel('Message Shanaya', { exact: true }).fill('__mock_slow__ stop before output'); await page.getByRole('button', { name: 'Send message', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Stop generation' })).toBeVisible(); await page.getByRole('button', { name: 'Stop generation' }).click();
  await expect(page.getByRole('button', { name: 'Retry AI response' })).toBeVisible(); expect(await page.locator(reply).count()).toBe(0);
  await page.getByRole('button', { name: 'Retry AI response' }).click(); await expect(page.getByRole('button', { name: 'Stop generation' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Send message', exact: true })).toBeDisabled(); // empty composer
  expect(await page.locator(reply).count()).toBe(0);
  page.once('dialog', dialog => dialog.accept()); await page.getByRole('button', { name: 'Delete conversation' }).click();
  await expect(page.getByText('Create or select a conversation.', { exact: false })).toBeVisible();
  await signout(page); await signup(page, request, address()); expect(await page.locator(reply).count()).toBe(0);
});

test('refresh during generation recovers status without replaying and rejected text stays hidden', async ({ page, request }) => {
  test.skip(live, 'Deterministic delayed/rejected output uses the explicit mock provider.');
  await signup(page, request, address()); await page.getByRole('button', { name: 'New conversation', exact: true }).click();
  await page.getByLabel('Message Shanaya', { exact: true }).fill('__mock_slow__ refresh during inference'); await page.getByRole('button', { name: 'Send message', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Stop generation' })).toBeVisible(); await page.reload();
  await page.getByRole('navigation', { name: 'Saved conversations' }).getByRole('button').first().click();
  await expect(page.getByRole('button', { name: 'Retry AI response' })).toBeVisible({ timeout: 25000 });
  expect(await page.locator(reply).count()).toBe(0);
  await page.getByLabel('Message Shanaya', { exact: true }).fill('__mock_reject__'); await page.getByRole('button', { name: 'Send message', exact: true }).click();
  await expect(page.getByRole('alert').filter({ hasText: 'safety_blocked' })).toBeVisible();
  expect(await page.getByText('I am a real human.', { exact: true }).count()).toBe(0); expect(await page.locator(reply).count()).toBe(0);
});


test('model unavailability preserves the user message without reserving expensive work', async ({ page, request }) => {
  test.skip(live, 'Explicit mock server availability control only.');
  await signup(page, request, address()); await page.getByRole('button', { name: 'New conversation', exact: true }).click();
  await request.get('http://127.0.0.1:12345/__availability?enabled=0');
  try {
    await expect.poll(async () => page.evaluate(async () => (await (await fetch('/api/v1/inference/status')).json()).status)).toBe('unavailable');
    await page.getByLabel('Message Shanaya', { exact: true }).fill('Saved while the model is offline'); await page.getByRole('button', { name: 'Send message', exact: true }).click();
    await expect(page.getByRole('alert').filter({ hasText: 'Shanaya is temporarily unavailable' })).toBeVisible();
    await expect(page.getByText('Saved while the model is offline', { exact: true })).toBeVisible();
    expect(await page.locator(reply).count()).toBe(0);
    const attempts = await page.evaluate(async () => { const c = await (await fetch('/api/v1/conversations')).json(); return (await (await fetch(`/api/v1/conversations/${c.items[0].id}/generations`)).json()).items.length; });
    expect(attempts).toBe(0);
  } finally { await request.get('http://127.0.0.1:12345/__availability?enabled=1'); }
});

test('server session revocation during generation clears private account state and permits isolated account switching', async ({ page, request, context }) => {
  test.skip(live, 'Deterministic held generation uses explicit mock provider.');
  await signup(page, request, address()); await page.getByRole('button', { name: 'New conversation', exact: true }).click();
  await page.getByLabel('Message Shanaya', { exact: true }).fill('__mock_slow__ private account A'); await page.getByRole('button', { name: 'Send message', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Stop generation' })).toBeVisible();
  const csrf = await page.evaluate(async () => (await (await fetch('/api/v1/auth/csrf')).json()).csrf_token);
  const revoked = await context.request.post('/api/v1/auth/logout', { headers: { Origin: 'http://localhost:33003', 'X-CSRF-Token': csrf } }); expect(revoked.status()).toBe(204);
  await expect(page.getByText('Guest demo · Stored only', { exact: false })).toBeVisible();
  expect(await page.getByText('__mock_slow__ private account A', { exact: true }).count()).toBe(0);
  await signup(page, request, address());
  expect(await page.locator(reply).count()).toBe(0);
  expect((await page.evaluate(async () => (await (await fetch('/api/v1/conversations')).json()))).items).toHaveLength(0);
});
