import { join } from 'node:path';
import { JHT_HOME } from '../jht-paths.js';
import { readRegularFileText } from './secure-config-io.js';

export function noteHeldIds(home = JHT_HOME) {
  try {
    const raw = JSON.parse(readRegularFileText(join(home, 'state', 'analysis-note-refusals.json'), { maxBytes: 65536 }));
    if (!raw || typeof raw !== 'object' || Array.isArray(raw)) return [];
    return Object.entries(raw).filter(([id,row]) => /^[1-9][0-9]*$/.test(id) && Number.isSafeInteger(Number(id))
      && row && row.refusals === 3).map(([id]) => Number(id)).sort((a,b) => a-b);
  } catch { return []; }
}
