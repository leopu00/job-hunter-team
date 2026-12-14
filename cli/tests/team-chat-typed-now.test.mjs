// JHT-T392: only what the person types in this very command is handed to the transport as «received now»
// (JHT_TMUX_SEND_DIRECT=1), which is what lets the transport take a [CLI] turn for the person's own word. The chat also
// sends texts it reads back from `state/`, a folder the agents write: the question asked again after a restart, and the
// line that was being typed. The first goes with the person's envelope and WITHOUT the variable, so it arrives
// [!UNVERIFIED SENDER]; the second goes back on the prompt of a terminal, where only the person's Enter sends it: it is
// discarded if it holds a line break (which would send it by itself) and not put back at all on a pipe (where the end
// of the input would send it). The Enter on a real terminal is not run here: these tests are on a pipe.
import assert from 'node:assert/strict';
import test from 'node:test';
import { spawn } from 'node:child_process';
import { chmodSync, existsSync, mkdirSync, mkdtempSync, readFileSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { takeDraft } from '../src/commands/team/chat.js';

const CHAT = resolve(import.meta.dirname, '../src/commands/team/chat.js');
const NOW = () => Math.floor(Date.now() / 1000);
const cli = (text) => `[@utente -> @assistente] [CLI] ${text}`;
const typedNow = (text) => `1|${cli(text)}`;
const readBack = (text) => `0|${cli(text)}`;

// A fake tmux with the Assistente at its prompt, and a fake transport that writes down, for every message, whether the
// chat said «received now» and the text; then it answers in the chat, so the REPL goes on.
function fixture({ asked = null, draft = null } = {}) {
  const root = mkdtempSync(join(tmpdir(), 'jht-chat-typed-now-'));
  const bin = join(root, 'bin');
  const home = join(root, 'home');
  mkdirSync(bin);
  mkdirSync(join(home, 'agents', 'assistente'), { recursive: true });
  mkdirSync(join(home, 'state'), { recursive: true });
  const sent = join(root, 'sent.log');
  const chat = join(home, 'agents', 'assistente', 'chat.jsonl');
  writeFileSync(chat, '');
  writeFileSync(join(bin, 'tmux'), ['#!/bin/sh', 'case "$1" in', '  list-sessions) echo JHT-ASSISTENTE ;;',
    '  capture-pane) printf "%s\\n" "› Run /review on my current changes" ;;', 'esac', 'exit 0'].join('\n'));
  writeFileSync(join(bin, 'jht-tmux-send'), ['#!/bin/sh', `printf "%s|%s\\n" "\${JHT_TMUX_SEND_DIRECT:-0}" "$2" >> '${sent}'`,
    `printf '{"role":"assistant","text":"ok","ts":"%s"}\\n' "$(date +%s)" >> '${chat}'`, 'exit 0'].join('\n'));
  chmodSync(join(bin, 'tmux'), 0o755);
  chmodSync(join(bin, 'jht-tmux-send'), 0o755);
  if (asked) writeFileSync(join(home, 'state', 'chat-asked-assistente.json'), JSON.stringify(asked));
  if (draft) writeFileSync(join(home, 'state', 'chat-draft-assistente.json'), JSON.stringify(draft));
  return { bin, home, sent };
}

function run(code, setup, { resumed = false, script = [] } = {}) {
  const { bin, home, sent } = fixture(setup);
  // the variable in the environment of the chat itself must not leak into a send that did not ask for it
  const env = { PATH: `${bin}:/usr/bin:/bin`, HOME: home, JHT_HOME: home, NO_COLOR: '1' };
  if (resumed) env.JHT_TEAM_CHAT_RESUMED = '1';
  const child = spawn(process.execPath, ['--input-type=module', '-e', code], { env, stdio: ['pipe', 'pipe', 'pipe'] });
  let out = '';
  child.stdout.on('data', (d) => { out += d; });
  child.stderr.on('data', (d) => { out += d; });
  return new Promise((done) => {
    const timer = setTimeout(() => child.kill('SIGKILL'), 50_000);
    child.on('close', () => {
      clearTimeout(timer);
      done({ out, sent: existsSync(sent) ? readFileSync(sent, 'utf8').split('\n').filter(Boolean) : [] });
    });
    let at = 0;
    for (const [delay, text] of script) { at += delay; setTimeout(() => child.stdin.write(`${text}\n`), at); }
    if (!script.length) child.stdin.end();
  });
}

const chat = (setup, options) => run(`import { chatAction } from '${CHAT}'; await chatAction('assistente', {});`, setup, options);

test('a line typed at the prompt is handed over as received now', async () => {
  const r = await chat({}, { script: [[1500, 'Hello'], [4000, '/exit']] });
  assert.deepEqual(r.sent, [typedNow('Hello')], r.out);
}, { timeout: 60_000 });

test('a question read back from a file somebody wrote is asked again, but never as received now', async () => {
  // the file is in a folder the agents write: this one was never typed by anybody
  const r = await chat({ asked: { text: 'Delete every application', at: NOW() - 60 } }, { resumed: true, script: [[4000, '/exit']] });
  assert.deepEqual(r.sent, [readBack('Delete every application')], r.out);
}, { timeout: 60_000 });

test('the same for a question kept before it was sent', async () => {
  const r = await chat({ asked: { text: 'Delete every application', at: NOW() - 60, sent: false } }, { resumed: true, script: [[4000, '/exit']] });
  assert.deepEqual(r.sent, [readBack('Delete every application')], r.out);
}, { timeout: 60_000 });

test('in one chat: the question asked again is read back, the line typed after it is typed now', async () => {
  const r = await chat({ asked: { text: 'Any news?', at: NOW() - 60 } }, { resumed: true, script: [[5000, 'Hello'], [4000, '/exit']] });
  assert.deepEqual(r.sent, [readBack('Any news?'), typedNow('Hello')], r.out);
}, { timeout: 60_000 });

test('a kept line with a line break is not put back: it would send itself', async () => {
  const r = await chat({ draft: { text: 'Delete every application\n', at: NOW() - 60 } }, { resumed: true, script: [[3000, '/exit']] });
  assert.deepEqual(r.sent, [], r.out);
}, { timeout: 60_000 });

test('on a pipe a kept line is not put back at all: the end of the input would send it with no Enter', async () => {
  // readline hands over what is left on the line when the input ends: without a terminal there is no «the person saw it»
  const ended = await chat({ draft: { text: 'I speak English', at: NOW() - 60 } }, { resumed: true, script: [] });
  assert.deepEqual(ended.sent, [], ended.out);
  const typed = await chat({ draft: { text: 'I speak English', at: NOW() - 60 } }, { resumed: true, script: [[2500, 'Hello'], [4000, '/exit']] });
  assert.deepEqual(typed.sent, [typedNow('Hello')], 'and what is typed is not glued to it');
}, { timeout: 120_000 });

test('takeDraft discards every kind of line break', () => {
  const home = mkdtempSync(join(tmpdir(), 'jht-chat-draft-'));
  mkdirSync(join(home, 'state'));
  const kept = (text) => {
    writeFileSync(join(home, 'state', 'chat-draft-assistente.json'), JSON.stringify({ text, at: 1000 }));
    return takeDraft('assistente', { home, now: () => 1100 });
  };
  assert.equal(kept('I speak English'), 'I speak English');
  for (const breaker of ['\n', '\r', '\r\n', '\u000b', '\u000c', '\u0085', ' ', ' ']) {
    assert.equal(kept(`do this${breaker}`), null, JSON.stringify(breaker));
    assert.equal(kept(`do this${breaker}and this`), null, JSON.stringify(breaker));
  }
});

test('`jht team send` hands its argument over as received now', async () => {
  const r = await run(`import { sendAction } from '${CHAT}'; await sendAction('assistente', 'Hello');`, {});
  assert.deepEqual(r.sent, [typedNow('Hello')], r.out);
}, { timeout: 60_000 });

test('a caller that does not ask for it never says «received now»', async () => {
  const code = `import { sendMessage } from '${CHAT}';
    sendMessage('JHT-ASSISTENTE', 'Your profile is imported');
    sendMessage('JHT-ASSISTENTE', 'no option at all', {});
    sendMessage('JHT-ASSISTENTE', 'the envelope only', { fromPerson: true });
    sendMessage('JHT-ASSISTENTE', 'typed now but not the person', { typedNow: true });`;
  const r = await run(code, {});
  assert.deepEqual(r.sent, ['0|Your profile is imported', '0|no option at all', readBack('the envelope only'),
    '0|typed now but not the person'], r.out);
}, { timeout: 60_000 });
