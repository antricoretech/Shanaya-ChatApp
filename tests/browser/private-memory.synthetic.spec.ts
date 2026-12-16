import { expect, test } from '@playwright/test';
import { signup } from './helpers';

const email = () => `synthetic-memory-${crypto.randomUUID()}@example.com`;
const password = 'A browser test password 837!';

test('synthetic manual-memory consent, CRUD, export and withdrawal work without semantic processing', async ({ page, request }) => {
  await signup(page, request, email());
  page.setDefaultTimeout(15000);
  await page.goto('/profile');
  await expect(page.getByRole('heading', { name: 'Private memory' })).toBeVisible();
  await expect(page.getByText(/AI retrieval off/)).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Private semantic search' })).toHaveCount(0);

  const observedResponses: { path: string; status: number; code?: string }[] = [];
  page.on('response', async response => {
    const path = new URL(response.url()).pathname;
    if (path.endsWith('/auth/reauthenticate') || path.endsWith('/private-memory/consent')) {
      const payload = await response.json().catch(() => ({}));
      observedResponses.push({ path, status: response.status(), code: payload?.error?.code });
    }
  });
  await page.getByLabel('Confirm current password to opt in').fill(password);
  await page.getByRole('button', { name: 'Opt in to private memory' }).click();
  await expect.poll(() => observedResponses.some(item => item.path.endsWith('/private-memory/consent'))).toBe(true);
  expect(observedResponses, JSON.stringify(observedResponses)).toEqual([
    expect.objectContaining({ path: expect.stringMatching(/auth\/reauthenticate$/), status: 200 }),
    expect.objectContaining({ path: expect.stringMatching(/private-memory\/consent$/), status: 200 }),
  ]);
  await expect(page.getByRole('status').filter({ hasText: 'Private memory is enabled' })).toBeVisible();
  await expect(page.getByText(/AI retrieval off/)).toBeVisible();

  const originalTitle = 'Synthetic preference for testing';
  const originalContent = 'This fictional account prefers lilac stationery and quiet gardens.';
  const revisedContent = 'This fictional account prefers lilac stationery and quiet botanical gardens.';
  await page.getByLabel('Title', { exact: true }).fill(originalTitle);
  await page.getByLabel('Note', { exact: true }).fill(originalContent);
  await page.getByRole('combobox', { name: 'Category' }).selectOption('preference');
  await page.getByRole('button', { name: 'Save note' }).click();
  const note = page.locator('section[aria-labelledby="private-memory-heading"] article').first();
  await expect(note).toContainText(originalContent);

  await note.getByRole('button', { name: 'Edit' }).click();
  await note.getByRole('textbox', { name: 'Note' }).fill(revisedContent);
  await note.getByRole('button', { name: 'Save changes' }).click();
  await expect(note).toContainText(revisedContent);

  await page.getByLabel('Confirm current password', { exact: true }).fill(password);
  const downloadPromise = page.waitForEvent('download');
  await page.getByRole('button', { name: 'Download my data' }).click();
  const download = await downloadPromise;
  const stream = await download.createReadStream();
  const chunks: Buffer[] = [];
  for await (const chunk of stream!) chunks.push(Buffer.from(chunk));
  const exported = JSON.parse(Buffer.concat(chunks).toString('utf8'));
  expect(exported.private_memories).toContainEqual(expect.objectContaining({
    title: originalTitle,
    content: revisedContent,
    category: 'preference',
  }));

  // Test revocation confirmation modal: first cancel, then confirm
  await page.getByRole('button', { name: 'Turn off and delete all saved notes' }).click();
  const dialog = page.getByRole('dialog');
  await expect(dialog).toBeVisible();
  await expect(dialog.getByText(/Warning: This action permanently deletes your personal data/)).toBeVisible();
  await expect(dialog.getByText(/Disabling private memory immediately and permanently deletes/)).toBeVisible();

  // Test Cancel button does not delete note
  await dialog.getByRole('button', { name: 'Cancel' }).click();
  await expect(dialog).toHaveCount(0);
  await expect(note).toContainText(revisedContent);

  // Test confirmation permanently deletes
  await page.getByRole('button', { name: 'Turn off and delete all saved notes' }).click();
  await expect(dialog).toBeVisible();
  await dialog.getByRole('button', { name: 'Permanently delete memories and turn off' }).click();
  await expect(dialog).toHaveCount(0);
  await expect(page.getByRole('status').filter({ hasText: 'turned off and all saved notes were permanently deleted' })).toBeVisible();
  await expect(page.getByText(originalTitle)).toHaveCount(0);
  const status = await page.evaluate(async () => (await (await fetch('/api/v1/private-memory/status')).json()));
  expect(status).toMatchObject({
    available: true,
    consented: false,
    retrieval_active: false,
    stored_count: 0,
    semantic_consented: false,
  });

  await page.setViewportSize({ width: 390, height: 844 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
});
