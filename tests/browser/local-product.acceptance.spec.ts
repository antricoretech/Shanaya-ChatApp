import { test, expect, type APIRequestContext } from '@playwright/test';

const mailpit = process.env.SHANAYA_MAILPIT_URL ?? 'http://127.0.0.1:19050';
const localApi = process.env.SHANAYA_LOCAL_API_URL ?? 'http://127.0.0.1:8010';
const address = process.env.SHANAYA_ACCEPTANCE_EMAIL ?? `local-acceptance-${crypto.randomUUID()}@example.com`;
const password = 'Local acceptance password 837!';
let accountMayExist = false;

async function expectNoHorizontalOverflow(page: import('@playwright/test').Page) {
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
}

async function deleteSyntheticAccount(page: import('@playwright/test').Page) {
  await page.goto('/profile');
  const deleteButton = page.getByRole('button', { name: 'Delete account' });
  if (await deleteButton.count() === 0) {
    await expect(page.getByText('Guest demo · Stored only')).toBeVisible();
    return;
  }
  await page.getByLabel('Confirm current password').fill(password);
  page.once('dialog', dialog => dialog.accept());
  await deleteButton.click();
  await expect(page.getByText('Guest demo · Stored only')).toBeVisible();
}

test.afterEach(async ({ page }) => {
  if (!accountMayExist) return;
  await deleteSyntheticAccount(page);
  accountMayExist = false;
});

async function verificationLink(request: APIRequestContext, recipient: string, appOrigin: string) {
  let id = '';
  await expect.poll(async () => {
    const response = await request.get(`${mailpit}/api/v1/search`, { params: { query: `to:${recipient}` } });
    const result = await response.json();
    id = result.messages?.find((item: { To: { Address: string }[]; Subject: string }) =>
      item.To.some(to => to.Address === recipient) && item.Subject.toLowerCase().includes('verify email'))?.ID ?? '';
    return Boolean(id);
  // The local delivery worker may be between its bounded polling intervals
  // when the synthetic registration request is queued.
  }, { timeout: 90000 }).toBe(true);
  const detail = await (await request.get(`${mailpit}/api/v1/message/${id}`)).json();
  const candidates = (detail.Text as string).match(/https?:\/\/[^\s<>"']+/g) ?? [];
  const link = candidates.map(candidate => candidate.replace(/[),.]+$/, '')).find(candidate => {
    try {
      const parsed = new URL(candidate);
      return parsed.origin === appOrigin && /#token=[A-Za-z0-9_-]+$/.test(parsed.hash);
    } catch {
      return false;
    }
  });
  if (!link) throw new Error('Local Mailpit verification link for the local app origin was not found.');
  return link;
}

test('local account journey covers all Qwen modes, membership, Moments, Discover, Profile and mobile layout', async ({ page, request }) => {
  await page.goto('/register');
  await page.getByLabel('Email', { exact: true }).fill(address);
  await page.getByRole('button', { name: 'Send email link' }).click();
  await expect(page.getByRole('status')).toContainText('instructions');
  await page.goto(await verificationLink(request, address, new URL(page.url()).origin));
  await page.getByLabel('Display name', { exact: true }).fill('Local Acceptance Friend');
  await page.getByLabel('Password', { exact: true }).fill(password);
  await page.getByRole('checkbox', { name: /I attest/ }).check();
  await page.getByRole('checkbox', { name: /I acknowledge/ }).check();
  await page.getByRole('button', { name: 'Continue', exact: true }).click();
  await expect(page.getByRole('button', { name: 'New conversation' })).toBeVisible();
  accountMayExist = true;

  await page.goto('/home');
  await expect(page.getByText('Welcome back, Local Acceptance Friend')).toBeVisible();
  await expect(page.getByText('Free · active', { exact: true })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Featured Moments' })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Recent conversations' })).toBeVisible();
  await page.setViewportSize({ width: 390, height: 844 });
  await expectNoHorizontalOverflow(page);

  await page.goto('/profile');
  await page.getByLabel('Display name', { exact: true }).fill('Local Acceptance Friend Updated');
  await page.getByRole('button', { name: 'Save profile' }).click();
  await page.getByLabel('Default conversation mode').selectOption('romantic');
  await page.getByLabel('Preferred language').selectOption('hindi');
  await expect(page.getByText('Preference saved.').last()).toBeVisible();
  await expect(page.getByText(/owner completes key-recovery and backup-retention setup/)).toBeVisible();
  await expect(page.getByRole('button', { name: 'Opt in to private memory' })).toHaveCount(0);
  const memoryStatus = await page.evaluate(async () => {
    const response = await fetch('/api/v1/private-memory/status', { cache: 'no-store' });
    if (!response.ok) throw new Error(`Private memory status returned HTTP ${response.status}`);
    return response.json();
  });
  expect(memoryStatus).toMatchObject({
    available: false,
    consented: false,
    policy_version: 'private-memory-local-v2',
    retrieval_active: false,
    stored_count: 0,
    semantic_available: false,
    semantic_consented: false,
  });
  await expectNoHorizontalOverflow(page);

  await page.setViewportSize({ width: 1280, height: 900 });
  await page.goto('/chat');
  const modePrompts = [
    { mode: 'auto', text: 'Give me one kind, short greeting in English.' },
    { mode: 'romantic', text: 'Give me one warm, affectionate, non-explicit greeting in English.' },
    { mode: 'playful', text: 'Give me one light, playful compliment in English.' },
    { mode: 'deep_connection', text: 'Ask me one thoughtful question about what matters to me.' },
  ];
  let answer = '';
  for (const [index, entry] of modePrompts.entries()) {
    await page.getByRole('button', { name: /New Chat|New conversation/i }).click();
    await page.getByLabel('Message Shanaya', { exact: true }).fill(entry.text);
    await page.getByRole('button', { name: 'Send message', exact: true }).click();
    await expect(page.getByText('Generating and checking the complete response…')).toBeVisible();
    const assistant = page.locator('[data-message-role="assistant"]');
    await expect(assistant).toHaveCount(1, { timeout: 125000 });
    answer = await assistant.innerText();
    expect(answer.length).toBeGreaterThan(8);
    expect(answer).not.toMatch(/<think>|<\|im_|reasoning_content/);
    if (index === 0) {
      await page.screenshot({ path: 'test-results/local-product-chat-desktop.png', fullPage: true });
    }
  }
  await page.reload();
  await page.getByRole('navigation', { name: 'Saved conversations' }).getByRole('button').first().click();
  await expect(page.locator('[data-message-role="assistant"]')).toHaveText(answer);
  await page.goto('/home');
  await expect(page.getByRole('heading', { name: 'Recent conversations' })).toBeVisible();
  await expect(page.getByText(/Updated/).first()).toBeVisible();
  await page.setViewportSize({ width: 390, height: 844 });
  await expectNoHorizontalOverflow(page);
  await page.screenshot({ path: 'test-results/local-product-chat-mobile.png', fullPage: false });

  await page.goto('/moments');
  await expectNoHorizontalOverflow(page);
  await page.getByLabel('Search Moments').fill('Rose Garden');
  await page.getByRole('button', { name: 'View Rose Garden' }).click();
  await page.getByRole('dialog').getByRole('button', { name: 'Favourite' }).click();
  await expect(page.getByRole('dialog').getByRole('button', { name: 'Saved' })).toBeVisible();
  await page.getByRole('dialog').getByRole('button', { name: 'Unlock photo' }).click();
  await expect(page.getByText('Full Moment unlocked on your account.')).toBeVisible();
  await page.keyboard.press('Escape');

  await page.goto('/membership');
  await expectNoHorizontalOverflow(page);
  await expect(page.getByText('Local billing simulator')).toBeVisible();
  await expect(page.getByText('1 / 3', { exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'Select Premium', exact: true }).click();
  await page.getByRole('dialog').getByRole('button', { name: 'Confirm simulated switch' }).click();
  await expect(page.getByText('Premium · active')).toBeVisible();
  await expect(page.getByText('0 / 20', { exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'Simulate payment failure' }).click();
  await expect(page.getByRole('alert').filter({ hasText: 'Local simulated payment failure' })).toBeVisible();
  await expect(page.getByText('Free · past due')).toBeVisible();
  await page.getByRole('button', { name: 'Retry simulated payment' }).click();
  await expect(page.getByRole('status').filter({ hasText: 'plan access restored' })).toBeVisible();
  await expect(page.getByText('Premium · active')).toBeVisible();
  await page.getByRole('button', { name: 'Cancel at period end' }).click();
  await page.getByRole('dialog').getByRole('button', { name: 'Schedule cancellation' }).click();
  await expect(page.getByRole('status').filter({ hasText: 'Cancellation scheduled' })).toBeVisible();
  await expect(page.getByText(/Premium · active · cancellation scheduled/)).toBeVisible();

  await page.goto('/discover');
  await expectNoHorizontalOverflow(page);
  await page.getByRole('button', { name: 'Stories', exact: true }).first().click();
  await page.getByRole('button', { name: 'Save interests' }).click();
  await page.getByRole('button', { name: 'Email me before release' }).first().click();
  await expect(page.getByRole('status')).toContainText('Delivery is handled locally through Mailpit');
  await expect.poll(async () => {
    const response = await page.request.get(`${localApi}/v1/ready`);
    return response.status();
  }).toBe(200);

  await page.goto('/profile');
  await page.getByLabel('Confirm current password').fill(password);
  const download = page.waitForEvent('download');
  await page.getByRole('button', { name: 'Download my data' }).click();
  expect((await download).suggestedFilename()).toMatch(/shanaya-account-export-.*\.json/);
  await expectNoHorizontalOverflow(page);
  await page.screenshot({ path: 'test-results/local-product-profile-memory-gate-mobile.png', fullPage: true });

  await deleteSyntheticAccount(page);
  accountMayExist = false;
});
