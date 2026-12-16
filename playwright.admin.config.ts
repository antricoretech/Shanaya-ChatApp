import { defineConfig, devices } from '@playwright/test';
import { readFileSync } from 'node:fs';

const envFile = process.env.SHANAYA_ADMIN_E2E_ENV_FILE;
const mailpit = process.env.SHANAYA_ADMIN_E2E_MAILPIT_URL;
if (!envFile || !mailpit) {
  throw new Error('Set SHANAYA_ADMIN_E2E_ENV_FILE and SHANAYA_ADMIN_E2E_MAILPIT_URL to private local evaluation resources.');
}

const values = new Map<string, string>();
for (const line of readFileSync(envFile, 'utf8').split(/\r?\n/)) {
  const match = line.match(/^([A-Z0-9_]+)=(.*)$/);
  if (match) values.set(match[1], match[2].replace(/^"(.*)"$/, '$1'));
}
if (values.get('SHANAYA_ENVIRONMENT') !== 'test'
  || !values.get('SHANAYA_DB_NAME')?.includes('_test')) {
  throw new Error('Admin browser evaluation requires an isolated *_test database.');
}

const inbox = new URL(mailpit);
if (inbox.protocol !== 'http:' || !inbox.port
  || !(inbox.hostname === 'localhost' || inbox.hostname === '::1' || /^127\./.test(inbox.hostname))) {
  throw new Error('Admin browser evaluation Mailpit must be HTTP on loopback with an explicit port.');
}
process.env.SHANAYA_MAILPIT_URL = mailpit;

export default defineConfig({
  testDir: './tests/browser',
  testMatch: 'admin-panel.spec.ts',
  fullyParallel: false,
  workers: 1,
  timeout: 120000,
  expect: { timeout: 30000 },
  reporter: [['list']],
  use: {
    baseURL: 'http://localhost:33003',
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
  },
  projects: [{ name: 'isolated-admin-chromium', use: { ...devices['Desktop Chrome'] } }],
  webServer: [
    {
      command: 'node scripts/browser-backend.mjs',
      url: 'http://127.0.0.1:38003/v1/ready',
      timeout: 30000,
      reuseExistingServer: false,
      env: {
        SHANAYA_ENV_FILE: envFile,
        SHANAYA_TEST_ENV_FILE: envFile,
        SHANAYA_MAILPIT_URL: mailpit,
      },
    },
    {
      command: 'npm run start -- -p 33003',
      url: 'http://localhost:33003/home',
      timeout: 30000,
      reuseExistingServer: false,
      env: {
        SHANAYA_API_URL: 'http://127.0.0.1:38003',
        SHANAYA_PUBLIC_ORIGIN: 'http://localhost:33003',
        PORT: '33003',
      },
    },
  ],
});
