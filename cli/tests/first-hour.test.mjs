// What a person meets in the first hour: the agents called by the name the screens show, and `jht doctor` while the first questions
// are still open.
import assert from 'node:assert/strict';
import test from 'node:test';
import { spawnSync } from 'node:child_process';
import { chmodSync, mkdirSync, mkdtempSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { AGENTS, parseAgentArg } from '../src/commands/team/agents.js';
import { roleCatalog } from '../../shared/i18n/role-names.js';

test('every name the screens show for an agent, in the seven languages, is taken for that agent', () => {
  const names = roleCatalog();
  for (const { role, multi } of AGENTS) {
    const shown = Object.entries(names[role]);
    assert.equal(shown.length, 7, role);
    for (const [language, name] of shown) {
      assert.deepEqual(parseAgentArg(name), { role, instance: multi ? '1' : null }, `${language}: ${name}`);
      assert.deepEqual(parseAgentArg(name.toUpperCase()), { role, instance: multi ? '1' : null }, `${language}: ${name}`);
    }
  }
  assert.deepEqual(parseAgentArg('writer-2'), { role: 'scrittore', instance: '2' });
  assert.deepEqual(parseAgentArg('kapitany'), { role: 'capitano', instance: null }, 'typed without its accent');
  for (const unknown of ['nobody', 'assist', 'constructor', '']) assert.equal(parseAgentArg(unknown), null, unknown);
});

/** `jht doctor` with only these sessions on. */
function doctor(sessions, { profileReady }) {
  const root = mkdtempSync(join(tmpdir(), 'jht-first-hour-'));
  const [bin, home] = [join(root, 'bin'), join(root, 'home')];
  mkdirSync(bin);
  mkdirSync(join(home, 'profile'), { recursive: true });
  if (profileReady) writeFileSync(join(home, 'profile', 'ready.flag'), '');
  writeFileSync(join(bin, 'tmux'), `#!/bin/sh\n[ "$1" = -V ] && echo 'tmux 3.4'\n[ "$1" = list-sessions ] && printf '%s\\n' ${sessions.join(' ')}\nexit 0\n`);
  chmodSync(join(bin, 'tmux'), 0o755);
  const r = spawnSync(process.execPath, [resolve(import.meta.dirname, '../bin/jht.js'), 'doctor', '--all'], {
    encoding: 'utf8', timeout: 60_000,
    env: { PATH: `${bin}:${dirname(process.execPath)}:/usr/bin:/bin`, HOME: root, JHT_HOME: home, NO_COLOR: '1', LANG: 'en_US.UTF-8' },
  });
  return r.stdout + r.stderr;
}

test('jht doctor does not call for the Captain while the Assistente alone asks the first questions', () => {
  const before = doctor(['ASSISTENTE'], { profileReady: false });
  assert.match(before, /ASSISTENTE/, before);
  assert.doesNotMatch(before, /CAPITANO|jht team start capitano/, before);
  assert.match(doctor(['ASSISTENTE'], { profileReady: true }), /CAPITANO: not found/);
  assert.match(doctor(['CAPITANO'], { profileReady: false }), /ASSISTENTE: not found/);
});
