import { defineConfig, devices } from '@playwright/test';
import { homedir } from 'node:os';
import { join, resolve } from 'node:path';
import { lstatSync, readFileSync } from 'node:fs';

const stateDir = process.env.SHANAYA_LOCAL_STATE_DIR
  ? resolve(process.env.SHANAYA_LOCAL_STATE_DIR.replace(/^~/, homedir()))
  : join(homedir(), 'Library', 'Application Support', 'Shanaya', 'local-product');
const envPath = join(stateDir, '.env');

let envStat;
let contents: string;
try {
  envStat = lstatSync(envPath);
  contents = readFileSync(envPath, 'utf8');
} catch {
  throw new Error('Local product browser acceptance requires the private local-product .env file.');
}
if (!envStat.isFile() || envStat.isSymbolicLink() || (envStat.mode & 0o777) !== 0o600
  || (typeof process.getuid === 'function' && envStat.uid !== process.getuid())) {
  throw new Error('Refusing local product browser acceptance: the local environment file must be a current-user-owned regular file with mode 0600.');
}

const values = new Map<string, string>();
for (const line of contents.split(/\r?\n/)) {
  const match = line.match(/^([A-Z0-9_]+)=(.*)$/);
  if (match) values.set(match[1], match[2].replace(/^"(.*)"$/, '$1').replace(/^'(.*)'$/, '$1'));
}
const required = new Map([
  ['SHANAYA_ENVIRONMENT', 'development'],
  ['SHANAYA_DB_NAME', 'shanaya_local_product'],
  ['SHANAYA_DB_HOST', '127.0.0.1'],
  ['SHANAYA_REDIS_HOST', '127.0.0.1'],
  ['SHANAYA_SMTP_HOST', '127.0.0.1'],
  ['SHANAYA_BILLING_SIMULATOR_ENABLED', 'true'],
  ['SHANAYA_KNOWLEDGE_RAG_ENABLED', 'false'],
]);
for (const [key, expected] of required) {
  if (values.get(key) !== expected) {
    throw new Error(`Refusing local product browser acceptance: ${key} must identify the guarded local-product services.`);
  }
}
for (const key of ['SHANAYA_PRIVATE_MEMORY_ENABLED', 'SHANAYA_PRIVATE_MEMORY_PRIVACY_GATE_APPROVED', 'SHANAYA_PRIVATE_MEMORY_SEMANTIC_ENABLED']) {
  if (values.get(key) !== undefined && values.get(key) !== 'false') {
    throw new Error(`Refusing local product browser acceptance while ${key} is enabled.`);
  }
}
if (!/^http:\/\/localhost:\d+$/.test(values.get('SHANAYA_PUBLIC_ORIGIN') ?? '')) {
  throw new Error('Refusing local product browser acceptance: the application origin must use loopback HTTP.');
}
const webOrigin = new URL(values.get('SHANAYA_PUBLIC_ORIGIN')!);
const port = (key: string): number => {
  const parsed = Number(values.get(key));
  if (!Number.isInteger(parsed) || parsed < 1 || parsed > 65535) {
    throw new Error(`Refusing local product browser acceptance: ${key} is not a valid local port.`);
  }
  return parsed;
};
const apiPort = port('SHANAYA_LOCAL_API_PORT');
const webPort = port('SHANAYA_LOCAL_WEB_PORT');
const mailpitPort = port('SHANAYA_MAILPIT_UI_PORT');
port('SHANAYA_REDIS_PORT');
port('SHANAYA_SMTP_PORT');
if (webOrigin.hostname !== 'localhost' || webOrigin.port !== String(webPort)) {
  throw new Error('Refusing local product browser acceptance: the app origin and local web port do not match.');
}

process.env.SHANAYA_LOCAL_API_URL = `http://127.0.0.1:${apiPort}`;
process.env.SHANAYA_MAILPIT_URL = `http://127.0.0.1:${mailpitPort}`;

export default defineConfig({
  testDir: './tests/browser',
  testMatch: 'local-product.acceptance.spec.ts',
  fullyParallel: false,
  workers: 1,
  timeout: 300_000,
  expect: { timeout: 20_000 },
  reporter: [['list']],
  use: {
    baseURL: webOrigin.origin,
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
  },
  projects: [{ name: 'local-product-chromium', use: { ...devices['Desktop Chrome'] } }],
});
