import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { join } from 'node:path';
import { tmpdir } from 'node:os';
import { spawnSync } from 'node:child_process';
import { loginChatGpt } from '../src/auth/chatgpt-login.js';

const expired = () => new Date(Date.now() - 16 * 60 * 1000);
const provider = () => ({ oauth: { async login() { return { type: 'oauth', clientId: 'issued', scopes: ['chatgpt.tokens.use.direct'] }; } }, store: { async modify() {} } });

for (const kind of ['temporary', 'invalid-json', 'invalid-owner', 'invalid-expiry', 'multiple-owners']) {
  for (const old of [true, false]) test(`${old ? 'expired' : 'fresh'} lock with ${kind} metadata`, async () => {
    const home = fs.mkdtempSync(join(tmpdir(), 'jht-lock-orphan-'));
    const previous = process.env.JHT_HOME; process.env.JHT_HOME = home;
    const lock = join(home, 'state/chatgpt-login.lock');
    fs.mkdirSync(lock, { recursive: true });
    const files = kind === 'temporary' ? { 'owner.json.123.tmp': 'interrupted' }
      : kind === 'invalid-json' ? { 'owner.json': '{broken' }
        : kind === 'invalid-owner' ? { 'owner.json': JSON.stringify({ pid: process.pid }) }
          : kind === 'invalid-expiry' ? { 'owner.json': JSON.stringify({ pid: process.pid, expires: Date.now() + 100 * 365 * 24 * 60 * 60 * 1000 }) }
          : { [`owner-${'a'.repeat(32)}.json`]: '{}', [`owner-${'b'.repeat(32)}.json`]: '{}' };
    for (const [name, data] of Object.entries(files)) fs.writeFileSync(join(lock, name), data);
    if (old) fs.utimesSync(lock, expired(), expired());
    let entered = false;
    try {
      const result = await loginChatGpt({ method: 'browser', check: async () => ({ result: 'ok' }), input: { isTTY: false }, output() {}, load: async () => { entered = true; return provider(); } });
      assert.equal(result.status, old ? 0 : 1, 'only metadata beyond its TTL can be reclaimed');
      assert.equal(entered, old);
      if (old) assert.equal(fs.existsSync(lock), false);
      else for (const [name, data] of Object.entries(files)) assert.equal(fs.readFileSync(join(lock, name), 'utf8'), data);
    } finally { if (previous === undefined) delete process.env.JHT_HOME; else process.env.JHT_HOME = previous; fs.rmSync(home, { recursive: true }); }
  });
}

test('old orphan candidates are removed, while live and recent candidates remain intact', async () => {
  const home = fs.mkdtempSync(join(tmpdir(), 'jht-claim-orphan-'));
  const previous = process.env.JHT_HOME; process.env.JHT_HOME = home;
  const state = join(home, 'state'); fs.mkdirSync(state);
  const dead = spawnSync(process.execPath, ['-e', '']);
  assert.equal(dead.status, 0);
  const make = (name, data, old) => {
    const path = join(state, `chatgpt-login.lock.claim-${name}`);
    fs.mkdirSync(path); fs.writeFileSync(join(path, 'owner.json'), data);
    if (old) fs.utimesSync(path, expired(), expired());
    return path;
  };
  const removed = [
    make('a'.repeat(32), JSON.stringify({ pid: dead.pid, expires: 1 }), true),
    make(`${dead.pid}-${'b'.repeat(32)}`, '{interrupted', true),
    make(`${dead.pid}-${'0'.repeat(32)}`, JSON.stringify({ pid: process.pid, expires: 1 }), true),
  ];
  const kept = [
    make('c'.repeat(32), JSON.stringify({ pid: process.pid, expires: 1 }), true),
    make(`${process.pid}-${'d'.repeat(32)}`, '{interrupted', true),
    make(`${dead.pid}-${'e'.repeat(32)}`, '{}', false),
    make('f'.repeat(32), '{}', false),
  ];
  try {
    const result = await loginChatGpt({ method: 'browser', check: async () => ({ result: 'ok' }), input: { isTTY: false }, output() {}, load: async () => provider() });
    assert.equal(result.status, 0);
    for (const path of removed) assert.equal(fs.existsSync(path), false, 'expired orphan candidate was retained');
    for (const path of kept) assert.equal(fs.existsSync(join(path, 'owner.json')), true, 'a live or recent candidate was touched');
  } finally { if (previous === undefined) delete process.env.JHT_HOME; else process.env.JHT_HOME = previous; fs.rmSync(home, { recursive: true }); }
});
