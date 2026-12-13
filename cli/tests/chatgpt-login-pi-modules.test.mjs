/** The ChatGPT sign-in finds the modules of Pi wherever its program is inside the package, and says it when it cannot. */
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { loadProvider, loginChatGpt } from '../src/auth/chatgpt-login.js';
import { checkChatGptLogin } from '../src/auth/chatgpt-login-check.js';

const authorize = (state = 'b'.repeat(43)) => 'https://auth.openai.com/api/accounts/authorize?client_id=dynamic_agent_client&agent_name_hint=Pi&ext_agent_host_id=urn%3Auuid%3A00000000-0000-4000-8000-000000000001&response_type=code&redirect_uri=http%3A%2F%2F127.0.0.1%3A1455%2Fauth%2Fcallback&resource=https%3A%2F%2Fapi.openai.com%2Fv1&scope=openid+profile+email+offline_access+resource.invoke+chatgpt.tokens.use.direct&state=' + state + '&code_challenge=' + 'a'.repeat(43) + '&code_challenge_method=S256&nonce=' + 'n'.repeat(43);
const LOGIN = `export const openaiChatGPTOAuth = { async login(i, { getDeviceId }) {
  const resource = 'https://api.openai.com/v1';
  i.notify({ type: 'auth_url', url: '${authorize()}'.replace('00000000-0000-4000-8000-000000000001', getDeviceId()) });
  const clientId = new URL(await i.prompt({ type: 'manual_code' })).searchParams.get('client_id');
  const body = new URLSearchParams({ resource });
  const { access_token, scope } = await (await fetch('https://auth.openai.com/api/accounts/oauth/token', { method: 'POST', body })).json();
  return { type: 'oauth', access: access_token, clientId, scopes: scope.split(' ') };
} };`;
const STORE = `import fs from 'node:fs'; import { dirname } from 'node:path';
export const AuthStorage = { create: (path) => ({ async modify(name, fn) { fs.mkdirSync(dirname(path), { recursive: true }); fs.writeFileSync(path, JSON.stringify({ [name]: fn() })); } }) };`;
const SETTINGS = `export const SettingsManager = { create: () => ({ getOrCreateDeviceId: () => '00000000-0000-4000-8000-000000000002', async flush() {} }) };`;

/** A Pi on the disk: `program` is where its command is inside the package, `nested` puts pi-ai in the node_modules of the package. */
function pi(t, { program = 'dist/bundle/cli.js', nested = false, login = LOGIN } = {}) {
  const top = fs.mkdtempSync(join(tmpdir(), 'jht-pi-'));
  t.after(() => fs.rmSync(top, { recursive: true, force: true }));
  const scope = join(top, 'node_modules', '@earendil-works'), agent = join(scope, 'pi-coding-agent');
  const ai = nested ? join(agent, 'node_modules', '@earendil-works', 'pi-ai') : join(scope, 'pi-ai');
  const write = (path, text) => { fs.mkdirSync(dirname(path), { recursive: true }); fs.writeFileSync(path, text); };
  write(join(top, 'package.json'), '{"name":"jht-pi-harness"}');
  write(join(agent, 'package.json'), '{"name":"@earendil-works/pi-coding-agent","type":"module"}');
  write(join(agent, program), '');
  write(join(agent, 'dist/core/auth-storage.js'), STORE);
  write(join(agent, 'dist/core/settings-manager.js'), SETTINGS);
  write(join(ai, 'package.json'), '{"name":"@earendil-works/pi-ai","type":"module"}');
  if (login !== null) write(join(ai, 'dist/auth/oauth/openai-chatgpt.js'), login);
  const command = join(top, 'node_modules', '.bin', 'pi');
  fs.mkdirSync(dirname(command));
  fs.symlinkSync(join(agent, program), command);
  return command;
}

for (const [name, layout] of Object.entries({
  'the program in dist/bundle, as in the image': {},
  'the program in dist, as before': { program: 'dist/cli.js' },
  'pi-ai inside the package': { nested: true },
})) test(`the sign-in reaches its code and saves with ${name}`, { skip: process.platform === 'win32' }, async (t) => {
  await checkChatGptLogin(pi(t, layout));
});

for (const [name, login] of [['is not there', null], ['has another shape', 'export const other = 1;']]) test(`a module of Pi that ${name} is said, with the next step and a line in the log`, { skip: process.platform === 'win32' }, async (t) => {
  const program = pi(t, { login }), home = fs.mkdtempSync(join(tmpdir(), 'jht-signin-')), old = process.env.JHT_HOME, said = [];
  t.after(() => { if (old === undefined) delete process.env.JHT_HOME; else process.env.JHT_HOME = old; fs.rmSync(home, { recursive: true }); });
  process.env.JHT_HOME = home;
  const { status } = await loginChatGpt({ load: () => loadProvider(program), session: '', input: { isTTY: true }, output: (line) => said.push(line) });
  assert.equal(status, 1);
  assert.equal(said.length, 1);
  for (const part of ['jht upgrade', 'jht login chatgpt', '~/.jht/logs/chatgpt-login.log']) assert.ok(said[0].includes(part), said[0]);
  const log = fs.readFileSync(join(home, 'logs', 'chatgpt-login.log'), 'utf8');
  assert.match(log, /^\S+ Pi did not load: .+\n$/);
  assert.equal(fs.existsSync(join(home, 'state', 'chatgpt-login.lock')), false);
  await assert.rejects(checkChatGptLogin(program));
});
