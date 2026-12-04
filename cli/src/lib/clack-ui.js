import './terminal-init.js';
import * as clack from '@clack/prompts';
import { ConfirmPrompt, MultiSelectPrompt, PasswordPrompt, SelectPrompt, TextPrompt } from '@clack/core';
import pc from 'picocolors';
import { usesUnicode } from './terminal-symbols.js';

// Render ASCII decoration at its source. Prompt labels, typed values, paths and errors
// are data: no stream hook or character replacement may touch them.
function header(prompt, message) {
  const mark = prompt.state === 'error' ? '!' : prompt.state === 'cancel' ? 'x' : '>';
  return `${mark} ${message}\n`;
}

function frame(prompt, message, body) {
  return `${header(prompt, message)}${body}\n${prompt.state === 'error' ? `! ${prompt.error}\n` : ''}`;
}

function page(prompt, render) {
  const size = Math.max(4, Math.min(12, (process.stdout.rows || 24) - 6));
  const start = Math.max(0, Math.min(prompt.cursor - size + 2, prompt.options.length - size));
  return [start > 0 ? '  ...' : '',
    ...prompt.options.slice(start, start + size).map((option, offset) => render(option, start + offset)),
    start + size < prompt.options.length ? '  ...' : ''].filter(Boolean).join('\n');
}

function asciiClack() {
  const write = (mark, message = '') => process.stdout.write(`${mark} ${message}\n`);
  const label = (option) => option.label ?? String(option.value);
  const finished = (prompt) => prompt.state === 'submit' || prompt.state === 'cancel';
  return {
    isCancel: clack.isCancel,
    intro: (message) => write('+', message),
    outro: (message) => write('-', message),
    cancel: (message) => write('x', message),
    note: (message, title = '') => { if (title) write('+', title); write('|', message); },
    log: {
      message: (message) => write('|', message),
      success: (message) => write('[x]', pc.green(message)),
      info: (message) => write('*', message),
      step: (message) => write('>', message),
      warn: (message) => write('!', message),
      error: (message) => write('x', message),
    },
    select: (params) => new SelectPrompt({ ...params, render() {
      const body = finished(this) ? label(this.options[this.cursor]) : page(this, (option, index) =>
        `${index === this.cursor ? '>' : ' '} ${label(option)}${option.hint ? ` (${option.hint})` : ''}`);
      return frame(this, params.message, body);
    } }).prompt(),
    multiselect: (params) => new MultiSelectPrompt({ ...params, render() {
      const body = finished(this)
        ? this.options.filter((option) => this.value.includes(option.value)).map(label).join(', ')
        : page(this, (option, index) => `${index === this.cursor ? '>' : ' '} ` +
          `[${this.value.includes(option.value) ? 'x' : ' '}] ${label(option)}${option.hint ? ` (${option.hint})` : ''}`);
      return frame(this, params.message, body);
    } }).prompt(),
    text: (params) => new TextPrompt({ ...params, render() {
      const value = String(this.value ?? '');
      const [cursor, ...after] = value.slice(this.cursor);
      const body = finished(this) ? value : value
        ? value.slice(0, this.cursor) + pc.inverse(cursor || ' ') + after.join('')
        : pc.dim(params.placeholder || '_');
      return frame(this, params.message, body);
    } }).prompt(),
    password: (params) => new PasswordPrompt({ ...params, mask: '*', render() {
      return frame(this, params.message, finished(this) ? this.masked : this.valueWithCursor);
    } }).prompt(),
    confirm: (params) => new ConfirmPrompt({ ...params, initialValue: params.initialValue ?? true, render() {
      const active = params.active ?? 'Yes', inactive = params.inactive ?? 'No';
      return frame(this, params.message, finished(this) ? (this.value ? active : inactive)
        : `${this.value ? '>' : ' '} ${active} / ${this.value ? ' ' : '>'} ${inactive}`);
    } }).prompt(),
    spinner: () => {
      let label = '';
      return {
        start: (message = '') => { label = message; write('-', message); },
        message: (message = '') => { label = message; write('-', message); },
        stop: (message = label) => write('[x]', message),
      };
    },
  };
}

export default usesUnicode() ? clack : asciiClack();
