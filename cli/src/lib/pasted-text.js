/**
 * A text pasted in the chat of the terminal (the CV, above all) is one text, not one message for each of its lines.
 *
 * A terminal in «bracketed paste» mode says where a paste begins and where it ends, and readline turns the two marks into the
 * keypresses `paste-start` and `paste-end`. The lines that end inside a paste are held; the Enter the person presses after it
 * hands out all of them as one text. A terminal without that mode behaves as before, line by line.
 */
const PASTE_ON = '\x1b[?2004h';
const PASTE_OFF = '\x1b[?2004l';

/** `take(line)` gives what the line is worth: null while a paste is in progress, the whole pasted text at the Enter after it. */
export function createPasteCollector(input, { onPasted = () => {} } = {}) {
  let inside = false;
  let held = [];
  input.on('keypress', (_text, key) => {
    if (key?.name === 'paste-start') inside = true;
    else if (key?.name === 'paste-end') {
      inside = false;
      if (held.length) onPasted(held.length);
    }
  });
  return {
    take(line) {
      if (inside) { held.push(line); return null; }
      if (!held.length) return line;
      const text = [...held, line].join('\n');
      held = [];
      return text;
    },
  };
}

/** Asks the terminal to mark the pastes; gives back what puts it as it was (also when the program ends by itself). */
export function markPastes(output) {
  if (!output.isTTY) return () => {};
  output.write(PASTE_ON);
  let on = true;
  const off = () => { if (on) { on = false; output.write(PASTE_OFF); } };
  process.once('exit', off);
  return () => { process.removeListener('exit', off); off(); };
}

/** The name of the file a long text is saved under, among the person's documents. */
export function pastedFileName(now = new Date()) {
  const two = (n) => String(n).padStart(2, '0');
  return `pasted-text-${now.getFullYear()}${two(now.getMonth() + 1)}${two(now.getDate())}-${two(now.getHours())}${two(now.getMinutes())}${two(now.getSeconds())}.txt`;
}

/** The path of a document of the container as the person finds it on the computer. */
export function documentOnTheComputer(path) {
  return String(path).replace(/^\/jht_user\//, '~/Documents/Job Hunter Team/');
}
