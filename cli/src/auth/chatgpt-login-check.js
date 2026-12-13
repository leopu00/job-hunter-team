/**
 * Does the ChatGPT sign-in work with the Pi that is really installed here? Run inside the image, by its build (Dockerfile) and by its check
 * (scripts/ci/agent_image_toolchain.py): the sign-in JHT runs, the modules of Pi as they are on the disk, a home of its own and a network
 * that is all invented. Green only when the link asked for the permission of the agents, and the credential was saved where the provider the
 * agents start with (`--provider openai`) finds it; nothing leaves the machine.
 */
import fs from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { loadProvider, loginChatGpt } from './chatgpt-login.js';

const TOKEN_URL = 'https://auth.openai.com/api/accounts/oauth/token';
const ANSWER = { access_token: 'synthetic-access', refresh_token: 'synthetic-refresh', id_token: 'synthetic-id', expires_in: 3600,
  scope: 'openid resource.invoke chatgpt.tokens.use.direct' };

export async function checkChatGptLogin(program) {
  const home = fs.mkdtempSync(join(tmpdir(), 'jht-chatgpt-login-check-'));
  const before = { home: process.env.JHT_HOME, fetch: globalThis.fetch };
  const said = [];
  let problem, link, asked;
  try {
    process.env.JHT_HOME = home;
    globalThis.fetch = async (url, init) => {
      if (String(url) !== TOKEN_URL) throw new Error(`no invented answer for ${url}`);
      asked = new URLSearchParams(String(init.body));
      return new Response(JSON.stringify(ANSWER), { status: 200, headers: { 'Content-Type': 'application/json' } });
    };
    const load = async () => { try { return await loadProvider(program); } catch (error) { problem = error; throw error; } };
    const question = async () => {
      link = new URL(said.find((line) => line.startsWith('https://')));
      return `http://127.0.0.1:1455/auth/callback?code=synthetic&client_id=issued&state=${link.searchParams.get('state')}`;
    };
    const check = async () => ({ result: 'ok' });
    const { status } = await loginChatGpt({ load, question, check, method: 'paste', session: '', input: { isTTY: true }, output: (line) => said.push(line) });
    if (problem) throw problem;
    if (!link) throw new Error(`the sign-in never showed its link: ${said.join(' ')}`);
    const resource = 'https://api.openai.com/v1';
    if (link.searchParams.get('resource') !== resource || asked?.get('resource') !== resource) throw new Error('the sign-in is not for api.openai.com, where the agents call');
    const saved = JSON.parse(fs.readFileSync(join(home, '.pi', 'agent', 'auth.json'), 'utf8'));
    if (status !== 0 || saved.openai?.access !== ANSWER.access_token || saved.openai.clientId !== 'issued') throw new Error(`the credential was not saved: ${said.join(' ')}`);
  } finally {
    globalThis.fetch = before.fetch;
    if (before.home === undefined) delete process.env.JHT_HOME; else process.env.JHT_HOME = before.home;
    fs.rmSync(home, { recursive: true, force: true });
  }
}

if (process.argv[1] && import.meta.url === pathToFileURL(resolve(process.argv[1])).href) {
  try {
    await checkChatGptLogin();
    console.log('CHATGPT_LOGIN_OK');
  } catch (error) {
    console.error(`CHATGPT_LOGIN_FAILED: ${error.message}`);
    process.exitCode = 1;
  }
}
