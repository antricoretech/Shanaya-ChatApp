import { defineConfig } from '@playwright/test';
import base from './playwright.config';

export default defineConfig({ ...base, testMatch: 'private-memory.synthetic.spec.ts', timeout: 180000,
  webServer: [
    { command: 'node scripts/browser-backend.mjs', url: 'http://127.0.0.1:38003/v1/ready', timeout: 30000, reuseExistingServer: false,
      env: { SHANAYA_BROWSER_MEMORY: 'synthetic' } },
    { command: 'npm run start -- -p 33003', url: 'http://localhost:33003/home', timeout: 30000, reuseExistingServer: false,
      env: { SHANAYA_API_URL: 'http://127.0.0.1:38003', SHANAYA_PUBLIC_ORIGIN: 'http://localhost:33003',
        SHANAYA_NEXT_DIST_DIR: process.env.SHANAYA_NEXT_DIST_DIR ?? '.next-local-plans-admin' } },
  ],
});
