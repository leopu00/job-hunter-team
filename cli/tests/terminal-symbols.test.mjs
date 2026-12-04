import assert from 'node:assert/strict';
import test from 'node:test';
import { spawnSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { stripVTControlCharacters } from 'node:util';
import { usesUnicode, asciiSymbols, terminalTemplate } from '../src/lib/terminal-symbols.js';
import { CHAT_COMMAND, WINDOWS_CHAT_COMMAND, setupOutro } from '../wizard/setup-outro.js';

test('unknown Windows consoles default to ASCII, recognized terminals keep Unicode, either can be forced', () => {
  for (const env of [{}, { CI: '1' }, { TERM: 'xterm-256color' }, { PSModulePath: 'PowerShell/7' }]) {
    assert.equal(usesUnicode(env, 'win32'), false);
    assert.equal(usesUnicode({ ...env, JHT_UNICODE: '1' }, 'win32'), true);
  }
  for (const env of [{ WT_SESSION: 'test' }, { TERM_PROGRAM: 'vscode' }, { TERM_PROGRAM: 'WezTerm' }]) {
    assert.equal(usesUnicode(env, 'win32'), true);
    assert.equal(usesUnicode({ ...env, JHT_UNICODE: '0' }, 'win32'), false);
  }
  assert.equal(usesUnicode({}, 'darwin'), true);
  assert.equal(usesUnicode({}, 'linux'), true);
  assert.equal(usesUnicode({ TERM: 'linux' }, 'linux'), false);
  assert.equal(usesUnicode({ JHT_TERMINAL_PLATFORM: 'win32' }), false);
  assert.equal(usesUnicode({ JHT_TERMINAL_PLATFORM: 'win32', JHT_UNICODE: '1' }), true);
});

test('ASCII decoration keeps accented translations and ANSI controls', () => {
  assert.equal(asciiSymbols('\x1b[32m✓ Caffè, déjà, költség\x1b[0m'), '\x1b[32m[x] Caffè, déjà, költség\x1b[0m');
  assert.equal(asciiSymbols('◆ ◇ │ ─ ◼'), '> - | - [x]');
  assert.equal(asciiSymbols('✏️⏱️🌙📅♾️'), '');
  assert.equal(asciiSymbols('⠋'), '*');
  assert.equal(asciiSymbols('—–◐◑◒◓'), '--****');
});

test('ASCII changes only catalog templates, without installing stream hooks', async () => {
  const write = process.stdout.write;
  const { say } = await import('../src/lib/texts.js');
  const { tf, tfIn } = await import('../wizard/i18n.js');
  const { statusLine, table, stripAnsi } = await import('../src/lib/ui.js');
  const before = process.env.JHT_UNICODE;
  process.env.JHT_UNICODE = '0';
  try {
    const data = 'CV—2026-📅.pdf ✓ ♾️';
    assert.equal(terminalTemplate('✓ Caffè'), '[x] Caffè');
    assert.equal(terminalTemplate('✓ Caffè', { JHT_UNICODE: '0' }, ['--json']), '✓ Caffè');
    assert.ok(say('error.help_command', { path: data }, 'en').includes(data));
    assert.ok(tf('wizard.release.not_offered', data).includes(data));
    assert.ok(tfIn('it', 'wizard.release.not_offered', data).includes(data));
    assert.equal(stripAnsi(statusLine('ok', data)), `  + ${data}`);
    const tabular = stripAnsi(table([{ label: 'File' }], [[data]]));
    assert.ok(tabular.includes(data));
    assert.doesNotMatch(tabular, /─/u);
    assert.equal(process.stdout.write, write);
  } finally {
    if (before === undefined) delete process.env.JHT_UNICODE;
    else process.env.JHT_UNICODE = before;
  }
});

test('real clack rendering through a fake console: prompts, notes, spinner, success and cancellation', () => {
  const script = `
    import { PassThrough } from 'node:stream';
    import { syncBuiltinESMExports } from 'node:module';
    Object.defineProperty(process, 'platform', { value: process.env.TEST_CONSOLE_PLATFORM });
    const input = new PassThrough(); input.isTTY = true; input.setRawMode = () => {};
    Object.defineProperty(process, 'stdin', { value: input });
    syncBuiltinESMExports();
    Object.defineProperty(process.stdout, 'isTTY', { value: true });
    Object.defineProperty(process.stdout, 'columns', { value: 80 });
    Object.defineProperty(process.stdout, 'rows', { value: 24 });
    await import('./src/lib/terminal-init.js');
    const { createClackPrompter } = await import('./wizard/clack-prompter.js');
    const { default: ui } = await import('./src/lib/clack-ui.js');
    const { t } = await import('./wizard/i18n.js');
    const p = createClackPrompter();
    await p.intro('Setup');
    await p.note(t('wizard.budget.none'), 'Choices');
    const select = p.select({ message: 'Budget', options: [{ value: 'daily', label: t('wizard.workhours.night') }] });
    setTimeout(() => input.write('\\r'), 30);
    if (await select !== 'daily') throw new Error('selection changed');
    const spin = p.progress('Working');
    await new Promise(resolve => setTimeout(resolve, 100)); spin.stop('Ready');
    await p.success('Saved'); await p.outro('Done'); ui.cancel('Cancelled');
  `;
  for (const platform of ['win32', 'darwin']) for (const mode of ['0', '1']) {
    const result = spawnSync(process.execPath, ['--input-type=module', '-e', script], {
      cwd: new URL('../', import.meta.url), env: { ...process.env, TEST_CONSOLE_PLATFORM: platform, JHT_UNICODE: mode, JHT_LANG: 'en' },
      encoding: 'utf8', timeout: 10000,
    });
    assert.equal(result.status, 0, result.stderr);
    const output = stripVTControlCharacters(result.stdout);
    assert.match(output, /Saved/);
    assert.match(output, /Cancelled/);
    if (mode === '0') {
      assert.doesNotMatch(output, /[^\x00-\x7f]/u);
      assert.match(output, /\[x\] Saved/);
    } else {
      assert.match(output, /🌙/u);
      assert.match(output, /Saved/u);
      assert.match(output, /│/u, 'forced Unicode also reaches clack framing');
    }
  }
});

test('ASCII prompt decoration preserves Unicode labels, typed paths, values and cancellation; passwords stay hidden', () => {
  const script = `
    import assert from 'node:assert/strict';
    import { PassThrough } from 'node:stream';
    import { syncBuiltinESMExports } from 'node:module';
    const input = new PassThrough(); input.isTTY = true; input.setRawMode = () => {};
    Object.defineProperty(process, 'stdin', { value: input }); syncBuiltinESMExports();
    Object.defineProperty(process.stdout, 'isTTY', { value: true });
    const { createClackPrompter } = await import('./wizard/clack-prompter.js');
    const p = createClackPrompter();
    const path = 'CV—2026-📅.pdf', value = 'Caffè ✓ — ♾️';
    await p.note(path, value);
    const text = p.text({ message: 'Path' });
    setTimeout(() => input.write(path + '\\x1b[D'.repeat(5) + '\\x1b[C'.repeat(5) + '\\r'), 30);
    assert.equal(await text, path);
    const select = p.select({ message: value, options: [{ value, label: path, hint: value }] });
    setTimeout(() => input.write('\\r'), 30); assert.equal(await select, value);
    const multi = p.multiselect({ message: 'Files', options: [{ value, label: path }] });
    setTimeout(() => input.write(' \\r'), 30); assert.deepEqual(await multi, [value]);
    const confirm = p.confirm({ message: 'Keep', active: value });
    setTimeout(() => input.write('\\r'), 30); assert.equal(await confirm, true);
    const secret = p.password({ message: 'Secret' });
    setTimeout(() => input.write('test-input\\r'), 30);
    assert.equal(await secret, 'test-input');
    const cancelled = p.text({ message: 'Cancel' });
    setTimeout(() => input.write('\\x03'), 30);
    await assert.rejects(cancelled, { name: 'WizardCancelledError' });
  `;
  const result = spawnSync(process.execPath, ['--input-type=module', '-e', script], {
    cwd: new URL('../', import.meta.url), encoding: 'utf8', timeout: 10000,
    env: { ...process.env, JHT_UNICODE: '0', JHT_LANG: 'en' },
  });
  assert.equal(result.status, 0, result.stderr);
  assert.ok(result.stdout.includes('CV—2026-📅.pdf'));
  assert.ok(result.stdout.includes('Caffè ✓ — ♾️'));
  assert.ok(!result.stdout.includes('test-input'));
  assert.doesNotMatch(result.stdout, /\ufffd/u, 'moving the cursor must not split an emoji');
});

test('all final setup messages in every language offer a PATH reload before chat on Windows', () => {
  for (const lang of ['en', 'it', 'de', 'es', 'fr', 'hu', 'pt']) {
    const texts = JSON.parse(readFileSync(new URL(`../../shared/locales/${lang}.json`, import.meta.url), 'utf8'));
    for (const key of ['wizard.outro_done', 'wizard.outro_done_running', 'wizard.outro_no_credit']) {
      const windows = setupOutro(texts[key], 'win32');
      assert.ok(windows.includes(WINDOWS_CHAT_COMMAND), `${lang} ${key}`);
      if (texts[key].includes(CHAT_COMMAND)) {
        assert.equal(windows.replace(WINDOWS_CHAT_COMMAND, CHAT_COMMAND), texts[key]);
      } else {
        assert.equal(windows, `${texts[key]}\n  ${WINDOWS_CHAT_COMMAND}`);
      }
      assert.equal(setupOutro(texts[key], 'linux'), texts[key]);
      assert.equal(setupOutro(texts[key], 'darwin'), texts[key]);
    }
  }
});

test('the host metadata wins over the Linux container platform for the setup outro', () => {
  const result = spawnSync(process.execPath, ['--input-type=module', '-e', `
    import { setupOutro } from './wizard/setup-outro.js';
    console.log(setupOutro('Answer: jht team chat assistente'));
  `], { cwd: new URL('../', import.meta.url), env: { ...process.env, JHT_TERMINAL_PLATFORM: 'win32' }, encoding: 'utf8' });
  assert.equal(result.status, 0, result.stderr);
  assert.equal(result.stdout.trim(), `Answer: ${WINDOWS_CHAT_COMMAND}`);
});
