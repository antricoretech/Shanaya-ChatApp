import { expect, test, type Page, type APIRequestContext } from '@playwright/test';
const password = 'A browser test password 837!';
const email = () => `browser-${crypto.randomUUID()}@example.com`;
const mailpitUrl = process.env.SHANAYA_MAILPIT_URL;
if (!mailpitUrl) throw new Error('Set SHANAYA_MAILPIT_URL to the isolated loopback Mailpit API before browser tests');
const mailpit = new URL(mailpitUrl);
if (mailpit.protocol !== 'http:' || !mailpit.port ||
    !(mailpit.hostname === 'localhost' || mailpit.hostname === '::1' || /^127\./.test(mailpit.hostname))) {
  throw new Error('SHANAYA_MAILPIT_URL must use HTTP, an explicit port, and a loopback host');
}

export async function mailLink(request: APIRequestContext, recipient: string, route: string) {
  let id = '';
  await expect.poll(async () => {
    // The isolated inbox persists across suites; never assume the recipient's
    // message is among the first 50 messages during a delivery backlog.
    const response = await request.get(`${mailpitUrl}/api/v1/search`, { params: { query: `to:${recipient}` } });
    const inbox = await response.json();
    const message = inbox.messages?.find((item: { To: { Address: string }[]; Subject: string }) => item.To.some(to => to.Address === recipient) && item.Subject.includes(route.replaceAll('-', ' ')));
    id = message?.ID ?? ''; return !!id;
  }, { timeout: 90000 }).toBe(true);
  const response = await request.get(`${mailpitUrl}/api/v1/message/${id}`);
  const value = await response.json();
  const link = (value.Text as string).match(/https?:\/\/[^\s]+#token=[A-Za-z0-9_-]+/);
  if (!link) throw new Error('Expected a local single-use email link.');
  const parsed = new URL(link[0]);
  return `${parsed.pathname}${parsed.search}${parsed.hash}`;
}

export async function signup(page: Page, request: APIRequestContext, address: string) {
  test.setTimeout(Math.max(test.info().timeout, 180000));
  await page.goto('/register'); await page.getByLabel('Email', { exact: true }).fill(address);
  await page.getByRole('button', { name: 'Send email link' }).click();
  await expect(page.getByRole('status')).toContainText('instructions');
  const link = await mailLink(request, address, 'verify-email');
  await page.goto(link);
  await page.getByLabel('Display name', { exact: true }).fill('Browser Friend');
  await page.getByLabel('Password', { exact: true }).fill(password);
  await page.getByRole('checkbox', { name: /I attest/ }).check();
  await page.getByRole('checkbox', { name: /I acknowledge/ }).check();
  const verificationResponse = page.waitForResponse(response =>
    response.url().endsWith('/api/v1/auth/email/verify') && response.request().method() === 'POST');
  await page.getByRole('button', { name: 'Continue', exact: true }).click();
  const verified = await verificationResponse;
  if (!verified.ok()) {
    const payload = await verified.json().catch(() => ({}));
    throw new Error(`Synthetic verification failed with HTTP ${verified.status()}: ${payload.error?.code ?? 'unknown error'}`);
  }
  await expect(page.getByRole('button', { name: 'New conversation' })).toBeVisible();
  expect(page.url()).not.toContain('token');
}

export async function signout(page: Page) {
  await page.goto('/profile'); await page.getByRole('button', { name: 'Sign out', exact: true }).click();
  await expect(page.getByText('Guest demo · Stored only')).toBeVisible();
}
