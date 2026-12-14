/** ChatGPT sign-in without the provider's terminal UI. No tokens cross the host bridge. */
import fs from 'node:fs';
import { join, dirname, basename } from 'node:path';
import { pathToFileURL } from 'node:url';
import { createServer } from 'node:http';
import { randomBytes } from 'node:crypto';
import { spawn } from 'node:child_process';
import { createInterface } from 'node:readline';
import { Writable } from 'node:stream';
import { setTimeout as sleep } from 'node:timers/promises';
import { t, tf, currentLang } from '../../wizard/i18n.js';
import { PI_IMAGE_BIN } from '../../../shared/runtime/agent-harness.js';

const TTL = 15 * 60 * 1000;
const CALLBACK = 'http://127.0.0.1:1455/auth/callback';
// What lets the agents call api.openai.com with this sign-in. The older sign-in of Pi (chatgpt.com) has no such permission: saved under
// the same name it is accepted, and then every call is refused with a 401.
const DIRECT_SCOPE = 'chatgpt.tokens.use.direct';
// The state and this address can be seen by another user of the same computer, in the arguments of the commands that carry them. That user
// cannot take the access, which also needs the verifier that never leaves Pi; opening the link first, they could sign JHT in with an account
// of theirs. It is a limit of every sign-in that comes back to 127.0.0.1.
// The address the «openai» sign-in of pi-ai 1.5.0 opens: no other endpoint, permission or return address can reach the browser of the host.
export const AUTHORIZE_PATTERN = /^https:\/\/auth\.openai\.com\/api\/accounts\/authorize\?client_id=dynamic_agent_client&agent_name_hint=Pi&ext_agent_host_id=urn%3Auuid%3A[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}&response_type=code&redirect_uri=http%3A%2F%2F127\.0\.0\.1%3A1455%2Fauth%2Fcallback&resource=https%3A%2F%2Fapi\.openai\.com%2Fv1&scope=openid\+profile\+email\+offline_access\+resource\.invoke\+chatgpt\.tokens\.use\.direct&state=[A-Za-z0-9_-]{43}&code_challenge=[A-Za-z0-9_-]{43}&code_challenge_method=S256&nonce=[A-Za-z0-9_-]{43}$/;
export function loginUrl(input) {
  if (typeof input !== 'string' || /[\s\\]/.test(input) || !AUTHORIZE_PATTERN.test(input)) throw new Error('Invalid login URL');
  return input;
}
function sessionId(value) {
  if (!/^[a-f0-9]{32}$/.test(value || '')) throw new Error('Invalid login session');
  return value;
}
const stateDir = () => join(process.env.JHT_HOME || '/jht_home', 'state');
const requestPath = () => join(stateDir(), 'login-request.json');
const responsePath = (id) => join(stateDir(), `login-response-${sessionId(id)}.json`);
const modePath = (id) => join(stateDir(), `login-mode-${sessionId(id)}.json`);
const cancelPath = (id) => join(stateDir(), `login-cancel-${sessionId(id)}`);
function privateWrite(path, value) {
  fs.mkdirSync(dirname(path), { recursive: true, mode: 0o700 });
  const temp = `${path}.${process.pid}.tmp`;
  const fd = fs.openSync(temp, 'wx', 0o600);
  try {
    try { fs.writeFileSync(fd, JSON.stringify(value)); } finally { fs.closeSync(fd); }
    fs.renameSync(temp, path);
  } finally { try { fs.unlinkSync(temp); } catch { } }
}
function readSmall(path) {
  const info = fs.lstatSync(path);
  if (!info.isFile() || info.size > 16384) throw new Error('Invalid login file');
  return JSON.parse(fs.readFileSync(path, 'utf8'));
}
export function readLoginRequest(id) {
  const request = readSmall(requestPath());
  if (request.session !== sessionId(id) || typeof request.expires !== 'number' || !Number.isFinite(request.expires) || request.expires <= Date.now() || request.expires > Date.now() + TTL) throw new Error('Expired login request');
  if (request.phase !== 'probe') request.url = loginUrl(request.url);
  return request;
}
export function acceptRedirect(id, input) {
  const request = readLoginRequest(id);
  const url = validateRedirect(request.url, input);
  privateWrite(responsePath(id), { url: url.href });
  // The sign-in takes its request away when it has an address, and then the response: one written in between goes with who wrote it.
  try { if (readLoginRequest(id).url !== request.url) throw new Error('Expired login request'); }
  catch (error) { fs.rmSync(responsePath(id), { force: true }); throw error; }
}
/** The address the browser ended on, when it is the return of THIS sign-in. Otherwise an error whose `reason` says what to do again:
 * `incomplete` (not the whole address) or `other` (the return of an earlier link). */
function validateRedirect(authorizeUrl, input) {
  const no = (reason) => { throw Object.assign(new Error('Invalid login callback'), { reason }); };
  // A terminal may break a long paste in lines, and wrap it in the marks of a bracketed paste.
  const text = String(input).replace(/\x1b\[20[01]~/g, '').replace(/\s+/g, '');
  if (text.length > 8192 || !text.startsWith(`${CALLBACK}?`)) no('incomplete');
  const url = URL.parse ? URL.parse(text) : new URL(text);
  if (!url || url.hash) no('incomplete');
  const one = (name) => { const all = url.searchParams.getAll(name); return all.length === 1 ? all[0] : ''; };
  const expected = new URL(authorizeUrl).searchParams.get('state');
  const state = one('state');
  if (!expected || state.length < expected.length) no('incomplete');
  if (state !== expected) no('other');
  if (!one('error') && (!one('code') || !one('client_id'))) no('incomplete');
  return url;
}

const OWNER_FILE = /^owner(?:-[a-f0-9]{32})?\.json$/;
function livePid(pid) {
  if (!Number.isInteger(pid) || pid <= 0) return false;
  try { process.kill(pid, 0); return true; } catch (error) { return error.code !== 'ESRCH'; }
}
function validOwner(owner) {
  return owner && Number.isInteger(owner.pid) && owner.pid > 0 && Number.isFinite(owner.expires) && owner.expires <= Date.now() + TTL;
}
function sameEntry(before, after) {
  return before.dev === after.dev && before.ino === after.ino && before.birthtimeMs === after.birthtimeMs;
}
function reapInvalidLock(path) {
  const directory = fs.lstatSync(path);
  if (!directory.isDirectory() || directory.isSymbolicLink() || directory.mtimeMs + TTL > Date.now()) return false;
  const entries = fs.readdirSync(path).map((name) => ({ name, stat: fs.lstatSync(join(path, name)) }));
  // Preserve a usable, unexpired owner even if extra metadata made the directory ambiguous.
  for (const { name } of entries) {
    if (!OWNER_FILE.test(name)) continue;
    try {
      const owner = readSmall(join(path, name));
      if (validOwner(owner) && owner.expires > Date.now() && livePid(owner.pid)) return false;
    } catch { }
  }
  if (!sameEntry(directory, fs.lstatSync(path))) return false;
  // Only names from this snapshot are reclaimed. Published successors contain
  // a different, unique owner name and remain nonempty, so rmdir cannot remove them.
  for (const { name, stat } of entries) {
    try {
      const file = join(path, name);
      if (sameEntry(stat, fs.lstatSync(file))) fs.rmSync(file, { recursive: true });
    } catch (error) { if (error.code !== 'ENOENT') throw error; }
  }
  try { fs.rmdirSync(path); } catch { }
  return true;
}
function pruneCandidates(path) {
  const prefix = basename(path) + '.claim-';
  for (const name of fs.readdirSync(dirname(path))) {
    if (!name.startsWith(prefix)) continue;
    const match = /^(?:(\d+)-)?[a-f0-9]{32}$/.exec(name.slice(prefix.length));
    if (!match) continue;
    const candidate = join(dirname(path), name);
    try {
      const directory = fs.lstatSync(candidate);
      if (!directory.isDirectory() || directory.isSymbolicLink() || directory.mtimeMs + TTL > Date.now() || livePid(Number(match[1]))) continue;
      let alive = false;
      if (!match[1]) for (const file of fs.readdirSync(candidate)) {
        try { if (livePid(readSmall(join(candidate, file))?.pid)) alive = true; } catch { }
      }
      if (alive || !sameEntry(directory, fs.lstatSync(candidate))) continue;
      // Candidate names are never reused; a published candidate has moved away.
      fs.rmSync(candidate, { recursive: true });
    } catch { /* keep unreadable metadata rather than block a new sign-in */ }
  }
}
function lockOwner(path) {
  const files = fs.readdirSync(path).filter((file) => OWNER_FILE.test(file));
  if (files.length !== 1) throw new Error('Invalid login lock');
  const owner = readSmall(join(path, files[0]));
  if (!validOwner(owner)) throw new Error('Invalid login owner');
  return { file: files[0], owner };
}
function claimLock(path, session) {
  const token = randomBytes(16).toString('hex');
  const file = `owner-${token}.json`;
  pruneCandidates(path);
  const candidate = `${path}.claim-${process.pid}-${token}`;
  fs.mkdirSync(candidate, { mode: 0o700 });
  try {
    privateWrite(join(candidate, file), { token, session, pid: process.pid, expires: Date.now() + TTL });
    for (let attempt = 0; attempt < 3; attempt++) {
      try {
        // Publish a complete generation: an active directory is never empty.
        fs.renameSync(candidate, path);
        return token;
      } catch (error) {
        if (!['EEXIST', 'ENOTEMPTY', 'EPERM'].includes(error.code)) throw error;
      }
      let snapshot;
      try { snapshot = lockOwner(path); }
      catch (error) {
        if (error.code === 'ENOENT') continue;
        // An interrupted reaper can leave an empty directory. rmdir is atomic
        // and refuses a complete generation published by another process.
        if (fs.readdirSync(path).length === 0) { try { fs.rmdirSync(path); } catch { } continue; }
        if (reapInvalidLock(path)) continue;
        throw error;
      }
      let stale = typeof snapshot.owner.expires === 'number' && snapshot.owner.expires <= Date.now();
      if (Number.isInteger(snapshot.owner.pid) && snapshot.owner.pid > 0) {
        try { process.kill(snapshot.owner.pid, 0); } catch (error) { if (error.code === 'ESRCH') stale = true; }
      }
      if (!stale) throw new Error('ChatGPT sign-in is already in progress');
      // This name belongs only to the generation we read. If another reaper
      // removed it, stop: never remove its successor using a stale snapshot.
      fs.unlinkSync(join(path, snapshot.file));
      try { fs.rmdirSync(path); } catch { /* a successor is nonempty and remains intact */ }
    }
    throw new Error('ChatGPT sign-in is already in progress');
  } finally {
    try { fs.unlinkSync(join(candidate, file)); } catch { }
    try { fs.rmdirSync(candidate); } catch { }
  }
}
function releaseLock(path, token) {
  try {
    fs.unlinkSync(join(path, `owner-${token}.json`));
    fs.rmdirSync(path);
  } catch { /* never remove or hide a successor, and never mask the login result */ }
}
/** How the sign-in comes back. `browser`: the browser is on this computer and the relay receives the return. `tunnel`: the browser is on
 * another computer; the relay receives the return from who forwards the port, and who does not pastes the address. `paste`: the address is pasted. */
const METHODS = ['browser', 'tunnel', 'paste'];

async function hostLoginMethod(session, signal) {
  if (!session) return 'paste';
  privateWrite(requestPath(), { phase: 'probe', session, expires: Date.now() + TTL });
  const deadline = Date.now() + 10000;
  while (Date.now() < deadline) {
    signal.throwIfAborted();
    try {
      const { method } = readSmall(modePath(session));
      if (METHODS.includes(method)) return method;
    } catch { }
    await sleep(100, undefined, { signal });
  }
  return 'paste';
}

/** Relay uses only Node's standard library, including in the core image; no Pi, mounts or credentials. */
export async function startRelay({ port = 1455, host = '0.0.0.0', path = '/tmp/jht-login-callback.json', expectedState } = {}) {
  const server = createServer((req, res) => {
    res.setHeader('Content-Type', 'text/plain; charset=utf-8');
    res.setHeader('Cache-Control', 'no-store');
    try {
      const url = new URL(req.url, CALLBACK);
      if (req.method !== 'GET' || url.pathname !== '/auth/callback' || !url.searchParams.get('state') || (!url.searchParams.get('code') && !url.searchParams.get('error')) || req.url.length > 8192) {
        res.writeHead(400).end(t('chatgpt_login.callback_invalid')); return;
      }
      const state = expectedState || readSmall('/tmp/jht-login-state.json');
      if (url.searchParams.get('state') !== state) { res.writeHead(400).end(t('chatgpt_login.callback_state')); return; }
      if (fs.existsSync(path)) { res.writeHead(409).end(t('chatgpt_login.callback_received')); return; }
      privateWrite(path, { url: url.href });
      res.writeHead(200).end(t('chatgpt_login.callback_return'));
    } catch { res.writeHead(400).end(t('chatgpt_login.callback_invalid')); }
  });
  await new Promise((resolve, reject) => { server.once('error', reject); server.listen(port, host, resolve); });
  return server;
}

/** The folder of a package of Pi, recognised by the name in its package.json, in the folders above `start` and in their node_modules
 * (where Node looks). Never a number of folders: the program of Pi has already moved inside its package once. */
function packageFolder(start, name) {
  for (let dir = start; ; dir = dirname(dir)) {
    for (const folder of [dir, join(dir, 'node_modules', name)]) {
      try { if (JSON.parse(fs.readFileSync(join(folder, 'package.json'), 'utf8')).name === name) return folder; } catch { }
    }
    if (dir === dirname(dir)) throw new Error(`${name} not found from ${start}`);
  }
}

class PiNotLoaded extends Error {}

const piDir = () => join(process.env.JHT_HOME || '/jht_home', '.pi', 'agent');

/** A line for who reads the logs; the person is told where it is. Never an error of the sign-in itself, which may hold a code or a token. */
const safeDetail = (detail) => String(detail).replace(/[A-Za-z0-9_.-]{40,}/g, '[hidden]').replace(/[\x00-\x1f\x7f-\x9f\s]+/g, ' ').trim().slice(0, 400);

function logProblem(what, detail) {
  try {
    const path = join(process.env.JHT_HOME || '/jht_home', 'logs', 'chatgpt-login.log');
    fs.mkdirSync(dirname(path), { recursive: true });
    fs.appendFileSync(path, `${new Date().toISOString()} ${what}: ${safeDetail(detail)}\n`, { mode: 0o600 });
  } catch { /* the person is told anyway */ }
}

async function piModules(program) {
  const root = packageFolder(dirname(fs.realpathSync(program)), '@earendil-works/pi-coding-agent');
  const ai = join(packageFolder(root, '@earendil-works/pi-ai'), 'dist', 'auth', 'oauth', 'openai-chatgpt.js');
  const { openaiChatGPTOAuth } = await import(pathToFileURL(ai).href);
  const { AuthStorage } = await import(pathToFileURL(join(root, 'dist', 'core', 'auth-storage.js')).href);
  const { SettingsManager } = await import(pathToFileURL(join(root, 'dist', 'core', 'settings-manager.js')).href);
  if ([openaiChatGPTOAuth?.login, AuthStorage?.create, SettingsManager?.create].some((part) => typeof part !== 'function')) throw new Error(`the sign-in of ${root} is not the one expected`);
  return { openaiChatGPTOAuth, AuthStorage, SettingsManager };
}

export async function loadProvider(program = PI_IMAGE_BIN) {
  const { openaiChatGPTOAuth, AuthStorage, SettingsManager } = await piModules(program).catch((cause) => { throw new PiNotLoaded(cause.message, { cause }); });
  return {
    oauth: openaiChatGPTOAuth, store: AuthStorage.create(join(piDir(), 'auth.json')),
    // OpenAI knows an installation by this id: the one Pi keeps in its settings, so that a new sign-in is not a new computer.
    async deviceId() {
      const settings = SettingsManager.create(piDir(), piDir());
      const id = settings.getOrCreateDeviceId();
      await settings.flush();
      return id;
    },
  };
}

const POSIX_CLIPBOARDS = { pbcopy: 'pbcopy', 'wl-copy': 'wl-copy', xclip: 'xclip -selection clipboard', xsel: 'xsel --clipboard --input' };

/** The command that copies the link, for the copy tool the host said it has (the wrapper looks for it): a POSIX pipe for
 * pbcopy, wl-copy, xclip and xsel, nothing at all for `none` (a Linux with no such tool), PowerShell where no host named one. */
export function copyCommand(url, tool) {
  if (tool === 'none') return '';
  if (Object.hasOwn(POSIX_CLIPBOARDS, tool || '')) return `printf '%s' '${url.replaceAll("'", "'\\''")}' | ${POSIX_CLIPBOARDS[tool]}`;
  return `Set-Clipboard -Value '${url.replaceAll("'", "''")}'`;
}

/** The model of the first call: the team's own, or the light one every ChatGPT subscription has. */
function teamModel() {
  try {
    const { providers } = JSON.parse(fs.readFileSync(join(process.env.JHT_HOME || '/jht_home', 'jht.config.json'), 'utf8'));
    if (/^[a-z0-9._-]{1,60}$/.test(providers.openai.model)) return providers.openai.model;
  } catch { }
  return 'gpt-5.6-luna';
}

/** What the answer of Pi to the first call says: the sign-in works, OpenAI refuses it, its limit is reached, or nobody knows. */
export function readFirstCall(code, text) {
  if (code === 0) return 'ok';
  if (/missing scopes?|insufficient permissions?|\b40[13]\b|unauthori[sz]ed|authentication fail/i.test(text)) return 'refused';
  if (/\b429\b|usage limit|rate.?limit|quota/i.test(text)) return 'limited';
  return 'unknown';
}

/** One real call, as small as it can be, made the way the agents make theirs: the same Pi, provider, file of the sign-in and address. */
function firstCall({ model, signal, program = PI_IMAGE_BIN }) {
  return new Promise((resolve) => {
    const child = spawn(program, ['-p', '--no-session', '-nc', '-na', '-ns', '-ne', '--no-mcp', '--no-tools', '--system-prompt', 'Answer with: ok',
      '--provider', 'openai', '--model', model || teamModel(), '--thinking', 'low', 'ok'],
    { stdio: ['ignore', 'ignore', 'pipe'], signal, timeout: 90_000, env: { ...process.env, PI_CODING_AGENT_DIR: piDir(), PI_SKIP_VERSION_CHECK: '1', PI_TELEMETRY: '0' } });
    let said = '';
    child.stderr.on('data', (chunk) => { if (said.length < 8192) said += chunk; });
    child.once('error', (error) => resolve({ result: 'unknown', detail: error.message }));
    child.once('close', (code) => resolve({ result: readFirstCall(code, said), detail: said || `exit ${code}` }));
  });
}

/** One answer typed or pasted in the terminal and never shown: the address holds an access code. Nothing keeps it, no history either. The
 * lines of one paste are taken together. */
function readHidden(input, signal, prompt, interrupted) {
  return new Promise((resolve, reject) => {
    const reader = createInterface({ input, output: new Writable({ write(_chunk, _encoding, done) { done(); } }), terminal: true, historySize: 0 });
    let text = '', timer, ended = false;
    const end = (settle, value) => {
      if (ended) return;
      ended = true; clearTimeout(timer); signal.removeEventListener('abort', stop); reader.close();
      process.stdout.write('\n'); settle(value);
    };
    const stop = () => end(reject, signal.reason);
    reader.on('line', (line) => {
      text += line; clearTimeout(timer);
      if (text.trim()) timer = setTimeout(() => end(resolve, text), 300);
    });
    reader.on('SIGINT', interrupted);
    reader.on('close', () => { if (!ended) interrupted(); });
    signal.addEventListener('abort', stop, { once: true });
    process.stdout.write(prompt);
    if (signal.aborted) stop();
  });
}

const isDirect = (credential) => credential?.type === 'oauth' && typeof credential.clientId === 'string' && Array.isArray(credential.scopes) && credential.scopes.includes(DIRECT_SCOPE);

export async function loginChatGpt({ load = loadProvider, output = console.log, input = process.stdin, question, check = firstCall, model, method = process.env.JHT_CHATGPT_LOGIN_METHOD || 'paste', session = process.env.JHT_CHATGPT_LOGIN_SESSION } = {}) {
  if (session) sessionId(session);
  const controller = new AbortController();
  const lock = join(stateDir(), 'chatgpt-login.lock');
  let lockToken;
  const stop = () => controller.abort();
  // Not once: a second Ctrl-C would end the process before the access there was is put back.
  process.on('SIGINT', stop); process.on('SIGTERM', stop);
  const timer = setTimeout(stop, TTL);
  const cancelled = setInterval(() => { if (session && fs.existsSync(cancelPath(session))) stop(); }, 250);
  let authorizeUrl, notificationFailed = false, putBack = async () => {};
  const wasRaw = input.isRaw === true;
  try {
    if (input.isTTY && typeof input.setRawMode === 'function') input.setRawMode(false);
    fs.mkdirSync(stateDir(), { recursive: true, mode: 0o700 });
    lockToken = claimLock(lock, session);
    if (method === 'bridge') method = await hostLoginMethod(session, controller.signal);
    if (!METHODS.includes(method)) method = 'paste';
    const { oauth, store, deviceId } = await load();
    const device = await deviceId?.();
    if (method !== 'browser' && !input.isTTY) { output(t('chatgpt_login.needs_terminal')); return { status: 1 }; }
    const interaction = {
      signal: controller.signal,
      notify(event) {
        if (event.type !== 'auth_url') return;
        try {
          const url = loginUrl(event.url);
          authorizeUrl = url;
          if (session) privateWrite(requestPath(), { session, expires: Date.now() + TTL, url });
          output(t({ browser: 'chatgpt_login.instructions', tunnel: 'chatgpt_login.tunnel' }[method] || 'chatgpt_login.paste_steps'));
          output(url);
          const copy = copyCommand(url, process.env.JHT_LOGIN_CLIPBOARD);
          if (copy) output(tf('chatgpt_login.copy_link', copy));
        } catch { notificationFailed = true; controller.abort(); }
      },
      async prompt(prompt) {
        if (prompt.type !== 'manual_code') throw new Error(`Unexpected question of the sign-in: ${prompt.type}`);
        if (method === 'browser' && input.isTTY) output(t('chatgpt_login.manual_hint'));
        const abort = new AbortController();
        const onAbort = () => abort.abort();
        // The request first: from here on nobody can hand an address over, so the code is not written again.
        const taken = (href) => {
          if (session) for (const path of [requestPath(), responsePath(session)]) fs.rmSync(path, { force: true });
          return href;
        };
        controller.signal.addEventListener('abort', onAbort, { once: true });
        prompt.signal?.addEventListener('abort', onAbort, { once: true });
        if (controller.signal.aborted || prompt.signal?.aborted) abort.abort();
        try {
          const poll = async () => {
            for (;;) {
              abort.signal.throwIfAborted();
              if (session && fs.existsSync(responsePath(session))) {
                // Taken away as soon as it is read: it holds the access code.
                try { return taken(validateRedirect(authorizeUrl, readSmall(responsePath(session)).url).href); }
                catch { fs.rmSync(responsePath(session), { force: true }); }
              }
              await sleep(250, undefined, { signal: abort.signal });
            }
          };
          const waits = [poll()];
          if (input.isTTY) {
            const manual = async () => {
              for (;;) {
                abort.signal.throwIfAborted();
                const pasted = await (question ? question(abort.signal) : readHidden(input, abort.signal, t(method === 'tunnel' ? 'chatgpt_login.prompt_tunnel' : 'chatgpt_login.prompt'), stop));
                try {
                  const { href } = validateRedirect(authorizeUrl, pasted);
                  output(t('chatgpt_login.received'));
                  return taken(href);
                } catch (error) { output(t(error.reason === 'other' ? 'chatgpt_login.other_redirect' : 'chatgpt_login.invalid_redirect')); }
              }
            };
            waits.push(manual());
          }
          return await Promise.race(waits);
        } finally {
          abort.abort();
          controller.signal.removeEventListener('abort', onAbort);
          prompt.signal?.removeEventListener('abort', onAbort);
        }
      },
    };
    let credential;
    for (let attempt = 1; !credential; attempt++) {
      try { credential = await oauth.login(interaction, { getDeviceId: () => device }); }
      catch (error) {
        // The code did not turn into an access: it lasts minutes and works once, and a piece of it may be missing. Another link, and on.
        if (attempt === 3 || controller.signal.aborted || !input.isTTY || !/token request failed \(4\d\d\)/.test(error.message)) throw error;
        output(t('chatgpt_login.code_expired'));
        method = 'paste';
      }
    }
    controller.signal.throwIfAborted();
    if (!isDirect(credential)) throw new Error('The sign-in does not carry the permission of the agents');
    let previous, replaced = false;
    // Until the first call is accepted the access there was can come back: a key of the person is never lost to a sign-in that did not end.
    // The older sign-in is not put back: under this name it is refused.
    const usable = () => isDirect(previous) || previous?.type === 'api_key';
    putBack = async () => {
      if (!replaced) return;
      if (usable()) await store.modify('openai', () => previous); else await store.delete('openai');
      replaced = false;
    };
    await store.modify('openai', (current) => { previous = current; replaced = true; return credential; }, { signal: controller.signal });
    output(t('chatgpt_login.checking'));
    const { result, detail } = await check({ model, signal: controller.signal });
    controller.signal.throwIfAborted();
    if (result !== 'ok') logProblem(`The first call after the sign-in: ${result}`, detail);
    if (result === 'refused') {
      await putBack();
      output(tf('chatgpt_login.refused', safeDetail(detail)));
      return { status: 1 };
    }
    if (result === 'ok' || result === 'limited') {
      replaced = false;
      output(t(result === 'ok' ? 'chatgpt_login.success' : 'chatgpt_login.limited'));
      return { status: 0 };
    }
    // With nothing to go back to, a sign-in that could not be checked is worth keeping.
    if (usable()) await putBack(); else replaced = false;
    output(tf(usable() ? 'chatgpt_login.unchecked_put_back' : 'chatgpt_login.unchecked', safeDetail(detail)));
    return { status: 1 };
  } catch (error) {
    await putBack().catch((cause) => logProblem('The access there was before could not be put back', cause.message));
    if (error instanceof PiNotLoaded) {
      logProblem('Pi did not load', `${error.cause?.code || error.cause?.name}: ${error.cause?.message}`);
      output(t('chatgpt_login.pi_not_loaded'));
      return { status: 1 };
    }
    output(t(controller.signal.aborted && !notificationFailed ? 'chatgpt_login.cancelled' : 'chatgpt_login.failed'));
    return { status: controller.signal.aborted && !notificationFailed ? 130 : 1 };
  } finally {
    controller.abort();
    clearTimeout(timer); clearInterval(cancelled);
    process.removeListener('SIGINT', stop); process.removeListener('SIGTERM', stop);
    try { if (input.isTTY && typeof input.setRawMode === 'function') input.setRawMode(wasRaw); } catch { }
    if (lockToken && session) for (const path of [requestPath(), responsePath(session), cancelPath(session), modePath(session)]) {
      try {
        if (path !== requestPath() || readSmall(path).session === session) fs.unlinkSync(path);
      } catch { /* absent or owned by another session */ }
    }
    if (lockToken) releaseLock(lock, lockToken);
  }
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [verb, id, data] = process.argv.slice(2);
  try {
    if (verb === '--relay') {
      const server = await startRelay();
      privateWrite('/tmp/jht-login-ready.json', true);
      const stop = () => { server.closeAllConnections(); server.close(); };
      process.once('SIGTERM', stop); process.once('SIGINT', stop);
      setTimeout(stop, TTL).unref();
    } else if (verb === '--language') process.stdout.write(currentLang());
    else if (verb === '--health') {
      if (readSmall('/tmp/jht-login-ready.json') !== true) process.exitCode = 1;
    } else if (verb === '--arm') {
      if (!/^[A-Za-z0-9_-]{43}$/.test(id) || fs.existsSync('/tmp/jht-login-state.json')) throw new Error('Invalid callback state');
      privateWrite('/tmp/jht-login-state.json', id);
    } else if (verb === '--relay-read') {
      process.stdout.write(Buffer.from(readSmall('/tmp/jht-login-callback.json').url).toString('base64url'));
    } else if (verb === '--request') {
      const request = readLoginRequest(id);
      process.stdout.write(request.phase === 'probe' ? 'probe' : request.url);
    } else if (verb === '--mode') {
      if (!METHODS.includes(data) || readLoginRequest(id).phase !== 'probe') throw new Error('Invalid login method');
      privateWrite(modePath(id), { method: data });
    }
    else if (verb === '--accept') acceptRedirect(id, Buffer.from((data || fs.readFileSync(0, 'utf8')).trim(), 'base64url').toString('utf8'));
    else if (verb === '--cancel') {
      if (lockOwner(join(stateDir(), 'chatgpt-login.lock')).owner.session === sessionId(id)) privateWrite(cancelPath(id), true);
    }
    else process.exitCode = 2;
  } catch { process.exitCode = 1; }
}
