// The line the Assistente says by itself after the switch of the tools («I'm back»: shared/skills/assistant_welcome.py, no call of
// the model). It is written as the agent's, but it answers nothing the person asked (JHT-T346).
import { readdirSync, readFileSync } from 'node:fs';

const LOCALES = new URL('../../../shared/locales/', import.meta.url);
const KEYS = ['welcome.assistente_back', 'welcome.assistente_back_paused'];
let lines = null;

/** The line in every language (the one of the chat may have changed since). Catalogs that cannot be read give none. */
function backLines() {
  if (lines) return lines;
  lines = new Set();
  try {
    for (const name of readdirSync(LOCALES).filter((file) => file.endsWith('.json'))) {
      const catalog = JSON.parse(readFileSync(new URL(name, LOCALES), 'utf8'));
      for (const key of KEYS) if (typeof catalog[key] === 'string') lines.add(catalog[key].trim());
    }
  } catch {
    /* as before: the line counts as any other of the agent */
  }
  return lines;
}

export function isBackLine(text) {
  return typeof text === 'string' && backLines().has(text.trim());
}
