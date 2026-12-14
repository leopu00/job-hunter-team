// `jht setup` and a ChatGPT sign-in that did not finish (JHT-T365): cancelled, or refused by OpenAI. The setup asks whether to try
// again, with a new link; «no» (and Ctrl+C on that question) leaves with the answers saved and says how to go on.
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import test from 'node:test';
import { runPiLoginStep } from '../wizard/pi-login.js';
import { WizardCancelledError } from '../wizard/prompts.js';

const ROOT = resolve(import.meta.dirname, '../..');
const PATH = '/synthetic/.pi/agent/auth.json';
const CANCELLED = { status: 130 };
const REFUSED = { status: 1 };
const DONE = { status: 0 };

/** The step with a sign-in that ends as `results` say, one after the other, and a person who answers `answers`. */
async function step({ results, answers = [], interactive = true, provider = 'openai' }) {
  const asked = [], models = [];
  let signedIn = false;
  const prompter = {
    note: async () => {},
    confirm: async (params) => {
      asked.push(params);
      const answer = answers.shift();
      if (answer instanceof Error) throw answer;
      return answer;
    },
  };
  const found = await runPiLoginStep({
    prompter, t: (key) => key, tf: (key) => key, provider, model: 'a-model', interactive,
    login: async ({ model }) => {
      models.push(model);
      const result = results.shift();
      signedIn = result.status === 0;
      return result;
    },
    find: () => (signedIn ? PATH : null),
  });
  return { found, asked, models };
}

for (const [name, result] of [['cancelled', CANCELLED], ['refused', REFUSED]]) {
  test(`a sign-in ${name} is tried again, with another sign-in, when the person says yes`, async () => {
    const { found, asked, models } = await step({ results: [result, DONE], answers: [true] });
    assert.equal(found, PATH);
    assert.deepEqual(models, ['a-model', 'a-model']);
    assert.equal(asked.length, 1);
    assert.equal(asked[0].message, 'wizard.oauth.retry_prompt');
    assert.equal(asked[0].active, 'wizard.oauth.retry_yes');
    assert.equal(asked[0].inactive, 'wizard.oauth.retry_no');
  });

  test(`a sign-in ${name} ends the step when the person says no`, async () => {
    const { found, asked, models } = await step({ results: [result], answers: [false] });
    assert.equal(found, null);
    assert.equal(asked.length, 1);
    assert.equal(models.length, 1);
  });
}

test('it asks again every time, as long as the person says yes', async () => {
  const { found, models } = await step({ results: [CANCELLED, REFUSED, CANCELLED, DONE], answers: [true, true, true] });
  assert.equal(found, PATH);
  assert.equal(models.length, 4);
});

test('Ctrl+C on the question is a no: a cancelled setup would take back the answers already saved', async () => {
  const { found } = await step({ results: [CANCELLED], answers: [new WizardCancelledError()] });
  assert.equal(found, null);
  await assert.rejects(step({ results: [CANCELLED], answers: [new Error('something else')] }), /something else/);
});

test('with nobody at the terminal nothing is asked', async () => {
  const { found, asked, models } = await step({ results: [CANCELLED], interactive: false });
  assert.equal(found, null);
  assert.deepEqual([asked.length, models.length], [0, 1]);
});

test('a sign-in that went well asks nothing', async () => {
  assert.equal((await step({ results: [DONE] })).asked.length, 0);
});

test('the words are there in the seven languages, and the last one names the choice that keeps the answers', () => {
  for (const lang of ['it', 'en', 'de', 'fr', 'es', 'hu', 'pt']) {
    const texts = JSON.parse(readFileSync(resolve(ROOT, `shared/locales/${lang}.json`), 'utf8'));
    for (const key of ['retry_prompt', 'retry_yes', 'retry_no']) assert.ok(texts[`wizard.oauth.${key}`]?.trim(), `${lang} ${key}`);
    const aborted = texts['wizard.oauth.aborted'];
    assert.ok(aborted.includes('jht setup') && aborted.includes(texts['wizard.config_action_keep']), `${lang}: ${aborted}`);
  }
});

// The real sign-in and the real prompter in a terminal: the hidden line of the sign-in is closed by Ctrl+C, and the question after it
// must still read the keyboard. The provider is a stand-in that gives a new link each time.
const TERMINAL = String.raw`
import fcntl, os, pty, select, struct, sys, termios, time
pid, fd = pty.fork()
if pid == 0:
    fcntl.ioctl(0, termios.TIOCSWINSZ, struct.pack('HHHH', 40, 120, 0, 0))
    os.execvp('node', ['node', '--input-type=module', '-e', os.environ['SCRIPT']])
seen = b''
def until(mark, limit=30):
    global seen
    end = time.time() + limit
    while mark not in seen:
        if time.time() > end: sys.stdout.buffer.write(b'TIMEOUT waiting for ' + mark + b'\n' + seen); sys.exit(1)
        if select.select([fd], [], [], 0.2)[0]:
            try: seen += os.read(fd, 65536)
            except OSError: break
    at = seen.find(mark); seen = seen[at + len(mark):] if at >= 0 else seen
until(b'LINK-1'); until(b'READY'); time.sleep(0.5); os.write(fd, b'\x03')
until(os.environ['ASK'].encode()); time.sleep(0.5); os.write(fd, b'\r')
until(b'LINK-2'); until(b'READY'); time.sleep(0.5); os.write(fd, b'\x03')
until(os.environ['ASK'].encode()); time.sleep(0.5); os.write(fd, b'\x03')
until(b'ENDED null')
os.waitpid(pid, 0)
print('OK')
`;

test('in a real terminal: Ctrl+C at the sign-in, Enter for a new link, Ctrl+C twice to leave', { skip: process.platform === 'win32' || spawnSync('python3', ['-c', 'import pty']).status !== 0 }, () => {
  const script = `
    import { mkdtempSync, rmSync } from 'node:fs';
    import { tmpdir } from 'node:os';
    import { join } from 'node:path';
    const home = mkdtempSync(join(tmpdir(), 'jht-retry-'));
    process.env.JHT_HOME = home;
    const { runPiLoginStep } = await import(${JSON.stringify(resolve(ROOT, 'cli/wizard/pi-login.js'))});
    const { createClackPrompter } = await import(${JSON.stringify(resolve(ROOT, 'cli/wizard/clack-prompter.js'))});
    const { t, tf } = await import(${JSON.stringify(resolve(ROOT, 'cli/wizard/i18n.js'))});
    const { loginChatGpt } = await import(${JSON.stringify(resolve(ROOT, 'cli/src/auth/chatgpt-login.js'))});
    let n = 0;
    const load = async () => ({ store: {}, oauth: { async login(interaction) {
      console.log('LINK-' + (++n));
      setTimeout(() => console.log('READY'), 300);
      return interaction.prompt({ type: 'manual_code' });
    } } });
    const found = await runPiLoginStep({ prompter: createClackPrompter(), t, tf, provider: 'openai', model: 'm', find: () => null,
      login: (options) => loginChatGpt({ ...options, load, method: 'paste', session: undefined }) });
    console.log('ENDED ' + found);
    rmSync(home, { recursive: true, force: true });
    process.exit(0);
  `;
  const texts = JSON.parse(readFileSync(resolve(ROOT, 'shared/locales/en.json'), 'utf8'));
  const env = { ...process.env, SCRIPT: script, ASK: texts['wizard.oauth.retry_prompt'] || 'retry_prompt', JHT_LANG: 'en', JHT_COMMAND_LANG: 'en', TERM: 'xterm' };
  delete env.JHT_CHATGPT_LOGIN_SESSION; delete env.CI;
  const done = spawnSync('python3', ['-c', TERMINAL], { encoding: 'utf8', env, cwd: ROOT, timeout: 150_000 });
  assert.equal(done.stdout.trim().split('\n').pop(), 'OK', done.stdout + done.stderr);
});
