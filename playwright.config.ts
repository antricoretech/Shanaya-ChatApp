import { defineConfig, devices } from '@playwright/test';
export default defineConfig({
  testDir: './tests/browser', testMatch: 'accounts.spec.ts', fullyParallel: false, workers: 1, timeout: 60000,
  expect: { timeout: 15000 }, reporter: [['list']],
  use: { baseURL: 'http://localhost:33003', trace: 'off', screenshot: 'off' },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
  webServer: [
    { command: 'node scripts/browser-backend.mjs', url: 'http://127.0.0.1:38003/v1/ready', timeout: 30000, reuseExistingServer: false },
    { command: 'npm run start -- -p 33003', url: 'http://localhost:33003/home', timeout: 30000, reuseExistingServer: false,
      env: { SHANAYA_API_URL: 'http://127.0.0.1:38003', SHANAYA_PUBLIC_ORIGIN: 'http://localhost:33003' } },
  ],
});
