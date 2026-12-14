// `jht setup` done again: after a sign-in that did not come, with another key, from a key to the subscription, from a provider to
// another one, or only to change a value. What the person had keeps working, and the team is started (or started again) when what
// was saved asks for it. Every key and every answer of the provider is synthetic.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { chmodSync, existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const cli = fileURLToPath(new URL('..', import.meta.url));
const KEY = ['synthetic', 'key', '0123456789', 'abcdef'].join('-'); // built, so that no scanner reads it as a key
const OTHER = ['synthetic', 'key', 'fedcba', '9876543210'].join('-');
const FIRST_START = '.team-halted.flag';

function sandbox() {
  const root = mkdtempSync(join(tmpdir(), 'jht-setup-again-'));
  const box = { root, home: join(root, '.jht'), deps: join(root, 'deps'), calls: join(root, 'calls.log'), fake: join(root, 'fake-jht.js') };
  mkdirSync(join(box.deps, 'keys'), { recursive: true, mode: 0o700 });
  mkdirSync(box.home, { recursive: true });
  // the rest of jht: it writes down what it is asked, and like the real one `team start` takes the stop off
  writeFileSync(box.fake, `const fs = require('node:fs'); const args = process.argv.slice(2).join(' ');
fs.appendFileSync(${JSON.stringify(box.calls)}, args + '\\n');
if (args === 'team start') fs.rmSync(${JSON.stringify(join(box.home, FIRST_START))}, { force: true });
`);
  // the agents that are on: one name per line of the file `sessions`
  mkdirSync(join(root, 'bin'));
  writeFileSync(join(root, 'bin', 'tmux'), `#!/bin/sh\ncat '${join(root, 'sessions')}' 2>/dev/null\n`);
  chmodSync(join(root, 'bin', 'tmux'), 0o755);
  // the ChatGPT sign-in: FAKE_LOGIN=ok leaves the file Pi leaves, anything else ends without one
  const login = `import fs from 'node:fs'; import { join } from 'node:path';
export async function loginChatGpt() {
  fs.appendFileSync(${JSON.stringify(box.calls)}, 'chatgpt-login\\n');
  if (process.env.FAKE_LOGIN !== 'ok') return { status: 1 };
  const dir = join(process.env.JHT_HOME, '.pi', 'agent');
  fs.mkdirSync(dir, { recursive: true });
  fs.writeFileSync(join(dir, 'auth.json'), JSON.stringify({ openai: { type: 'oauth', access: 'synthetic' } }));
  return { status: 0 };
}`;
  const hooks = `import { registerHooks } from 'node:module';
registerHooks({ load(url, context, next) { return url.endsWith('/auth/chatgpt-login.js')
  ? { format: 'module', shortCircuit: true, source: ${JSON.stringify(login)} } : next(url, context); } });
`;
  box.driver = join(root, 'driver.mjs');
  writeFileSync(box.driver, `${hooks}
// a person at a terminal: the setup asks whether to try the sign-in again
if (process.env.AT_TERMINAL) { process.stdin.isTTY = true; process.stdout.isTTY = true; }
globalThis.fetch = async () => ({ status: 200, ok: true, text: async () => '' });
const { runSetupWizard } = await import(${JSON.stringify(join(cli, 'wizard/setup.js'))});
const say = (kind, data) => console.log('EV ' + JSON.stringify({ kind, ...data }));
const prefer = JSON.parse(process.env.PREFER);
const prompter = {
  intro: async () => {}, outro: async (message) => say('outro', { message }), note: async (message, title) => say('note', { message, title }),
  select: async (p) => p.options.find((o) => prefer.includes(o.value))?.value ?? p.initialValue ?? p.options[0].value,
  multiselect: async () => [], text: async () => '', password: async () => process.env.TYPED_KEY ?? '',
  confirm: async (p) => { say('confirm', { message: p.message }); return process.env.AT_TERMINAL ? false : p.initialValue ?? true; }, progress: () => ({ update() {}, stop() {} }),
};
say('result', { ok: await runSetupWizard(prompter) });
`);
  box.loginDriver = join(root, 'login.mjs');
  writeFileSync(box.loginDriver, `${hooks}
const { Command } = await import(${JSON.stringify(join(cli, 'node_modules/commander/esm.mjs'))});
const { registerLoginCommand } = await import(${JSON.stringify(join(cli, 'src/commands/login.js'))});
const program = new Command(); registerLoginCommand(program);
await program.parseAsync(['node', 'jht', 'login', 'chatgpt']);
`);
  return box;
}

const keyPath = (box, provider) => join(box.deps, 'keys', `${provider}.key`);
const configPath = (box) => join(box.home, 'jht.config.json');
const config = (box) => JSON.parse(readFileSync(configPath(box), 'utf8'));

/** A team already set up: `access` is a key (in the key store) or the subscription. */
function savedTeam(box, provider, access, extra = {}) {
  if (access === 'api_key') writeFileSync(keyPath(box, provider), `${KEY}\n`, { mode: 0o600 });
  const entry = { name: provider, auth_method: access, model: 'synthetic-model',
    ...(access === 'api_key' ? { api_key_ref: { type: 'ref', source: 'file', path: keyPath(box, provider) } } : {}) };
  writeFileSync(configPath(box), JSON.stringify({ version: 4, active_provider: provider, harness: 'pi', providers: { [provider]: entry }, channels: {}, ...extra }));
}

function run(driver, box, env) {
  writeFileSync(box.calls, '');
  const r = spawnSync(process.execPath, [driver], {
    env: { PATH: `${join(box.root, 'bin')}:${dirname(process.execPath)}:/usr/bin:/bin`, HOME: box.root, JHT_HOME: box.home, JHT_DEPS_PREFIX: box.deps, JHT_NODE_ENTRY: box.fake,
      LANG: 'en_US.UTF-8', NO_COLOR: '1', ...env },
    encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'], timeout: 60_000,
  });
  const events = r.stdout.split('\n').filter((l) => l.startsWith('EV ')).map((l) => JSON.parse(l.slice(3)));
  const calls = readFileSync(box.calls, 'utf8').trim().split('\n').filter(Boolean);
  return { r, calls, asked: events.filter((e) => e.kind === 'confirm').map((e) => e.message), ok: events.find((e) => e.kind === 'result')?.ok, outro: events.filter((e) => e.kind === 'outro').map((e) => e.message).join('\n') };
}
const setup = (box, prefer, env = {}) => run(box.driver, box, { PREFER: JSON.stringify(prefer), ...env });
const teamCalls = (calls) => calls.filter((c) => c.startsWith('team '));
const RESTART = ['team stop --all', 'team stop assistente', 'team start'];

test('keeping the values of a team that has an API key asks for no ChatGPT sign-in', () => {
  const box = sandbox();
  savedTeam(box, 'openai', 'api_key');
  const before = readFileSync(configPath(box), 'utf8');
  const { r, calls, ok, outro } = setup(box, ['keep']);
  assert.equal(ok, true, r.stderr);
  assert.equal(calls.includes('chatgpt-login'), false);
  assert.match(outro, /Configuration kept/);
  assert.equal(readFileSync(configPath(box), 'utf8'), before);
});

test('a first setup whose sign-in did not come starts the team when it is done again and kept', () => {
  const box = sandbox();
  writeFileSync(join(box.home, FIRST_START), 'initial-setup\n');
  const first = setup(box, ['openai', 'subscription']);
  assert.equal(first.ok, false);
  assert.deepEqual(teamCalls(first.calls), []);
  assert.equal(config(box).providers.openai.auth_method, 'subscription', 'what was chosen stays, to be taken up again');

  const again = setup(box, ['keep'], { FAKE_LOGIN: 'ok' });
  assert.equal(again.ok, true, again.r.stderr);
  assert.deepEqual(teamCalls(again.calls), ['team start']);
  assert.match(again.outro, /jht team chat assistente/);

  // a team that has started once is left as it is by a setup that keeps the values
  const later = setup(box, ['keep']);
  assert.equal(later.ok, true);
  assert.deepEqual(teamCalls(later.calls), []);
  assert.match(later.outro, /Configuration kept/);
});

test('a team the person stopped is not started by a setup that keeps the values', () => {
  const box = sandbox();
  savedTeam(box, 'claude', 'api_key');
  writeFileSync(join(box.home, FIRST_START), '');
  assert.deepEqual(teamCalls(setup(box, ['keep']).calls), []);
});

test('jht login chatgpt ends with the command that starts the team, whenever the team is not running', () => {
  const box = sandbox();
  const flag = join(box.home, FIRST_START);
  const says = (env = { FAKE_LOGIN: 'ok' }) => /jht team start/.test(run(box.loginDriver, box, env).r.stdout);
  savedTeam(box, 'openai', 'subscription');
  writeFileSync(flag, 'initial-setup\n');
  assert.equal(says(), true, 'a first sign-in that works, after a setup that stopped at it');
  assert.equal(says({}), false, 'not after a sign-in that failed');
  writeFileSync(join(box.home, '.setup-open.flag'), '');
  assert.equal(says(), true, 'the mark of a setup closed half-way does not silence it');
  writeFileSync(join(box.root, 'sessions'), 'JHT-ASSISTENTE\n');
  assert.equal(says(), true, 'the Assistente alone, before the first start, is not the team');
  rmSync(flag);
  assert.equal(says(), false, 'a team that runs needs nothing');
  writeFileSync(join(box.root, 'sessions'), '');
  assert.equal(says(), true, 'no flag, and nobody is on');
});

test('from the key to the subscription of the same provider, the running agents are stopped and start on the new access', () => {
  const box = sandbox();
  savedTeam(box, 'openai', 'api_key');
  const { r, calls, ok } = setup(box, ['modify', 'openai', 'subscription'], { FAKE_LOGIN: 'ok' });
  assert.equal(ok, true, r.stderr);
  assert.equal(config(box).providers.openai.auth_method, 'subscription');
  assert.deepEqual(teamCalls(calls), RESTART);
});

test('a new key of the same provider restarts the agents that hold the old one; the same key does not', () => {
  for (const [typed, expected] of [[OTHER, RESTART], [KEY, ['team start']]]) {
    const box = sandbox();
    savedTeam(box, 'claude', 'api_key');
    const { r, calls, ok } = setup(box, ['modify', 'claude', 'new', 'replace', 'change'], { TYPED_KEY: typed });
    assert.equal(ok, true, r.stderr);
    assert.equal(readFileSync(keyPath(box, 'claude'), 'utf8'), `${typed}\n`);
    assert.deepEqual(teamCalls(calls), expected);
  }
});

test('a move to ChatGPT whose sign-in does not come leaves the configuration that worked, and says so', () => {
  const box = sandbox();
  savedTeam(box, 'claude', 'api_key', { applications: { auto_apply: { enabled: true } } });
  const before = readFileSync(configPath(box), 'utf8');
  const { calls, ok, outro } = setup(box, ['modify', 'openai', 'subscription']);
  assert.equal(ok, false);
  assert.ok(calls.includes('chatgpt-login'));
  assert.equal(readFileSync(configPath(box), 'utf8'), before);
  assert.equal(readFileSync(keyPath(box, 'claude'), 'utf8'), `${KEY}\n`);
  assert.deepEqual(teamCalls(calls), [], 'the team that runs is left alone');
  assert.match(outro, /previous configuration is back/);
});

test('updating the values keeps what the setup does not ask about', () => {
  const extra = {
    channels: { telegram: { bots: { assistente: { chat_id: '1' } } } },
    applications: { auto_apply: { enabled: true, max_per_day: 3 } },
    no_quota_cap: { usd: 7, pace: true, tokens_per_hour: 400000 },
    team: { role_models: { scout: { model: 'synthetic-light' } }, synthetic_setting: 'kept' },
  };
  const box = sandbox();
  savedTeam(box, 'claude', 'api_key', extra);
  const same = setup(box, ['modify', 'claude', 'new', 'replace', 'change'], { TYPED_KEY: OTHER });
  assert.equal(same.ok, true, same.r.stderr);
  let after = config(box);
  assert.deepEqual(after.channels, extra.channels);
  assert.deepEqual(after.applications, extra.applications);
  assert.deepEqual(after.team.role_models, extra.team.role_models);
  assert.equal(after.team.synthetic_setting, 'kept');
  assert.equal(after.no_quota_cap.tokens_per_hour, 400000);

  // another provider: the models of the roles are names of the old one, and go; the rest stays
  const moved = setup(box, ['modify', 'openai', 'api_key'], { TYPED_KEY: KEY });
  assert.equal(moved.ok, true, moved.r.stderr);
  after = config(box);
  assert.equal(after.active_provider, 'openai');
  assert.equal(after.team.role_models, undefined);
  assert.equal(after.team.synthetic_setting, 'kept');
  assert.deepEqual(after.applications, extra.applications);
  assert.ok(existsSync(keyPath(box, 'claude')));
});

test('a sign-in left with «no» to trying again puts the configuration of before back', () => {
  const box = sandbox();
  savedTeam(box, 'claude', 'api_key');
  const before = readFileSync(configPath(box), 'utf8');
  const { r, calls, ok, asked, outro } = setup(box, ['modify', 'openai', 'subscription'], { AT_TERMINAL: '1' });
  assert.equal(ok, false, r.stderr);
  assert.ok(asked.some((message) => /ChatGPT sign-in did not finish\. Try again/.test(message)), asked.join('\n'));
  assert.equal(calls.filter((c) => c === 'chatgpt-login').length, 1);
  assert.equal(readFileSync(configPath(box), 'utf8'), before);
  assert.match(outro, /Sign-in not completed: your previous configuration is back/);
  assert.deepEqual(teamCalls(calls), []);
});

test('a limit a day that is paced keeps its pace beside the limit of tokens per hour', () => {
  const box = sandbox();
  const script = `const { assembleAndSaveConfig } = await import(${JSON.stringify(join(cli, 'wizard/setup-steps.js'))});
const save = (extra) => assembleAndSaveConfig({}, { providerChoice: 'claude', authMethod: 'api_key', apiKey: { type: 'ref', source: 'file', path: ${JSON.stringify(keyPath(box, 'claude'))} },
  model: 'm', harness: 'pi', baseProviders: {}, ...extra });
const previous = { active_provider: 'claude', no_quota_cap: { usd: 3, tokens_per_hour: 400000 } };
const caps = [];
for (const extra of [{ dailyUsd: 7, dailyPace: true, previous }, { dailyUsd: 7, dailyPace: true }, { previous }]) caps.push((await save(extra)).no_quota_cap);
console.log('CAPS ' + JSON.stringify(caps));`;
  const file = join(box.root, 'save.mjs');
  writeFileSync(file, script);
  const { r } = run(file, box, {});
  assert.deepEqual(JSON.parse(r.stdout.split('CAPS ')[1]), [
    { usd: 7, pace: true, tokens_per_hour: 400000 }, { usd: 7, pace: true }, { tokens_per_hour: 400000 },
  ], r.stderr);
});
