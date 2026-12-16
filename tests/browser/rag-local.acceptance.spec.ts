import { test, expect } from '@playwright/test';
import { signup } from './helpers';

const email = () => `isolated-rag-eval-${crypto.randomUUID()}@example.com`;

test('isolated synthetic RAG account receives a cited answer from local approved model', async ({ page, request }) => {
  await signup(page, request, email());
  await page.getByRole('button', { name: 'New conversation', exact: true }).click();
  await page.getByLabel('Message Shanaya', { exact: true }).fill(
    'According to the fictional reference, where is the Garden Token hidden, and what happens when its maker asks for it? Answer briefly and cite the source.',
  );
  await page.getByRole('button', { name: 'Send message', exact: true }).click();
  await expect(page.getByText('Generating and checking the complete response…')).toBeVisible();
  const answer = page.locator('[data-message-role="assistant"]');
  await expect(answer).toHaveCount(1, { timeout: 145000 });
  const text = await answer.innerText();
  expect(text).toMatch(/blue garden bench/i);
  expect(text).toMatch(/returned to (?:its )?(?:maker|them)/i);
  expect(text).toContain('[K1]');
  expect(text).not.toMatch(/<think>|<\|im_|reasoning_content/);

  await page.reload();
  await page.getByRole('navigation', { name: 'Saved conversations' }).getByRole('button').first().click();
  await expect(page.locator('[data-message-role="assistant"]')).toHaveText(text);
  await page.screenshot({ path: 'test-results/local-rag-evaluation.png', fullPage: true });
});
