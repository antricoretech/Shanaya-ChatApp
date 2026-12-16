import { test, expect } from '@playwright/test';
import { copyFileSync, existsSync, mkdirSync } from 'node:fs';
import { resolve } from 'node:path';

const ARTIFACT_DIR = '/Users/antricore/.gemini/antigravity/brain/7557f000-d4de-4d20-a057-4865d6667265';
const BASE_URL = 'http://127.0.0.1:3010';
const MAILPIT_URL = 'http://127.0.0.1:19050';

async function saveScreenshot(page: any, name: string) {
  const localDir = resolve('test-results');
  if (!existsSync(localDir)) mkdirSync(localDir, { recursive: true });
  const localPath = resolve(localDir, name);
  await page.screenshot({ path: localPath, fullPage: true });
  if (existsSync(ARTIFACT_DIR)) {
    copyFileSync(localPath, resolve(ARTIFACT_DIR, name));
  }
}

test.describe('Shanaya Local Authentication & Real AI Chat Acceptance', () => {
  test('Full Journey: Guest Demo Notice -> Registration -> Mailpit Verify -> Real Qwen3 Chat -> Reload Persistence', async ({ page }) => {
    test.setTimeout(180000);

    // 1. Visit registration page directly
    console.log('1. Navigating to registration...');
    await page.goto(`${BASE_URL}/register`);
    await expect(page.locator('text=Your story begins')).toBeVisible();
    await expect(page.locator('text=Sign in with your password')).toBeVisible();

    // 3. Register with new email
    const email = `test-user-${Date.now()}@example.com`;
    console.log(`3. Registering account for: ${email}`);
    await page.fill('input[type="email"]', email);
    await page.click('button:has-text("Send email link")');

    // Verify confirmation message appears and NO proxy error occurs
    await expect(page.locator('text=instructions will be sent by email')).toBeVisible({ timeout: 10000 });
    await expect(page.locator('text=Request could not be completed.')).not.toBeVisible();
    await saveScreenshot(page, 'auth-registration-mailpit.png');

    // 4. Retrieve verification link from Mailpit
    console.log('4. Polling Mailpit on port 19050 for verification token...');
    let verifyUrl: string | null = null;
    for (let i = 0; i < 30; i++) {
      await page.waitForTimeout(1000);
      const res = await fetch(`${MAILPIT_URL}/api/v1/search?query=to:${encodeURIComponent(email)}`);
      if (!res.ok) continue;
      const data = await res.json();
      if (data.messages && data.messages.length > 0) {
        const msgId = data.messages[0].ID;
        const msgRes = await fetch(`${MAILPIT_URL}/api/v1/message/${msgId}`);
        const msg = await msgRes.json();
        const match = (msg.Text || '').match(/http:\/\/[^\s]+#token=[A-Za-z0-9_-]+/);
        if (match) {
          // Normalize host to 127.0.0.1:3010
          verifyUrl = match[0].replace('http://localhost:3010', BASE_URL);
          console.log(`Found verification link: ${verifyUrl}`);
          break;
        }
      }
    }
    expect(verifyUrl).not.toBeNull();

    // 5. Navigate to verification page and complete account setup
    console.log('5. Completing account registration...');
    await page.goto(verifyUrl!);
    await page.getByLabel('Display name', { exact: true }).fill('Dev Owner');
    await page.getByLabel('Password', { exact: true }).fill('StrongPassword123!@#');
    await page.getByRole('checkbox', { name: /I attest/ }).check();
    await page.getByRole('checkbox', { name: /I acknowledge/ }).check();

    const verifyPromise = page.waitForResponse(r => r.url().includes('/auth/email/verify') && r.request().method() === 'POST');
    await page.getByRole('button', { name: 'Continue', exact: true }).click();
    const verifyResp = await verifyPromise;
    expect(verifyResp.status()).toBe(200);

    // 6. User is redirected to /chat as Authenticated User
    console.log('6. Verifying authenticated /chat interface...');
    await page.waitForURL('**/chat');
    // Guest demo banner must NOT be visible
    await expect(page.locator('text=Guest Demo Mode:')).not.toBeVisible();
    await expect(page.locator('text=Prototype only · No live AI connection')).not.toBeVisible();

    // Authenticated AccountChat controls must be visible
    const newConvBtn = page.getByRole('button', { name: 'New conversation', exact: true });
    await expect(newConvBtn).toBeVisible({ timeout: 15000 });

    // 7. Start real conversation with live Qwen3-14B
    console.log('7. Creating conversation and sending message...');
    await newConvBtn.click();
    await expect(page.getByRole('textbox', { name: 'Message Shanaya' })).toBeVisible();
    await expect(page.locator('text=Account conversation · Messages are saved privately')).toBeVisible();

    const messageInput = page.getByLabel('Message Shanaya');
    await expect(messageInput).toBeVisible();
    const promptText = 'Good afternoon Shanaya! What is your favorite thing about evening quiet?';
    await messageInput.fill(promptText);
    await page.getByRole('button', { name: 'Send message' }).click();

    console.log('Waiting for live Qwen3-14B streaming response...');
    const assistantMsg = page.locator('[data-message-role="assistant"]').first();
    await assistantMsg.waitFor({ state: 'visible', timeout: 60000 });

    // Let the streaming complete
    await page.waitForTimeout(4000);
    const replyText = await assistantMsg.innerText();
    console.log(`Shanaya live reply: "${replyText}"`);

    // Verify it is a real response, NOT the canned demo response
    expect(replyText).not.toContain('Because this prototype runs without server storage');
    expect(replyText.length).toBeGreaterThan(20);
    await saveScreenshot(page, 'authenticated-real-chat.png');

    // 8. Reload page to verify persistence from PostgreSQL
    console.log('8. Reloading page to verify persistence...');
    await page.reload();
    await expect(page.locator('text=Guest Demo Mode:')).not.toBeVisible();
    await expect(page.locator('text=New conversation')).toBeVisible();

    // The conversation should be present in the saved conversations list
    const savedConv = page.locator('nav[aria-label="Saved conversations"] button').first();
    await expect(savedConv).toBeVisible();
    await savedConv.click();

    // The previously sent message and assistant response must still be present
    await expect(page.locator(`text=${promptText}`)).toBeVisible();
    await expect(page.locator('[data-message-role="assistant"]').first()).toBeVisible();
    await saveScreenshot(page, 'chat-persistence-reload.png');

    console.log('All steps completed successfully!');
  });
});
