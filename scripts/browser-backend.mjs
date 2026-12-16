// Test-only process supervisor. Does not start Docker or touch development data.
import { spawn, spawnSync } from 'node:child_process';
import { resolve, join } from 'node:path';
import { mkdtempSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { isIP } from 'node:net';
import { randomBytes } from 'node:crypto';
const root = resolve('apps/api');
const selectedEnvFile = process.env.SHANAYA_ENV_FILE ?? process.env.SHANAYA_TEST_ENV_FILE ?? resolve(root, '.env.test');
const env = { ...process.env, SHANAYA_ENV_FILE: resolve(selectedEnvFile), SHANAYA_PUBLIC_ORIGIN: 'http://localhost:33003', SHANAYA_CORS_ORIGINS: '["http://localhost:33003"]', SHANAYA_SESSION_IDLE_SECONDS: '6', SHANAYA_SESSION_ABSOLUTE_SECONDS: process.env.SHANAYA_BROWSER_ABSOLUTE_SECONDS ?? '300', SHANAYA_RATE_LIMIT_PREFIX: `browser:${Date.now()}` };
const isLoopback = hostname => hostname === 'localhost' || hostname === '::1' ||
  (isIP(hostname) === 4 && hostname.startsWith('127.'));
const mailpitValue = process.env.SHANAYA_MAILPIT_URL;
if (!mailpitValue) throw new Error('Set SHANAYA_MAILPIT_URL to the isolated loopback Mailpit API before browser tests');
let mailpit;
try { mailpit = new URL(mailpitValue); } catch { throw new Error('SHANAYA_MAILPIT_URL must be an absolute loopback URL'); }
if (mailpit.protocol !== 'http:' || !isLoopback(mailpit.hostname) || !mailpit.port) {
  throw new Error('SHANAYA_MAILPIT_URL must use HTTP, an explicit port, and a loopback host');
}
const ai = process.env.SHANAYA_BROWSER_AI;
const memory = process.env.SHANAYA_BROWSER_MEMORY;
if (memory && (memory !== 'synthetic' || ai)) {
  throw new Error('Private-memory browser mode accepts only isolated synthetic manual-memory tests without AI inference.');
}
if (memory === 'synthetic') {
  env.SHANAYA_PRIVATE_MEMORY_ENABLED = 'true';
  env.SHANAYA_PRIVATE_MEMORY_PRIVACY_GATE_APPROVED = 'true';
  env.SHANAYA_PRIVATE_MEMORY_SEMANTIC_ENABLED = 'false';
  env.SHANAYA_MEMORY_ENCRYPTION_KEY = randomBytes(32).toString('base64url').padEnd(44, '=');
}
if (ai) {
  env.SHANAYA_LLM_ENABLED = 'true'; env.SHANAYA_SESSION_IDLE_SECONDS = '120';
  env.SHANAYA_GENERATION_RATE_LIMIT = process.env.SHANAYA_BROWSER_GENERATION_LIMIT ?? '30';
  if (ai === 'mock') {
    const dir = mkdtempSync(join(tmpdir(), 'shanaya-browser-ai-')); const profile = join(dir, 'profile.json');
    writeFileSync(profile, JSON.stringify({ model_key: 'mock-qwen', repository: 'Qwen/Qwen3-14B-GGUF', revision: '530227a7d994db8eca5ab5ced2fb692b614357fd', artifact: 'Qwen3-14B-Q4_K_M.gguf', sha256: '500a8806e85ee9c83f3ae08420295592451379b4f8cf2d0f41c15dffeb6b81f0', license: 'apache-2.0', quantization: 'Q4_K_M', runtime_version: 'browser-mock', non_thinking_verified: true, system_role_verified: true, consecutive_users_verified: true, native_metadata: false, verification_date: '2026-11-13', options: { reasoning_effort: 'none' } }));
    env.SHANAYA_LLM_PROFILE_PATH = profile; env.SHANAYA_LLM_MODEL = 'mock-qwen'; env.SHANAYA_LLM_BASE_URL = 'http://127.0.0.1:12345/v1';
  } else {
    env.SHANAYA_LLM_PROFILE_PATH = process.env.SHANAYA_BROWSER_LLM_PROFILE ?? resolve(root, '.env.llm-profile.json'); env.SHANAYA_LLM_MODEL = 'shanaya-qwen3-14b'; env.SHANAYA_LLM_BASE_URL = 'http://127.0.0.1:1234/v1';
  }
}
const check = spawn('uv', ['run', '--project', root, '--locked', 'python', '-c', 'from shanaya_api.core.settings import load_settings; from ipaddress import ip_address; import re; s=load_settings(); loop=lambda h: h == "localhost" or (lambda a: a.is_loopback)(ip_address(h.strip("[]"))); isolated_name=s.db_name.endswith("_test") or bool(re.fullmatch(r"shanaya_migration_test_[0-9a-f]{32}", s.db_name)); assert s.environment == "test" and isolated_name and s.db_port != 5432 and s.redis_port != 6379, "Refusing non-isolated browser database/cache"; assert loop(s.db_host) and loop(s.redis_host), "Browser DB/cache must be loopback-bound"; assert loop(s.smtp_host) and s.smtp_port != 1025, "Browser SMTP must use isolated loopback Mailpit"'], { env, stdio: 'inherit' });
check.on('exit', code => {
  if (code !== 0) process.exit(code ?? 1);
  const schema = spawnSync('uv', ['run', '--project', root, '--locked', 'alembic', '-c', 'alembic.ini', 'check'],
    { cwd: root, env, encoding: 'utf8' });
  if (schema.error || schema.status !== 0) {
    console.error('Refusing browser tests: the isolated database schema does not match its Alembic revision. Use the fresh isolated browser-test runner or review the test database.');
    process.exit(schema.status ?? 1);
  }
  fetch(new URL('/api/v1/info', mailpit), { signal: AbortSignal.timeout(3000) })
    .then(response => { if (!response.ok) throw new Error(`Mailpit readiness returned HTTP ${response.status}`); return response.json(); })
    .then(() => startChildren())
    .catch(error => { console.error(`Refusing browser tests: isolated Mailpit is unavailable (${error.message})`); process.exit(1); });
});
function startChildren() {
  const children = [
    ...(ai === 'mock' ? [spawn('node', ['scripts/mock-ai-server.mjs'], { env, stdio: 'inherit' })] : []),
    spawn('uv', ['run', '--project', root, '--locked', 'uvicorn', 'shanaya_api.main:create_app', '--factory', '--host', '127.0.0.1', '--port', '38003', '--no-access-log', '--no-proxy-headers'], { env, stdio: 'inherit' }),
    spawn('uv', ['run', '--project', root, '--locked', 'python', '-m', 'shanaya_api.workers'], { env, stdio: 'inherit' }),
  ];
  let stopping = false;
  const stop = code => { if (stopping) return; stopping = true; children.forEach(child => child.kill('SIGTERM')); setTimeout(() => process.exit(code), 500).unref(); };
  process.on('SIGTERM', () => stop(0)); process.on('SIGINT', () => stop(0));
  children.forEach(child => child.on('exit', code => { if (!stopping) stop(code || 1); }));
}
