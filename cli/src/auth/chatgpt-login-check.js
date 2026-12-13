/**
 * Does the ChatGPT sign-in work with the Pi that is really installed here? Run inside the image, by its build (Dockerfile) and by its check
 * (scripts/ci/agent_image_toolchain.py): the sign-in JHT runs, the modules of Pi as they are on the disk, a home of its own and a network
 * that is all invented. Green only when the code was shown and the credential was saved; nothing leaves the machine.
 */
import fs from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { loadProvider, loginChatGpt } from './chatgpt-login.js';

const CODE = 'JHT-CHECK';
const token = ['e30', Buffer.from(JSON.stringify({ 'https://api.openai.com/auth': { chatgpt_account_id: 'synthetic' } })).toString('base64'), 'x'].join('.');
const ANSWERS = {
  'https://auth.openai.com/api/accounts/deviceauth/usercode': { device_auth_id: 'synthetic', user_code: CODE, interval: 1 },
  'https://auth.openai.com/api/accounts/deviceauth/token': { authorization_code: 'synthetic', code_verifier: 'synthetic' },
  'https://auth.openai.com/oauth/token': { access_token: token, refresh_token: 'synthetic', expires_in: 3600 },
};

export async function checkChatGptLogin(program) {
  const home = fs.mkdtempSync(join(tmpdir(), 'jht-chatgpt-login-check-'));
  const before = { home: process.env.JHT_HOME, fetch: globalThis.fetch };
  const said = [];
  let problem;
  try {
    process.env.JHT_HOME = home;
    globalThis.fetch = async (url) => {
      const answer = ANSWERS[String(url)];
      if (!answer) throw new Error(`no invented answer for ${url}`);
      return new Response(JSON.stringify(answer), { status: 200, headers: { 'Content-Type': 'application/json' } });
    };
    const load = async () => { try { return await loadProvider(program); } catch (error) { problem = error; throw error; } };
    const { status } = await loginChatGpt({ load, method: 'device_code', session: '', input: { isTTY: false }, output: (line) => said.push(line) });
    if (problem) throw problem;
    if (!said.join('\n').includes(CODE)) throw new Error(`the sign-in never showed its code: ${said.join(' ')}`);
    const saved = JSON.parse(fs.readFileSync(join(home, '.pi', 'agent', 'auth.json'), 'utf8'));
    if (status !== 0 || saved.openai?.access !== token) throw new Error(`the credential was not saved: ${said.join(' ')}`);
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
