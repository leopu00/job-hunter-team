import assert from 'node:assert/strict';
import test from 'node:test';
import { spawnSync } from 'node:child_process';
import { mkdtempSync, writeFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

for (const tty of [true, false]) for (const key of [null, 'resume', 'label']) {
  test(`ASCII presentation preserves config get data, TTY=${tty}, key=${key}`, () => {
    const home = mkdtempSync(join(tmpdir(), 'jht-terminal-data-'));
    try {
      const resume = join(home, 'CV—2026-📅.pdf');
      writeFileSync(resume, 'synthetic resume');
      const config = { resume, label: 'Caffè ✓ — ♾️' };
      writeFileSync(join(home, 'jht.config.json'), JSON.stringify(config));
      const result = spawnSync(process.execPath, ['--input-type=module', '-e', `
        Object.defineProperty(process.stdout, 'isTTY', { value: ${tty} });
        process.argv = [process.execPath, 'jht', 'config', 'get', ...${JSON.stringify(key ? [key] : [])}];
        await import('./bin/jht.js');
      `], {
        cwd: new URL('../', import.meta.url), encoding: 'utf8', timeout: 15000,
        env: { ...process.env, JHT_HOME: home, JHT_USER_DIR: home,
          HOME: home, JHT_UNICODE: '0', JHT_TERMINAL_PLATFORM: 'win32', NO_COLOR: '1' },
      });
      assert.equal(result.status, 0, result.stderr);
      assert.deepEqual(key ? result.stdout.trim() : JSON.parse(result.stdout), key ? config[key] : config);
    } finally { rmSync(home, { recursive: true, force: true }); }
  });
}

test('forced ASCII help works across non-TTY container transport', () => {
  const result = spawnSync(process.execPath, ['bin/jht.js', '--help'], {
    cwd: new URL('../', import.meta.url), encoding: 'utf8', timeout: 15000,
    env: { ...process.env, JHT_LANG: 'en', JHT_UNICODE: '0', NO_COLOR: '1' },
  });
  assert.equal(result.status, 0, result.stderr);
  assert.match(result.stdout, /Job Hunter Team - CLI/);
  assert.doesNotMatch(result.stdout, /—/u);
});
