import { test, expect } from '@playwright/test';
import { mailLink, signup, signout } from './helpers';
// Bound SMTP backlog waiting separately from six-second session expiry behavior.
test.setTimeout(90000);
const password = 'A browser test password 837!';
const email = () => `browser-${crypto.randomUUID()}@example.com`;

test('real cookies, private messages, proxy headers, logout and account switching', async ({ page, request, context }) => {
  await page.goto('/chat'); await page.getByLabel('Message Shanaya', { exact: true }).fill('guest demo stays local');
  await page.getByRole('button', { name: 'Send message', exact: true }).click();
  await signup(page, request, email());
  const cookie = (await context.cookies()).find(item => item.name === 'shanaya_session_dev');
  expect(cookie).toMatchObject({ httpOnly: true, secure: false, sameSite: 'Lax', domain: 'localhost', path: '/' });
  expect(await page.evaluate(() => document.cookie)).not.toContain('shanaya_session');
  const initial = await page.evaluate(async () => (await fetch('/api/v1/conversations')).json());
  expect(initial.items).toHaveLength(0);
  await page.getByRole('button', { name: /New Chat|New conversation/i }).click();
  await page.getByLabel('Message Shanaya', { exact: true }).fill('private message from account A');
  const sent = page.waitForResponse(response => response.url().endsWith('/messages') && response.request().method() === 'POST');
  await page.getByRole('button', { name: 'Send message', exact: true }).click();
  expect((await sent).request().headers()['x-csrf-token']).toBeTruthy();
  await expect(page.getByText('private message from account A', { exact: true })).toBeVisible();
  await page.reload(); await page.getByRole('navigation', { name: 'Saved conversations' }).getByRole('button').first().click();
  await expect(page.getByText('private message from account A', { exact: true })).toBeVisible();
  const id = crypto.randomUUID();
  const header = await page.evaluate(async value => (await fetch('/api/v1/health', { headers: { 'X-Request-ID': value } })).headers.get('x-request-id'), id);
  expect(header).toBe(id);
  const storage = await page.evaluate(() => JSON.stringify(localStorage));
  expect(storage).toContain('guest demo stays local'); expect(storage).not.toContain('private message from account A');
  expect(storage).not.toContain(password); expect(storage).not.toContain(cookie!.value);
  await signout(page);
  expect((await context.cookies()).some(item => item.name === 'shanaya_session_dev')).toBe(false);
  await signup(page, request, email());
  await expect(page.getByText('private message from account A', { exact: true })).toHaveCount(0);
  expect((await page.evaluate(async () => (await fetch('/api/v1/conversations')).json())).items).toHaveLength(0);
});

test('Mailpit password recovery, single-use links and rotated authentication', async ({ page, request, context }) => {
  const address = email(); await signup(page, request, address);
  const original = (await context.cookies()).find(item => item.name === 'shanaya_session_dev')!.value;
  await signout(page); await page.goto('/forgot-password');
  await page.getByLabel('Email', { exact: true }).fill(address); await page.getByRole('button', { name: 'Send email link' }).click();
  const link = await mailLink(request, address, 'reset-password');
  await page.goto(link); await page.getByLabel('Password', { exact: true }).fill('A new browser password 984!');
  await page.getByRole('button', { name: 'Continue', exact: true }).click(); await expect(page.getByRole('status').filter({ hasText: 'Password changed' })).toBeVisible();
  await page.goto(link); await page.getByLabel('Password', { exact: true }).fill('A second new password 721!'); await page.getByRole('button', { name: 'Continue', exact: true }).click();
  await expect(page.getByRole('alert').filter({ hasText: 'invalid or expired' })).toBeVisible();
  await page.goto('/sign-in'); await page.getByLabel('Email', { exact: true }).fill(address);
  await page.getByLabel('Password', { exact: true }).fill('A new browser password 984!'); await page.getByRole('button', { name: 'Continue', exact: true }).click();
  await expect(page.getByRole('button', { name: 'New conversation' })).toBeVisible();
  expect((await context.cookies()).find(item => item.name === 'shanaya_session_dev')!.value).not.toBe(original);
});

test('idle renewal and expiry remove account data from the browser', async ({ page, request }) => {
  await signup(page, request, email());
  const expires = await page.evaluate(async () => (await (await fetch('/api/v1/auth/sessions')).json())[0].expires_at);
  await page.waitForTimeout(3500);
  expect(await page.evaluate(async () => (await fetch('/api/v1/me')).status)).toBe(200);
  await page.waitForTimeout(3500);
  const renewed = await page.evaluate(async () => (await (await fetch('/api/v1/auth/sessions')).json())[0].expires_at);
  expect(renewed).toBe(expires);
  await page.waitForTimeout(7500);
  await page.reload(); await expect(page.getByText('Guest demo · Stored only')).toBeVisible();
  await expect(page.getByRole('button', { name: 'New conversation' })).toHaveCount(0);
});

test('fixed proxy rejects forged origins, missing CSRF and arbitrary destinations', async ({ page, request }) => {
  await page.goto('/home');
  const rejected = await request.post('http://localhost:33003/api/v1/auth/register', { headers: { Origin: 'https://evil.example' }, data: { email: email() } });
  expect(rejected.status()).toBe(403);
  const missing = await page.evaluate(async () => (await fetch('/api/v1/auth/register', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ email: 'blocked@example.com' }) })).status);
  expect(missing).toBe(403);
  await page.goto('http://127.0.0.1:33003/home');
  const crossOrigin = await page.evaluate(async () => { await fetch('/api/v1/auth/csrf'); return (await fetch('/api/v1/auth/register', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ email: 'cross-origin@example.com' }) })).status; });
  expect(crossOrigin).toBe(403);
  const fixed = await request.get('http://localhost:33003/api/v1/health?url=https://evil.example');
  expect(fixed.status()).toBe(200); expect((await fixed.json()).status).toBe('ok');
  expect((await request.get('http://localhost:33003/api/v1/http:evil')).status()).toBe(400);
});

test('mobile navigation and auth layout remain within the viewport', async ({ page }, testInfo) => {
  await page.setViewportSize({ width: 390, height: 844 }); await page.goto('/sign-in');
  await expect(page.getByRole('heading', { name: 'Welcome back' })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  await page.screenshot({ path: testInfo.outputPath('mobile-auth.png'), fullPage: true });
  await page.getByRole('button', { name: 'Open menu' }).click();
  await page.getByRole('dialog').getByRole('link', { name: /Moments/ }).click();
  await expect(page).toHaveURL(/\/moments$/);
  await page.setViewportSize({ width: 1440, height: 1000 }); await page.goto('/sign-in');
  await page.screenshot({ path: testInfo.outputPath('desktop-auth.png'), fullPage: true });
});

test('persona preview respects manual mode, restores Auto and preserves user history', async ({ page, request }, testInfo) => {
  await signup(page, request, email());
  await page.getByRole('button', { name: /New Chat|New conversation/i }).click();
  await expect(page.getByText('Style preview: Warm & balanced · AI responses disabled')).toBeInViewport();
  await page.getByLabel('Message Shanaya', { exact: true }).fill('Tell me a joke.');
  await page.getByRole('button', { name: 'Send message', exact: true }).click();
  await expect(page.getByText('Style preview: Playful · AI responses disabled')).toBeAttached();
  await page.reload();
  await page.getByRole('navigation', { name: 'Saved conversations' }).getByRole('button').first().click();
  await expect(page.getByText('Tell me a joke.', { exact: true })).toBeVisible();
  await expect(page.getByText('Style preview: Playful · AI responses disabled')).toBeAttached();
  await page.getByLabel('Message Shanaya', { exact: true }).fill('Please stop teasing.');
  await page.getByRole('button', { name: 'Send message', exact: true }).click();
  await expect(page.getByText('Style preview: Warm & balanced · AI responses disabled')).toBeAttached();
  const roles = await page.evaluate(async () => {
    const items = (await (await fetch('/api/v1/conversations')).json()).items;
    return (await (await fetch(`/api/v1/conversations/${items[0].id}/messages`)).json()).items.map((item: { role: string }) => item.role);
  });
  expect(roles).toEqual(['user','user']);
  await page.setViewportSize({ width: 390, height: 844 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  await page.getByLabel('Message Shanaya', { exact: true }).click();
  await page.getByLabel('Message Shanaya', { exact: true }).fill('A mobile draft stays local until sent.');
  await expect(page.getByLabel('Message Shanaya', { exact: true })).toHaveValue('A mobile draft stays local until sent.');
  await page.screenshot({ path: testInfo.outputPath('mobile-persona-preview.png'), fullPage: true });
});

test('profile preferences persist, account export reauthenticates, and deletion status completes', async ({ page, request }) => {
  await signup(page, request, email()); await page.goto('/profile');
  await page.getByLabel('Display name').fill('Profile Test');
  await page.getByRole('button', { name: 'Save profile' }).click();
  await expect(page.getByRole('status').filter({ hasText: 'Profile saved' })).toBeVisible();
  await page.getByLabel('Preferred language').selectOption('hindi');
  await page.getByLabel('Default conversation mode').selectOption('playful');
  await expect(page.getByRole('status').filter({ hasText: 'Preference saved' })).toBeVisible();
  await page.reload();
  await expect(page.getByLabel('Preferred language')).toHaveValue('hindi');
  await expect(page.getByLabel('Default conversation mode')).toHaveValue('playful');
  await page.goto('/chat'); await page.getByRole('button', { name: /New Chat|New conversation/i }).click();
  await page.goto('/profile');
  await page.getByLabel('Confirm current password').fill(password);
  const downloadPromise = page.waitForEvent('download');
  await page.getByRole('button', { name: 'Download my data' }).click();
  const download = await downloadPromise;
  expect(download.suggestedFilename()).toMatch(/^shanaya-account-export-.*\.json$/);
  const stream = await download.createReadStream();
  const chunks: Buffer[] = [];
  for await (const chunk of stream!) chunks.push(Buffer.from(chunk));
  const exported = JSON.parse(Buffer.concat(chunks).toString('utf8'));
  expect(exported.format).toBe('shanaya-account-export-v1');
  expect(exported.account.display_name).toBe('Profile Test');
  expect(exported.preferences).toMatchObject({ language_preference: 'hindi', default_conversation_mode: 'playful' });
  expect(JSON.stringify(exported)).not.toContain('password_hash');
  page.on('dialog', dialog => dialog.accept());
  await page.getByRole('button', { name: 'Delete account' }).click();
  await expect.poll(async () => page.getByRole('heading', { name: /Account deletion (in progress|complete)/ }).count(), { timeout: 15000 }).toBe(1);
  await expect(page.getByRole('heading', { name: 'Account deletion complete' })).toBeVisible({ timeout: 30000 });
});

test('private memory controls remain unavailable before the owner privacy gate and fit mobile Profile', async ({ page, request }) => {
  await signup(page, request, email());
  await page.goto('/profile');
  await expect(page.getByRole('heading', { name: 'Private memory' })).toBeVisible();
  await expect(page.getByText(/owner completes the separate privacy and security review/)).toBeVisible();
  await expect(page.getByRole('button', { name: 'Opt in to private memory' })).toHaveCount(0);
  const status = await page.evaluate(async () => (await (await fetch('/api/v1/private-memory/status')).json()));
  expect(status).toMatchObject({ available: false, consented: false, retrieval_active: false, stored_count: 0 });
  await page.setViewportSize({ width: 390, height: 844 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  await page.screenshot({ path: 'test-results/stage5-private-memory-mobile.png', fullPage: true });
});
