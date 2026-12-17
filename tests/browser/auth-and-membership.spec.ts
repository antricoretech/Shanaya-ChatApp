import { expect, test } from '@playwright/test';

test.describe('Direct registration, sign-in, and membership comparison', () => {
  test('renders direct Name + Email + Password registration and password toggle on /register', async ({ page }) => {
    await page.goto('/register');
    await expect(page.getByLabel('Your Name')).toBeVisible();
    await expect(page.getByLabel('Email (User ID)')).toBeVisible();
    const pwd = page.getByLabel('Password');
    await expect(pwd).toHaveAttribute('type', 'password');
    await page.getByRole('button', { name: 'Show password' }).click();
    await expect(pwd).toHaveAttribute('type', 'text');
    await expect(page.getByRole('button', { name: 'Create Account' })).toBeVisible();
  });

  test('renders sign-in form with inline Forgot password link on /sign-in', async ({ page }) => {
    await page.goto('/sign-in');
    await expect(page.getByLabel('Email (User ID)')).toBeVisible();
    await expect(page.getByLabel('Password')).toBeVisible();
    await expect(page.getByRole('link', { name: 'Forgot password?' })).toBeVisible();
  });

  test('renders plan comparison table on /membership and exposes /llms.txt', async ({ page, request }) => {
    await page.goto('/membership');
    await expect(page.getByText('Compare plans at a glance')).toBeVisible();
    const llms = await request.get('/llms.txt');
    expect(llms.status()).toBe(200);
    expect(await llms.text()).toContain('Shanaya Mehra');
  });
});
