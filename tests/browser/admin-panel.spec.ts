import { test, expect } from '@playwright/test';
import { createHmac } from 'node:crypto';
import { copyFileSync, existsSync, mkdirSync } from 'node:fs';
import { resolve } from 'node:path';

const ARTIFACT_DIR = '/Users/antricore/.gemini/antigravity/brain/7557f000-d4de-4d20-a057-4865d6667265';
const TOTP_SECRET = 'JBSWY3DPEHPK3PXP'; // Known test secret provisioned by runner

function computeTotp(secret: string, timestampSeconds = Math.floor(Date.now() / 1000)): string {
  const base32Chars = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ234567';
  let bits = '';
  for (const c of secret.toUpperCase().replace(/=/g, '')) {
    const val = base32Chars.indexOf(c);
    if (val === -1) continue;
    bits += val.toString(2).padStart(5, '0');
  }
  const bytes: number[] = [];
  for (let i = 0; i + 8 <= bits.length; i += 8) {
    bytes.push(parseInt(bits.substring(i, i + 8), 2));
  }
  const key = Buffer.from(bytes);
  const timeStep = Math.floor(timestampSeconds / 30);
  const timeBuf = Buffer.alloc(8);
  timeBuf.writeBigInt64BE(BigInt(timeStep), 0);

  const hmac = createHmac('sha1', key).update(timeBuf).digest();
  const offset = hmac[hmac.length - 1] & 0x0f;
  const binary =
    ((hmac[offset] & 0x7f) << 24) |
    ((hmac[offset + 1] & 0xff) << 16) |
    ((hmac[offset + 2] & 0xff) << 8) |
    (hmac[offset + 3] & 0xff);
  return (binary % 1000000).toString().padStart(6, '0');
}

async function saveScreenshot(page: any, name: string) {
  const localPath = resolve('test-results', name);
  if (!existsSync('test-results')) mkdirSync('test-results', { recursive: true });
  await page.screenshot({ path: localPath, fullPage: true });
  if (existsSync(ARTIFACT_DIR)) {
    copyFileSync(localPath, resolve(ARTIFACT_DIR, name));
  }
}

test.describe('Shanaya Admin Panel V1 Browser Verification', () => {
  test('Complete Admin V1 Navigation, MFA, and Management Workflow', async ({ page }) => {
    // 1. Visit Login Page
    await page.goto('/admin/login');
    await expect(page).toHaveTitle(/Operator Login/i);
    await expect(page.locator('text=Operator Console V1')).toBeVisible();

    // 2. Submit initial credentials
    await page.fill('input[type="email"]', 'superadmin@shanaya.local');
    await page.fill('input[type="password"]', 'AdminSecure123!@#');
    await page.click('button:has-text("Continue to MFA")');

    // 3. Verify MFA challenge screen is displayed
    await expect(page.locator('text=Step 2: Enter the 6-digit TOTP code')).toBeVisible();
    await saveScreenshot(page, 'admin-v1-login.png');

    // 4. Enter RFC 6238 TOTP code and submit
    const totpCode = computeTotp(TOTP_SECRET);
    await page.fill('input[placeholder="123456 or ABCD-EFGH"]', totpCode);
    await page.click('button:has-text("Verify & Enter Console")');

    // 5. Verify redirection to Admin Dashboard
    await page.waitForURL('**/admin');
    await expect(page.locator('text=Operator Console V1')).toBeVisible();
    await expect(page.locator('text=super admin')).toBeVisible();
    await expect(page.locator('h1:has-text("System Telemetry & Controls")')).toBeVisible();

    // Verify KPI Cards
    await expect(page.locator('text=Registered Users')).toBeVisible();
    await expect(page.locator('text=Moments Media')).toBeVisible();
    await expect(page.locator('text=Discover Releases')).toBeVisible();
    await expect(page.locator('text=Knowledge Library')).toBeVisible();

    // Verify Service Probes
    await expect(page.locator('text=FastAPI Application')).toBeVisible();
    await expect(page.locator('text=PostgreSQL 17')).toBeVisible();

    await saveScreenshot(page, 'admin-v1-dashboard.png');

    // 6. User Management Module
    await page.click('a:has-text("Users")');
    await page.waitForURL('**/admin/users');
    await expect(page.locator('h1:has-text("Consumer User Directory")')).toBeVisible();
    await expect(page.locator('text=Zero-Knowledge Privacy Enforcement')).toBeVisible();
    await expect(page.locator('input[placeholder*="Search by email"]')).toBeVisible();

    await saveScreenshot(page, 'admin-v1-users.png');

    // 7. Membership Module
    await page.click('a:has-text("Membership")');
    await page.waitForURL('**/admin/membership');
    await expect(page.locator('h1:has-text("Membership & Entitlements")')).toBeVisible();
    await expect(page.locator('span.font-serif:has-text("Free")')).toBeVisible();
    await expect(page.locator('span.font-serif:has-text("Premium")').first()).toBeVisible();
    await expect(page.locator('span.font-serif:has-text("Premium Plus")')).toBeVisible();

    // 8. Moments Media Catalog
    await page.click('a:has-text("Moments")');
    await page.waitForURL('**/admin/moments');
    await expect(page.locator('h1:has-text("Moments Media Catalog")')).toBeVisible();
    await expect(page.locator('button:has-text("Add Media Asset")')).toBeVisible();

    // 9. Discover Release Schedule
    await page.click('a:has-text("Discover")');
    await page.waitForURL('**/admin/discover');
    await expect(page.locator('h1:has-text("Discover Release Schedule")')).toBeVisible();

    // 10. Knowledge Library Governance (all 40 items)
    await page.click('a:has-text("Knowledge")');
    await page.waitForURL('**/admin/knowledge');
    await expect(page.locator('h1:has-text("Knowledge Library Governance")')).toBeVisible();
    await expect(page.locator('text=Audit 40 offline knowledge items')).toBeVisible();

    // Verify pilot-01 item is in the table
    await expect(page.locator('text=Active Attunement')).toBeVisible();
    // Click on pilot-01 to inspect review details
    await page.click('tr:has-text("Active Attunement") button:has-text("Inspect")');
    await expect(page.locator('text=Source Content Excerpt')).toBeVisible();
    await expect(page.locator('text=Approval Status')).toBeVisible();

    await saveScreenshot(page, 'admin-v1-knowledge.png');
    await page.click('button:has-text("Close")');

    // 11. Background Jobs
    await page.click('a:has-text("Jobs")');
    await page.waitForURL('**/admin/jobs');
    await expect(page.locator('h1:has-text("Background Jobs & Notification Outbox")')).toBeVisible();

    // 12. Service Health
    await page.click('a:has-text("Health")');
    await page.waitForURL('**/admin/health');
    await expect(page.locator('h1:has-text("System Infrastructure Health")')).toBeVisible();

    // 13. Audit Log
    await page.click('a:has-text("Audit Log")');
    await page.waitForURL('**/admin/audit');
    await expect(page.locator('h1:has-text("Administrative Audit Trail")')).toBeVisible();
    await expect(page.locator('td:has-text("login_success")').first()).toBeVisible();

    // 14. Sign Out
    await page.click('button:has-text("Sign Out")');
    await page.waitForURL('**/admin/login');
    await expect(page.locator('text=Operator Console V1')).toBeVisible();
  });
});
