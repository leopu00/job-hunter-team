/** ChatGPT sign-in without the provider's terminal UI. No tokens cross the host bridge. */
import fs from 'node:fs';
import { join, dirname, basename } from 'node:path';
import { pathToFileURL } from 'node:url';
import { createServer } from 'node:http';
import { randomBytes } from 'node:crypto';
import { createInterface } from 'node:readline/promises';
import { setTimeout as sleep } from 'node:timers/promises';
import { t, tf, currentLang } from '../../wizard/i18n.js';
import { PI_IMAGE_BIN } from '../../../shared/runtime/agent-harness.js';

const TTL = 15 * 60 * 1000;
// Canonical URL emitted by pi-ai 1.5.0: no extra endpoints or parameters can reach the host browser.
export const AUTHORIZE_PATTERN = /^https:\/\/auth\.openai\.com\/oauth\/authorize\?response_type=code&client_id=app_EMoamEEZ73f0CkXaXp7hrann&redirect_uri=http%3A%2F%2Flocalhost%3A1455%2Fauth%2Fcallback&scope=openid\+profile\+email\+offline_access&code_challenge=[A-Za-z0-9_-]{43}&code_challenge_method=S256&state=[a-f0-9]{32}&id_token_add_organizations=true&codex_cli_simplified_flow=true&originator=pi$/;
export function loginUrl(input) {
  if (typeof input !== 'string' || /[\s\\]/.test(input) || (!AUTHORIZE_PATTERN.test(input) && input !== 'https://auth.openai.com/codex/device')) throw new Error('Invalid login URL');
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
}
function validateRedirect(authorizeUrl, input) {
  const expected = new URL(authorizeUrl).searchParams.get('state');
  const url = new URL(input);
  if (url.protocol !== 'http:' || !['localhost', '127.0.0.1'].includes(url.hostname) || url.port !== '1455' || url.pathname !== '/auth/callback' || !expected || url.searchParams.get('state') !== expected || (!url.searchParams.get('code') && !url.searchParams.get('error'))) throw new Error('Invalid login callback');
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
async function hostLoginMethod(session, signal) {
  if (!session) return 'device_code';
  privateWrite(requestPath(), { phase: 'probe', session, expires: Date.now() + TTL });
  const deadline = Date.now() + 10000;
  while (Date.now() < deadline) {
    signal.throwIfAborted();
    try {
      const { method } = readSmall(modePath(session));
      if (['browser', 'device_code'].includes(method)) return method;
    } catch { }
    await sleep(100, undefined, { signal });
  }
  return 'device_code';
}

/** Relay uses only Node's standard library, including in the core image; no Pi, mounts or credentials. */
export async function startRelay({ port = 1455, host = '0.0.0.0', path = '/tmp/jht-login-callback.json', expectedState } = {}) {
  const server = createServer((req, res) => {
    res.setHeader('Content-Type', 'text/plain; charset=utf-8');
    res.setHeader('Cache-Control', 'no-store');
    try {
      const url = new URL(req.url, 'http://localhost:1455');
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

/** Why Pi did not load, for who reads the logs; the person is told where it is. Only the load: an error of the sign-in may hold a token. */
function logPiNotLoaded({ cause }) {
  try {
    const path = join(process.env.JHT_HOME || '/jht_home', 'logs', 'chatgpt-login.log');
    fs.mkdirSync(dirname(path), { recursive: true });
    fs.appendFileSync(path, `${new Date().toISOString()} Pi did not load: ${cause?.code || cause?.name}: ${cause?.message}\n`, { mode: 0o600 });
  } catch { /* the person is told anyway */ }
}

async function piModules(program) {
  const root = packageFolder(dirname(fs.realpathSync(program)), '@earendil-works/pi-coding-agent');
  const ai = join(packageFolder(root, '@earendil-works/pi-ai'), 'dist', 'auth', 'oauth', 'openai-codex.js');
  const { openaiCodexOAuth } = await import(pathToFileURL(ai).href);
  const { AuthStorage } = await import(pathToFileURL(join(root, 'dist', 'core', 'auth-storage.js')).href);
  if (typeof openaiCodexOAuth?.login !== 'function' || typeof AuthStorage?.create !== 'function') throw new Error(`the sign-in of ${root} is not the one expected`);
  return { openaiCodexOAuth, AuthStorage };
}

export async function loadProvider(program = PI_IMAGE_BIN) {
  const { openaiCodexOAuth, AuthStorage } = await piModules(program).catch((cause) => { throw new PiNotLoaded(cause.message, { cause }); });
  return { oauth: openaiCodexOAuth, store: AuthStorage.create(join(process.env.JHT_HOME || '/jht_home', '.pi', 'agent', 'auth.json')) };
}

const POSIX_CLIPBOARDS = { pbcopy: 'pbcopy', 'wl-copy': 'wl-copy', xclip: 'xclip -selection clipboard', xsel: 'xsel --clipboard --input' };

/** The command that copies the link, for the copy tool the host said it has (the wrapper looks for it): a POSIX pipe for
 * pbcopy, wl-copy, xclip and xsel, nothing at all for `none` (a Linux with no such tool), PowerShell where no host named one. */
export function copyCommand(url, tool) {
  if (tool === 'none') return '';
  if (Object.hasOwn(POSIX_CLIPBOARDS, tool || '')) return `printf '%s' '${url.replaceAll("'", "'\\''")}' | ${POSIX_CLIPBOARDS[tool]}`;
  return `Set-Clipboard -Value '${url.replaceAll("'", "''")}'`;
}

export async function loginChatGpt({ load = loadProvider, output = console.log, input = process.stdin, question, method = process.env.JHT_CHATGPT_LOGIN_METHOD || 'device_code', session = process.env.JHT_CHATGPT_LOGIN_SESSION } = {}) {
  if (session) sessionId(session);
  const controller = new AbortController();
  const lock = join(stateDir(), 'chatgpt-login.lock');
  let lockToken;
  const stop = () => controller.abort();
  process.once('SIGINT', stop); process.once('SIGTERM', stop);
  const timer = setTimeout(stop, TTL);
  const cancelled = setInterval(() => { if (session && fs.existsSync(cancelPath(session))) stop(); }, 250);
  let reader, authorizeUrl, notificationFailed = false, instructionsShown = false;
  const wasRaw = input.isRaw === true;
  try {
    if (input.isTTY && typeof input.setRawMode === 'function') input.setRawMode(false);
    fs.mkdirSync(stateDir(), { recursive: true, mode: 0o700 });
    lockToken = claimLock(lock, session);
    if (method === 'bridge') method = await hostLoginMethod(session, controller.signal);
    const { oauth, store } = await load();
    // Give the provider's lazily imported Node crypto a turn to initialize.
    await sleep(0);
    const interaction = {
      signal: controller.signal,
      notify(event) {
        try {
        if (event.type === 'auth_url' || event.type === 'device_code') {
          const url = loginUrl(event.url || event.verificationUri);
          authorizeUrl = url;
          if (session) privateWrite(requestPath(), { session, expires: Date.now() + TTL, url });
          if (!instructionsShown) { output(t('chatgpt_login.instructions')); instructionsShown = true; }
          output(url);
          const copy = copyCommand(url, process.env.JHT_LOGIN_CLIPBOARD);
          if (copy) output(tf('chatgpt_login.copy_link', copy));
          if (event.type === 'device_code') output(tf('chatgpt_login.device_code', event.userCode));
        }
        } catch { notificationFailed = true; controller.abort(); }
      },
      async prompt(prompt) {
        if (prompt.type === 'select') return method;
        output(t('chatgpt_login.manual_hint'));
        const abort = new AbortController();
        const onAbort = () => abort.abort();
        controller.signal.addEventListener('abort', onAbort, { once: true });
        prompt.signal?.addEventListener('abort', onAbort, { once: true });
        if (controller.signal.aborted || prompt.signal?.aborted) abort.abort();
        try {
          const poll = async () => {
            for (;;) {
              abort.signal.throwIfAborted();
              if (session && fs.existsSync(responsePath(session))) {
                try { return validateRedirect(authorizeUrl, readSmall(responsePath(session)).url).href; } catch { }
              }
              await sleep(250, undefined, { signal: abort.signal });
            }
          };
          const waits = [poll()];
          if (input.isTTY) {
            if (!question) reader = createInterface({ input, output: process.stdout });
            const manual = async () => {
              for (;;) {
                abort.signal.throwIfAborted();
                const url = await (question ? question(abort.signal) : reader.question(t('chatgpt_login.prompt'), { signal: abort.signal }));
                try {
                  validateRedirect(authorizeUrl, url);
                  if (session) acceptRedirect(session, url);
                  return url;
                } catch { output(t('chatgpt_login.invalid_redirect')); }
              }
            };
            waits.push(manual());
          }
          return await Promise.race(waits);
        } finally {
          abort.abort(); reader?.close(); reader = undefined;
          controller.signal.removeEventListener('abort', onAbort);
          prompt.signal?.removeEventListener('abort', onAbort);
        }
      },
    };
    let credential;
    // The installed Pi /login passes no agentName; pi-ai 1.5.0 defaults originator to pi.
    try { credential = await oauth.login(interaction); }
    catch (error) {
      if (method !== 'device_code' || !/device code login is not enabled/.test(error.message)) throw error;
      output(t('chatgpt_login.device_unavailable'));
      method = 'browser';
      credential = await oauth.login(interaction);
    }
    controller.signal.throwIfAborted();
    await store.modify('openai', () => credential, { signal: controller.signal });
    output(t('chatgpt_login.success'));
    return { status: 0 };
  } catch (error) {
    if (error instanceof PiNotLoaded) {
      logPiNotLoaded(error);
      output(t('chatgpt_login.pi_not_loaded'));
      return { status: 1 };
    }
    output(t(controller.signal.aborted && !notificationFailed ? 'chatgpt_login.cancelled' : 'chatgpt_login.failed'));
    return { status: controller.signal.aborted && !notificationFailed ? 130 : 1 };
  } finally {
    controller.abort();
    clearTimeout(timer); clearInterval(cancelled); reader?.close();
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
      if (!/^[a-f0-9]{32}$/.test(id) || fs.existsSync('/tmp/jht-login-state.json')) throw new Error('Invalid callback state');
      privateWrite('/tmp/jht-login-state.json', id);
    } else if (verb === '--relay-read') {
      process.stdout.write(Buffer.from(readSmall('/tmp/jht-login-callback.json').url).toString('base64url'));
    } else if (verb === '--request') {
      const request = readLoginRequest(id);
      process.stdout.write(request.phase === 'probe' ? 'probe' : request.url);
    } else if (verb === '--mode') {
      if (!['browser', 'device_code'].includes(data) || readLoginRequest(id).phase !== 'probe') throw new Error('Invalid login method');
      privateWrite(modePath(id), { method: data });
    }
    else if (verb === '--accept') acceptRedirect(id, Buffer.from((data || fs.readFileSync(0, 'utf8')).trim(), 'base64url').toString('utf8'));
    else if (verb === '--cancel') {
      if (lockOwner(join(stateDir(), 'chatgpt-login.lock')).owner.session === sessionId(id)) privateWrite(cancelPath(id), true);
    }
    else process.exitCode = 2;
  } catch { process.exitCode = 1; }
}
