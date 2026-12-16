import { test, expect } from '@playwright/test';
import { copyFileSync, existsSync, mkdirSync } from 'node:fs';
import { resolve } from 'node:path';

const ARTIFACT_DIR = '/Users/antricore/.gemini/antigravity/brain/7557f000-d4de-4d20-a057-4865d6667265';

test.describe('Live AI Model Chat Verification', () => {
  test('Opens /chat, auto-connects to live account, and receives real Qwen3 streaming response', async ({ page }) => {
    // 1. Visit /chat as a fresh user without existing session cookies
    await page.goto('http://127.0.0.1:3010/chat');

    // 2. It must automatically connect or render AccountChat (NEVER the dummy prototype)
    // Wait for AccountChat header to appear
    await expect(page.getByRole('textbox', { name: 'Message Shanaya' })).toBeVisible({ timeout: 25000 });
    await expect(page.locator('text=Account conversation · Messages are saved privately.')).toBeVisible({ timeout: 25000 });

    // Verify dummy prototype text is ABSENT
    await expect(page.locator('text=Prototype only · No live AI connection')).not.toBeVisible();
    await expect(page.locator('text=Private demo conversation · responses are simulated')).not.toBeVisible();

    // 3. Create a conversation or select the active one
    const newConvBtn = page.getByRole('button', { name: 'New conversation', exact: true });
    if (await newConvBtn.isVisible()) {
      await newConvBtn.click();
    }

    // 4. Send a unique real message
    const messageInput = page.getByPlaceholder(/Message Shanaya/i);
    await expect(messageInput).toBeVisible({ timeout: 10000 });
    await messageInput.fill('Good evening Shanaya! Can you share a romantic thought about the ocean at dusk?');
    await page.locator('button[aria-label="Send message"]').click();

    // 5. Verify the real AI model generates and streams a non-dummy response
    console.log('Waiting for live Qwen3-14B response...');
    // A real AI assistant message bubble must appear
    const assistantMessage = page.locator('div[data-message-role="assistant"]').last();
    await expect(assistantMessage).toBeVisible({ timeout: 45000 });

    const replyText = await assistantMessage.textContent();
    console.log(`Live Qwen3-14B Reply: ${replyText}`);

    // Verify it is NOT the dummy canned string
    expect(replyText).not.toContain('I love that direction. Tell me a little more');
    expect(replyText).not.toContain('Imagine a rooftop under a violet sky');
    expect(replyText!.length).toBeGreaterThan(20);

    // Save proof screenshot
    if (!existsSync('test-results')) mkdirSync('test-results', { recursive: true });
    const localPath = resolve('test-results', 'actual-model-connected-chat.png');
    await page.screenshot({ path: localPath, fullPage: true });
    if (existsSync(ARTIFACT_DIR)) {
      copyFileSync(localPath, resolve(ARTIFACT_DIR, 'actual-model-connected-chat.png'));
    }
  });
});
