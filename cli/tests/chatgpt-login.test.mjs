import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { readFirstCall, copyCommand, loginUrl, loginChatGpt, readLoginRequest, acceptRedirect, startRelay } from '../src/auth/chatgpt-login.js';

const STATE = 'b'.repeat(43);
const authorize = (state = STATE) => 'https://auth.openai.com/api/accounts/authorize?client_id=dynamic_agent_client&agent_name_hint=Pi&ext_agent_host_id=urn%3Auuid%3A00000000-0000-4000-8000-000000000001&response_type=code&redirect_uri=http%3A%2F%2F127.0.0.1%3A1455%2Fauth%2Fcallback&resource=https%3A%2F%2Fapi.openai.com%2Fv1&scope=openid+profile+email+offline_access+resource.invoke+chatgpt.tokens.use.direct&state=' + state + '&code_challenge=' + 'a'.repeat(43) + '&code_challenge_method=S256&nonce=' + 'n'.repeat(43);
const back = (state = STATE, rest = 'code=synthetic&client_id=issued') => `http://127.0.0.1:1455/auth/callback?${rest}&state=${state}`;
const granted = { type: 'oauth', access: 'synthetic-access', refresh: 'synthetic-refresh', clientId: 'issued', scopes: ['openid', 'chatgpt.tokens.use.direct'] };
const check = async () => ({ result: 'ok' });

test('only the official HTTPS login domain can reach a host browser', () => {
  assert.equal(loginUrl(authorize()), authorize());
  for (const changed of ['https://auth.openai.com/codex/device', authorize().replace('agent_name_hint=Pi', 'agent_name_hint=Other'), authorize().replace('client_id=dynamic', 'client_id=other'), authorize().replace('127.0.0.1%3A1455', 'evil.invalid%3A1455'), authorize().replace('api.openai.com', 'evil.invalid'), authorize().replace('+chatgpt.tokens.use.direct', ''), authorize() + '&extra=value', authorize() + '\n']) assert.throws(() => loginUrl(changed));
  for (const url of ['http://auth.openai.com/', 'https://auth.openai.com.evil.invalid/', 'https://auth.openai.com@evil.invalid/', 'file:///tmp/page', 'https://auth.openai.com:444/', 'https://auth.openai.com/\nfoo', 'https://auth.openai.com\\@evil.invalid/']) assert.throws(() => loginUrl(url));
});

test('browser login receives a real relay callback and saves only through the provider store', async () => {
  const home = fs.mkdtempSync(join(tmpdir(), 'jht-signin-'));
  const old = process.env.JHT_HOME; process.env.JHT_HOME = home;
  const session = 'a'.repeat(32), state = STATE;
  const callbackFile = join(home, 'relay.json');
  const relay = await startRelay({ host: '127.0.0.1', port: 0, path: callbackFile, expectedState: state });
  const output = []; let saved;
  try {
    const result = await loginChatGpt({ session, check, method: 'browser', input: { isTTY: false }, output: (s) => output.push(s), load: async () => ({
      oauth: { async login(interaction) {
        interaction.notify({ type: 'auth_url', url: authorize(state) });
        assert.equal(fs.statSync(join(home, 'state/login-request.json')).mode & 0o777, 0o600);
        assert.equal(readLoginRequest(session).session, session);
        const requestFile = join(home, 'state/login-request.json');
        const request = fs.readFileSync(requestFile, 'utf8');
        for (const expires of [Date.now() - 1000, 'invalid', null, Date.now() + 30 * 60 * 1000]) {
          fs.writeFileSync(requestFile, JSON.stringify({ ...JSON.parse(request), expires }));
          assert.throws(() => readLoginRequest(session));
        }
        fs.writeFileSync(requestFile, request);
        assert.throws(() => readLoginRequest('b'.repeat(32)));
        assert.throws(() => acceptRedirect(session, back('wrong')));
        assert.throws(() => acceptRedirect(session, back().replace('127.0.0.1', 'localhost')));
        assert.throws(() => acceptRedirect(session, back().replace('http://127.0.0.1:1455', 'https://evil.invalid')));
        const port = relay.address().port;
        assert.equal((await fetch(`http://127.0.0.1:${port}/wrong?code=x&state=${state}`)).status, 400);
        assert.equal((await fetch(`http://127.0.0.1:${port}/auth/callback?code=wrong&state=other`)).status, 400);
        assert.equal((await fetch(`http://127.0.0.1:${port}/auth/callback?code=synthetic&client_id=issued&state=${state}`)).status, 200);
        assert.equal((await fetch(`http://127.0.0.1:${port}/auth/callback?code=overwritten&state=${state}`)).status, 409);
        acceptRedirect(session, JSON.parse(fs.readFileSync(callbackFile)).url);
        const url = await interaction.prompt({ type: 'manual_code' });
        assert.equal(new URL(url).searchParams.get('state'), state);
        assert.equal(fs.existsSync(join(home, `state/login-response-${session}.json`)), false, 'the code is off the disk as soon as it is read');
        return granted;
      } }, store: { modify: async (name, fn) => { saved = [name, fn()]; } },
    }) });
    assert.equal(result.status, 0); assert.equal(saved[0], 'openai');
    assert.equal(output.join('\n').includes('synthetic-access'), false);
    assert.equal(fs.existsSync(join(home, 'state/login-request.json')), false);
    assert.equal(fs.existsSync(join(home, 'state/chatgpt-login.lock')), false);
  } finally { relay.closeAllConnections(); await new Promise((r) => relay.close(r)); if (old === undefined) delete process.env.JHT_HOME; else process.env.JHT_HOME = old; fs.rmSync(home, { recursive: true }); }
});

for (const fail of ['error', 'cancel']) test(`${fail} leaves no request or pending sign-in and never saves credentials`, async () => {
  const home = fs.mkdtempSync(join(tmpdir(), 'jht-signin-'));
  const old = process.env.JHT_HOME; process.env.JHT_HOME = home;
  try {
    let saved = false;
    const result = await loginChatGpt({ session: 'c'.repeat(32), method: 'browser', input: { isTTY: false }, output() {}, load: async () => ({
      oauth: { async login(interaction) {
        interaction.notify({ type: 'auth_url', url: authorize() });
        if (fail === 'error') throw new Error('synthetic provider error');
        process.emit('SIGINT');
        interaction.signal.throwIfAborted();
      } }, store: { modify() { saved = true; } },
    }) });
    assert.equal(result.status, fail === 'cancel' ? 130 : 1);
    assert.equal(saved, false);
    assert.deepEqual(fs.readdirSync(join(home, 'state')), []);
  } finally { if (old === undefined) delete process.env.JHT_HOME; else process.env.JHT_HOME = old; fs.rmSync(home, { recursive: true }); }
});

/** A sign-in in a terminal, with what is pasted in it; `login` stands for Pi. */
async function inTerminal(t, { pasted = [back()], login, saved = {}, ...options } = {}) {
  const home = fs.mkdtempSync(join(tmpdir(), 'jht-signin-')), old = process.env.JHT_HOME, said = [];
  t.after(() => { if (old === undefined) delete process.env.JHT_HOME; else process.env.JHT_HOME = old; fs.rmSync(home, { recursive: true }); });
  process.env.JHT_HOME = home;
  let links = 0;
  const result = await loginChatGpt({ input: { isTTY: true }, output: (line) => said.push(line), question: async () => pasted.shift(), check, method: 'paste',
    load: async () => ({ deviceId: async () => 'device', oauth: { async login(i, o) {
      links++; assert.equal(o.getDeviceId(), 'device');
      i.notify({ type: 'auth_url', url: authorize() });
      const address = await i.prompt({ type: 'manual_code' });
      return login ? login(links, address) : granted;
    } }, store: { async modify(name, fn) { saved[name] = fn(saved[name]); }, async delete(name) { delete saved[name]; } } }), ...options });
  return { ...result, said, saved, links, home, text: said.join('\n') };
}
const en = JSON.parse(fs.readFileSync(new URL('../../shared/locales/en.json', import.meta.url)));
const says = (key) => en[`chatgpt_login.${key}`];

test('on a server the steps come first, then the link; the pasted address is never shown and never written', async (t) => {
  let wrote = '';
  const real = fs.writeFileSync;
  t.mock.method(fs, 'writeFileSync', (target, data, ...rest) => { wrote += String(data); return real(target, data, ...rest); });
  const { status, said, text } = await inTerminal(t, { method: 'tunnel', session: 'd'.repeat(32) });
  assert.equal(status, 0);
  assert.deepEqual([said[0], said[1]], [says('tunnel'), authorize()]);
  assert.equal(said.includes(says('paste_steps')), false, 'who forwards the port is not told to paste');
  for (const key of ['received', 'checking', 'success']) assert.ok(said.includes(says(key)), key);
  assert.equal(text.includes('code=synthetic'), false);
  assert.equal(wrote.includes('code=synthetic'), false);
});

test('the sign-in speaks the language of who launches it, over the one saved in the profile', async (t) => {
  const it = JSON.parse(fs.readFileSync(new URL('../../shared/locales/it.json', import.meta.url)));
  process.env.JHT_COMMAND_LANG = 'it';
  t.after(() => { delete process.env.JHT_COMMAND_LANG; });
  const load = async () => {
    fs.writeFileSync(join(process.env.JHT_HOME, 'i18n-prefs.json'), '{"locale":"de"}');
    throw new Error('synthetic');
  };
  assert.ok((await inTerminal(t, { load })).said.includes(it['chatgpt_login.failed']));
  process.env.JHT_COMMAND_LANG = 'xx';
  const de = JSON.parse(fs.readFileSync(new URL('../../shared/locales/de.json', import.meta.url)));
  assert.ok((await inTerminal(t, { load })).said.includes(de['chatgpt_login.failed']));
});

test('an address in pieces, of another link or cut says what to do again, in the same sign-in', async (t) => {
  const { status, said, links } = await inTerminal(t, { pasted: ['mistyped', back('c'.repeat(43)), back().slice(0, -5), back(STATE, 'code=synthetic'), back().replace('&', '\n&')] });
  assert.equal(status, 0); assert.equal(links, 1);
  assert.deepEqual(said.filter((s) => [says('invalid_redirect'), says('other_redirect')].includes(s)),
    ['invalid_redirect', 'other_redirect', 'invalid_redirect', 'invalid_redirect'].map(says));
});

test('an expired code gives another link, three at most, and any other refusal ends the sign-in', async (t) => {
  const expired = () => { throw new Error('OpenAI OAuth token request failed (400): synthetic'); };
  const again = await inTerminal(t, { pasted: [back(), back()], login: (n) => (n === 1 ? expired() : granted) });
  assert.deepEqual([again.status, again.links], [0, 2]); assert.ok(again.said.includes(says('code_expired')));
  const never = await inTerminal(t, { pasted: [back(), back(), back()], login: expired });
  assert.deepEqual([never.status, never.links, never.saved], [1, 3, {}]); assert.equal(never.text.includes('synthetic'), false);
  const other = await inTerminal(t, { login: () => { throw new Error('ChatGPT authorization failed: access_denied'); } });
  assert.deepEqual([other.status, other.links], [1, 1]);
});

test('the older sign-in is never saved as openai', async (t) => {
  const { status, saved } = await inTerminal(t, { login: () => ({ type: 'oauth', access: 'a', refresh: 'r', accountId: 'legacy' }) });
  assert.deepEqual([status, saved], [1, {}]);
});

test('«complete» only when OpenAI took the first call; otherwise its answer is shown', async (t) => {
  const refusal = 'OpenAI API error (401): You have insufficient permissions. Missing scopes: api.responses.write. ' + 'x'.repeat(60);
  const refused = await inTerminal(t, { check: async () => ({ result: readFirstCall(1, refusal), detail: refusal }) });
  assert.deepEqual([refused.status, refused.saved], [1, {}]);
  assert.ok(refused.text.includes('Missing scopes: api.responses.write')); assert.equal(refused.text.includes('x'.repeat(60)), false);
  assert.equal(refused.said.includes(says('success')), false);
  assert.match(fs.readFileSync(join(refused.home, 'logs/chatgpt-login.log'), 'utf8'), /first call after the sign-in: refused: .*Missing scopes/);
  const kept = await inTerminal(t, { saved: { openai: granted }, login: () => ({ ...granted, access: 'new' }), check: async () => ({ result: 'refused', detail: '401' }) });
  assert.equal(kept.saved.openai, granted, 'a sign-in that worked is put back');
  const offline = await inTerminal(t, { check: async () => ({ result: readFirstCall(1, 'fetch failed'), detail: 'fetch failed' }) });
  assert.deepEqual([offline.status, offline.saved.openai], [1, granted]); assert.ok(offline.text.includes('fetch failed'));
  const limited = await inTerminal(t, { check: async () => ({ result: readFirstCall(1, '429 usage limit reached') }) });
  assert.equal(limited.status, 0); assert.ok(limited.said.includes(says('limited')));
  assert.equal(readFirstCall(0, ''), 'ok');
});

const key = { type: 'api_key', key: 'synthetic-key' };
const earlier = { ...granted, access: 'synthetic-earlier' };
const codex = { type: 'oauth', access: 'synthetic-codex', refresh: 'synthetic' };
const interrupted = async ({ signal }) => { process.emit('SIGINT'); assert.equal(signal.aborted, true); return { result: 'unknown', detail: 'aborted' }; };

for (const [was, before, after] of [['an API key', key, key], ['an earlier sign-in', earlier, earlier], ['the older sign-in', codex, undefined], ['nothing', undefined, undefined]]) {
  test(`Ctrl-C during the last check keeps no new sign-in; before there was: ${was}`, async (t) => {
    const { status, said, saved, home } = await inTerminal(t, { saved: before ? { openai: before } : {}, check: interrupted });
    assert.equal(status, 130);
    assert.deepEqual(saved.openai, after);
    assert.equal(said.at(-1), says('cancelled'));
    assert.equal(fs.existsSync(join(home, 'logs', 'chatgpt-login.log')), false, 'a cancelled check is not a problem to look into');
  });
}

test('a check that gives no answer puts back the access there was, and says so; with none before, the sign-in stays', async (t) => {
  const down = async () => ({ result: 'unknown', detail: 'network down' });
  const crashed = async () => { throw new Error('synthetic'); };
  for (const before of [key, earlier]) {
    const back = await inTerminal(t, { saved: { openai: before }, check: down });
    assert.equal(back.status, 1);
    assert.deepEqual(back.saved.openai, before);
    assert.equal(back.said.at(-1), says('unchecked_put_back').replace('%s', 'network down'));
    assert.deepEqual((await inTerminal(t, { saved: { openai: before }, check: crashed })).saved.openai, before);
  }
  const first = await inTerminal(t, { check: down });
  assert.deepEqual(first.saved.openai, granted);
  assert.equal(first.said.at(-1), says('unchecked').replace('%s', 'network down'));
});

for (const way of ['relay', 'pasted']) test(`once the address is taken (${way}) the same one, handed over again, leaves no file with the code`, async (t) => {
  const session = 'e'.repeat(32);
  const file = () => join(process.env.JHT_HOME, 'state', `login-response-${session}.json`);
  const { status } = await inTerminal(t, { session, method: 'browser', ...(way === 'relay' ? { input: { isTTY: false } } : {}),
    load: async () => ({ oauth: { async login(i) {
      i.notify({ type: 'auth_url', url: authorize() });
      if (way === 'relay') acceptRedirect(session, back());
      await i.prompt({ type: 'manual_code' });
      // the wrapper reads the relay every second and hands the same address over until the sign-in ends
      assert.throws(() => acceptRedirect(session, back()));
      assert.equal(fs.existsSync(file()), false);
      return granted;
    } }, store: { async modify(_name, fn) { fn(); } } }) });
  assert.equal(status, 0);
});

test('an address handed over while the sign-in takes one is removed by who wrote it', async (t) => {
  const session = 'f'.repeat(32);
  let left;
  await inTerminal(t, { session, load: async () => ({ oauth: { async login(i) {
    i.notify({ type: 'auth_url', url: authorize() });
    const state = join(process.env.JHT_HOME, 'state'), request = join(state, 'login-request.json'), real = fs.renameSync;
    // the request goes away between the reading and the writing of the other process
    const mock = t.mock.method(fs, 'renameSync', (from, to) => { real(from, to); if (to.includes('login-response-')) fs.unlinkSync(request); });
    assert.throws(() => acceptRedirect(session, back()));
    mock.mock.restore();
    left = fs.readdirSync(state).filter((name) => name.startsWith('login-response-'));
    throw new Error('synthetic');
  } }, store: {} }) });
  assert.deepEqual(left, []);
});

test('with no terminal and no browser the sign-in says so and opens nothing', async (t) => {
  const { status, said, links } = await inTerminal(t, { input: { isTTY: false } });
  assert.deepEqual([status, said, links], [1, [says('needs_terminal')], 0]);
});

for (const stale of [true, false]) test(`a ${stale ? 'stale' : 'live'} lock is ${stale ? 'recovered' : 'preserved'}`, async () => {
  const home = fs.mkdtempSync(join(tmpdir(), 'jht-signin-'));
  const old = process.env.JHT_HOME; process.env.JHT_HOME = home;
  const lock = join(home, 'state/chatgpt-login.lock');
  fs.mkdirSync(lock, { recursive: true });
  const owner = JSON.stringify({ token: 'previous', pid: process.pid, expires: Date.now() + (stale ? -1000 : 60000) });
  fs.writeFileSync(join(lock, 'owner.json'), owner);
  let loaded = false;
  try {
    const result = await loginChatGpt({ input: { isTTY: true }, check, output() {}, load: async () => {
      loaded = true;
      return { oauth: { async login() { return granted; } }, store: { async modify() {} } };
    } });
    assert.equal(result.status, stale ? 0 : 1); assert.equal(loaded, stale);
    if (stale) assert.equal(fs.existsSync(lock), false);
    else assert.equal(fs.readFileSync(join(lock, 'owner.json'), 'utf8'), owner);
  } finally { if (old === undefined) delete process.env.JHT_HOME; else process.env.JHT_HOME = old; fs.rmSync(home, { recursive: true }); }
});

test('the login uses the saved Italian choice for instructions, copy, errors and outcome', async () => {
  const home = fs.mkdtempSync(join(tmpdir(), 'jht-signin-it-'));
  const old = process.env.JHT_HOME, oldLang = process.env.JHT_LANG;
  process.env.JHT_HOME = home; process.env.JHT_LANG = 'en';
  fs.writeFileSync(join(home, 'i18n-prefs.json'), JSON.stringify({ locale: 'it' }));
  const output = []; let questions = 0;
  try {
    const result = await loginChatGpt({ input: { isTTY: true }, output: (line) => output.push(line), method: 'browser', check,
      question: async () => ++questions === 1 ? 'wrong' : back(),
      load: async () => ({ oauth: { async login(i) {
        i.notify({ type: 'auth_url', url: authorize() });
        await i.prompt({ type: 'manual_code' }); return granted;
      } }, store: { async modify() {} } }),
    });
    assert.equal(result.status, 0);
    assert.equal(output.filter((s) => s === 'Accedi a ChatGPT nel browser per usare l’abbonamento.').length, 1);
    assert.ok(output.some((s) => s.startsWith('Copia il link: ')));
    assert.ok(output.some((s) => s.startsWith('Questo non è l\'indirizzo intero.')));
    assert.ok(output.includes('Accesso a ChatGPT completato.'));
    const relay = await startRelay({ host: '127.0.0.1', port: 0, path: join(home, 'callback.json'), expectedState: STATE });
    try {
      const response = await fetch(`http://127.0.0.1:${relay.address().port}/auth/callback?code=synthetic&state=${STATE}`);
      assert.match(response.headers.get('content-type'), /charset=utf-8/);
      assert.equal(await response.text(), 'Torna a Job Hunter Team per completare l’accesso.');
    } finally { relay.closeAllConnections(); await new Promise((resolve) => relay.close(resolve)); }
    for (const cancelled of [false, true]) {
      const messages = [];
      await loginChatGpt({ output: (s) => messages.push(s), load: async () => {
        if (cancelled) process.emit('SIGINT');
        throw new Error('provider detail must not be shown');
      } });
      assert.deepEqual(messages, [cancelled ? 'Accesso a ChatGPT annullato. Riprova con jht login chatgpt.' : 'Accesso a ChatGPT non riuscito. Riprova con jht login chatgpt.']);
    }
  } finally {
    if (old === undefined) delete process.env.JHT_HOME; else process.env.JHT_HOME = old;
    if (oldLang === undefined) delete process.env.JHT_LANG; else process.env.JHT_LANG = oldLang;
    fs.rmSync(home, { recursive: true });
  }
});

test('all seven catalogs contain every login message', () => {
  const read = (lang) => JSON.parse(fs.readFileSync(new URL(`../../shared/locales/${lang}.json`, import.meta.url)));
  const english = read('en');
  const keys = Object.keys(english).filter((key) => key.startsWith('chatgpt_login.') || key.startsWith('wrapper.chatgpt_login.'));
  for (const lang of ['en', 'it', 'hu', 'es', 'de', 'fr', 'pt']) {
    const catalog = read(lang);
    for (const key of keys) assert.ok(typeof catalog[key] === 'string' && catalog[key].length > 0, `${lang}: ${key}`);
  }
});

test('the copy command is one the host has: a Linux tool on Linux, none when there is none, PowerShell only where no host named one', async () => {
  const url = authorize();
  assert.equal(copyCommand(url, 'pbcopy'), `printf '%s' '${url}' | pbcopy`);
  assert.equal(copyCommand(url, 'wl-copy'), `printf '%s' '${url}' | wl-copy`);
  assert.equal(copyCommand(url, 'xclip'), `printf '%s' '${url}' | xclip -selection clipboard`);
  assert.equal(copyCommand(url, 'xsel'), `printf '%s' '${url}' | xsel --clipboard --input`);
  assert.equal(copyCommand("a'b", 'xclip'), `printf '%s' 'a'\\''b' | xclip -selection clipboard`);
  assert.equal(copyCommand(url, 'none'), '');
  for (const tool of [undefined, 'clipboard', 'constructor']) assert.equal(copyCommand(url, tool), `Set-Clipboard -Value '${url}'`);

  const home = fs.mkdtempSync(join(tmpdir(), 'jht-signin-copy-'));
  const old = process.env.JHT_HOME, oldTool = process.env.JHT_LOGIN_CLIPBOARD;
  process.env.JHT_HOME = home;
  try {
    for (const [tool, expected] of [['none', null], ['xclip', '| xclip -selection clipboard']]) {
      process.env.JHT_LOGIN_CLIPBOARD = tool;
      const output = [];
      await loginChatGpt({ input: { isTTY: true }, output: (line) => output.push(line), method: 'browser',
        question: async () => back(), check,
        load: async () => ({ oauth: { async login(i) { i.notify({ type: 'auth_url', url }); await i.prompt({ type: 'manual_code' }); return granted; } },
          store: { async modify() {} } }) });
      assert.ok(output.includes(url));
      assert.equal(output.some((line) => line.includes('Set-Clipboard')), false);
      assert.equal(output.some((line) => line.includes('| xclip')), expected !== null);
    }
  } finally {
    if (old === undefined) delete process.env.JHT_HOME; else process.env.JHT_HOME = old;
    if (oldTool === undefined) delete process.env.JHT_LOGIN_CLIPBOARD; else process.env.JHT_LOGIN_CLIPBOARD = oldTool;
    fs.rmSync(home, { recursive: true });
  }
});
