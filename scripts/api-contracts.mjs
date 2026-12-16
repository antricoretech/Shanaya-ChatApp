import { spawnSync } from 'node:child_process';
import { mkdtempSync, readFileSync, mkdirSync, copyFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const temporary = mkdtempSync(join(tmpdir(), 'shanaya-contract-'));
const check = process.argv.includes('--check');
const files = [
  ['openapi.json', 'contracts/openapi.json'],
  ['transport.d.ts', 'lib/api/generated/transport.d.ts'],
];

function run(command, args) {
  const result = spawnSync(command, args, { cwd: root, stdio: 'inherit' });
  if (result.error) throw new Error(`Cannot execute ${command}; install the locked development dependencies.`);
  if (result.status !== 0) throw new Error(`${command} failed (${result.status}).`);
}

try {
  run('uv', ['run', '--project', 'apps/api', '--locked', 'python', 'apps/api/scripts/export_openapi.py', join(temporary, 'openapi.json')]);
  run(resolve(root, 'node_modules/.bin/openapi-typescript'), [join(temporary, 'openapi.json'), '-o', join(temporary, 'transport.d.ts')]);
  for (const [source, target] of files) {
    const destination = join(root, target);
    if (check) {
      if (readFileSync(destination, 'utf8') !== readFileSync(join(temporary, source), 'utf8')) {
        throw new Error(`API contract drift: run npm run api:generate and review ${target}.`);
      }
    } else {
      mkdirSync(dirname(destination), { recursive: true });
      copyFileSync(join(temporary, source), destination);
    }
  }
  console.log(check ? 'API contracts are current.' : 'API contracts generated.');
} finally {
  // Only this process's newly created temporary directory is removed.
  rmSync(temporary, { recursive: true });
}
