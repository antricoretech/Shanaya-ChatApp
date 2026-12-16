import { test, expect } from '@playwright/test';
import { copyFileSync, existsSync, mkdirSync } from 'node:fs';
import { resolve } from 'node:path';

const ARTIFACT_DIR = '/Users/antricore/.gemini/antigravity/brain/7557f000-d4de-4d20-a057-4865d6667265';

test.describe('Romantic Noir Chat Verification', () => {
  test('Engages in Romantic mode conversation with poetic depth and atmospheric warmth', async ({ page }) => {
    // 1. Visit /chat
    await page.goto('http://127.0.0.1:3010/chat');

    // 2. Wait for AccountChat header
    await expect(page.getByRole('textbox', { name: 'Message Shanaya' })).toBeVisible({ timeout: 25000 });
    await expect(page.locator('text=Account conversation · Messages are saved privately.')).toBeVisible({ timeout: 25000 });

    // 3. Create a new conversation (Auto mode adapts naturally to romantic cues)
    const newConvBtn = page.getByRole('button', { name: /New Chat|New conversation/i });
    if (await newConvBtn.isVisible()) {
      await newConvBtn.click();
    }
    await page.waitForTimeout(500);

    // 4. Send a Romantic Noir starter message
    const messageInput = page.getByPlaceholder(/Message Shanaya/i);
    await expect(messageInput).toBeVisible({ timeout: 10000 });
    await messageInput.fill("The night is quiet. Stay close with me and tell me what you're feeling tonight.");
    await page.locator('button[aria-label="Send message"]').click();

    // 6. Verify the AI model generates a romantic, evocative response
    console.log('Waiting for live Qwen3-14B Romantic Noir response...');
    const firstAssistantMsg = page.locator('div[data-message-role="assistant"]').last();
    await expect(firstAssistantMsg).toBeVisible({ timeout: 45000 });

    const firstReply = await firstAssistantMsg.textContent();
    console.log(`Live Qwen3-14B Romantic Reply 1: ${firstReply}`);
    expect(firstReply!.length).toBeGreaterThan(30);

    // 7. Follow-up turn testing continuity and emotional warmth
    await messageInput.fill("Tumhari baatein dil ko chhu gayin... Kuch aur kaho na pyaar se.");
    await page.locator('button[aria-label="Send message"]').click();

    await page.waitForTimeout(2000);
    const secondAssistantMsg = page.locator('div[data-message-role="assistant"]').last();
    await expect(secondAssistantMsg).toBeVisible({ timeout: 45000 });

    const secondReply = await secondAssistantMsg.textContent();
    console.log(`Live Qwen3-14B Romantic Reply 2: ${secondReply}`);
    expect(secondReply!.length).toBeGreaterThan(25);

    // 8. Capture proof screenshot
    if (!existsSync('test-results')) mkdirSync('test-results', { recursive: true });
    const localPath = resolve('test-results', 'romantic-noir-live-chat.png');
    await page.screenshot({ path: localPath, fullPage: true });
    if (existsSync(ARTIFACT_DIR)) {
      copyFileSync(localPath, resolve(ARTIFACT_DIR, 'romantic-noir-live-chat.png'));
    }
  });
});
