/** Conservative font capability heuristic: a console cannot report its supported glyphs.
 * JHT_UNICODE=0 selects ASCII, JHT_UNICODE=1 keeps Unicode even with an unknown font.
 */
export function usesUnicode(env = process.env, platform = env.JHT_TERMINAL_PLATFORM || process.platform) {
  if (env.JHT_UNICODE === '0') return false;
  if (env.JHT_UNICODE === '1') return true;
  if (platform !== 'win32') return env.TERM !== 'linux' && env.TERM !== 'dumb';
  return Boolean(env.WT_SESSION || env.TERM_PROGRAM === 'vscode' ||
    env.TERM_PROGRAM === 'WezTerm' || env.TERMINAL_EMULATOR === 'JetBrains-JediTerm');
}

const SYMBOLS = {
  '◆': '>', '◇': '-', '■': 'x', '▲': '!', '●': '>', '○': ' ',
  '□': '[ ]', '◻': '[ ]', '◼': '[x]', '▪': '*', '•': '*',
  '✓': '[x]', '✔': '[x]', '✗': '[!]', '✘': '[!]', '✏': '',
  '♾': '', '∞': 'unlimited', '→': '->', '←': '<-', '…': '...', '—': '-', '–': '-',
  '◐': '*', '◑': '*', '◒': '*', '◓': '*',
  '─': '-', '━': '-', '│': '|', '┃': '|', '┌': '+', '┐': '+',
  '└': '+', '┘': '+', '├': '+', '┤': '+', '┬': '+', '┴': '+',
  '┼': '+', '╭': '+', '╮': '+', '╰': '+', '╯': '+',
};

/** Preserve translated letters and ANSI controls; replace decoration only. */
export function asciiSymbols(value) {
  return String(value).replace(/[◆◇■▲●○□◻◼▪•✓✔✗✘✏♾∞→←…—–◐◑◒◓─━│┃┌┐└┘├┤┬┴┼╭╮╰╯]/gu,
    (symbol) => SYMBOLS[symbol])
    .replace(/[\u2800-\u28ff]/gu, '*')
    .replace(/\p{Extended_Pictographic}(?:\u200d\p{Extended_Pictographic})*/gu, '')
    .replace(/[\ufe0e\ufe0f\u200d]|\p{Emoji_Modifier}/gu, '');
}

/** Catalog templates only, BEFORE interpolation. Never pass data or rendered output here.
 * Explicit ASCII also works over the wrapper's non-TTY help transport.
 */
export function usesAsciiPresentation(env = process.env, argv = process.argv, stream = process.stdout) {
  return !usesUnicode(env) && !argv.some((arg) => /^--json(?:=|$)/.test(arg)) &&
    (env.JHT_UNICODE === '0' || Boolean(stream?.isTTY));
}

export function terminalTemplate(template, env = process.env, argv = process.argv) {
  return usesAsciiPresentation(env, argv) ? asciiSymbols(template) : template;
}
