// Definizione agenti e utility condivise per i comandi team
import { execSync } from 'node:child_process';
import { existsSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import {
  JHT_HOME,
  JHT_CONFIG_PATH,
  JHT_DB_PATH,
  JHT_AGENTS_DIR,
  JHT_USER_DIR,
} from '../../jht-paths.js';
import { containerRunning, listContainerSessions } from '../../utils/container-proxy.js';
import { usesPi } from '../../../../shared/runtime/agent-harness.js';
import { roleCatalog } from '../../../../shared/i18n/role-names.js';

const __filename = fileURLToPath(import.meta.url);
const __dirname = dirname(__filename);

// Re-export costanti per gli altri moduli team
export { JHT_HOME, JHT_CONFIG_PATH, JHT_DB_PATH, JHT_AGENTS_DIR, JHT_USER_DIR };

export const AGENTS = [
  { role: 'capitano',       prefix: 'CAPITANO',       multi: false, effort: 'high',   desc: 'Coordinates the Job Hunter pipeline' },
  { role: 'scout',      prefix: 'SCOUT',      multi: true,  effort: 'high',   desc: 'Finds job opportunities' },
  { role: 'analista',   prefix: 'ANALISTA',    multi: true,  effort: 'high',   desc: 'Analyzes job descriptions and companies' },
  { role: 'scorer',     prefix: 'SCORER',      multi: true,  effort: 'medium', desc: 'Calculates match scores' },
  { role: 'scrittore',  prefix: 'SCRITTORE',   multi: true,  effort: 'high',   desc: 'Writes CVs and cover letters' },
  { role: 'critico',    prefix: 'CRITICO',     multi: false, effort: 'high',   desc: 'Reviews CV quality' },
  { role: 'assistente', prefix: 'ASSISTENTE',  multi: false, effort: 'medium', desc: 'Helps the user navigate the platform' },
  { role: 'mentor',     prefix: 'MENTOR',      multi: false, effort: 'medium', desc: 'Provides weekly strategic guidance' },
  { role: 'sentinella', prefix: 'SENTINELLA',  multi: false, effort: 'medium', desc: 'Monitors rate limits, system health, and bridges' },
];

// Nota: il monitoraggio rate-limit e' gestito dal bridge Python
// (.launcher/sentinel-bridge.py), non da un agente LLM. Il bridge viene
// spawnato automaticamente con il Capitano da start-agent.sh.
export const DEFAULT_TEAM = ['capitano', 'scout:1', 'analista:1', 'scorer:1', 'scrittore:1', 'critico'];

// Colori: firma invariata (`c.green(s) -> string`), implementazione delegata a
// picocolors via ../_colors.js — cosi' i 4 moduli team che importano `c` da qui
// smettono di emettere ANSI quando l'output non e' un terminale.
export { c } from '../_colors.js';

export function tmuxAvailable() {
  try { execSync('command -v tmux', { stdio: 'ignore' }); return true; }
  catch { return false; }
}

// La CLI che guida gli agenti e' quella del provider attivo; senza provider non
// ce n'e' una "di default": chi non ha scelto non ha la CLI di nessuno.
const PROVIDER_CLI = Object.freeze({ openai: 'codex', codex: 'codex', anthropic: 'claude', claude: 'claude', kimi: 'kimi', moonshot: 'kimi' });

// ...salvo che il config scelga l'harness pi (`jht setup`, `jht providers harness`): allora e' pi, anche per i provider
// che girano SOLO su pi con la chiave API (glm, e kimi): non hanno una CLI loro, quella di Z.ai non esiste.
// usesPi() e' vero solo con un provider che pi regge, quindi e' la stessa lista del setup e del launcher.
export function providerCli(config) {
  if (usesPi(config)) return 'pi';
  const id = typeof config?.active_provider === 'string' ? config.active_provider.trim().toLowerCase() : '';
  return PROVIDER_CLI[id] ?? null;
}


export function cliAvailable(bin) {
  if (!/^[a-z]+$/.test(bin)) return false;
  try { execSync(`command -v ${bin}`, { stdio: 'ignore' }); return true; }
  catch { return false; }
}

/**
 * Sorgente delle sessioni tmux:
 *   - container 'jht' up → tmux dentro container (i nomi NON hanno prefisso JHT-;
 *     il .launcher/start-agent.sh crea sessioni come CAPITANO, SCOUT-1, SENTINELLA)
 *   - altrimenti → tmux host, modalita' legacy (prefix JHT-)
 */
export function usingContainer() {
  return containerRunning();
}

export function getActiveSessions() {
  if (usingContainer()) {
    return listContainerSessions();
  }
  try {
    const out = execSync('tmux list-sessions -F "#{session_name}" 2>/dev/null', { encoding: 'utf8' });
    return out.trim().split('\n').filter(Boolean);
  } catch { return []; }
}

export function sessionName(role, instance) {
  const agent = AGENTS.find((a) => a.role === role);
  if (!agent) return null;
  // Container mode: CAPITANO / SCOUT-1. Legacy host: JHT-CAPITANO / JHT-SCOUT-1.
  const prefix = usingContainer() ? agent.prefix : `JHT-${agent.prefix}`;
  if (agent.multi && instance) return `${prefix}-${instance}`;
  return prefix;
}

/** Matcher universale (accetta entrambi i pattern, container e host). */
export function isAgentSession(name, agent) {
  const p = agent.prefix;
  return (
    name === p || name.startsWith(`${p}-`) ||
    name === `JHT-${p}` || name.startsWith(`JHT-${p}-`)
  );
}

export function isSessionActive(name) {
  return getActiveSessions().includes(name);
}

const plainName = (text) => String(text).normalize('NFD').replace(/\p{M}/gu, '').toLowerCase();

/** The role behind a name: its id, or the name the person reads for it in any of the seven languages («assistant», «kapitány»). */
function roleOfName(name) {
  if (AGENTS.some((a) => a.role === name)) return name;
  const names = roleCatalog();
  return AGENTS.find((a) => Object.values(names[a.role] ?? {}).some((shown) => plainName(shown) === name))?.role ?? null;
}

export function parseAgentArg(arg) {
  const match = plainName(arg).match(/^([a-z]+)[-:]?(\d+)?$/);
  if (!match) return null;
  const [, name, inst] = match;
  const role = roleOfName(name);
  const agent = AGENTS.find((a) => a.role === role);
  if (!agent) return null;
  return { role, instance: agent.multi ? (inst || '1') : null };
}

export function resolveConfig() {
  let dir = __dirname;
  for (let i = 0; i < 6; i++) {
    dir = dirname(dir);
    if (existsSync(join(dir, '.launcher', 'config.sh'))) {
      return { repoRoot: dir, launcherDir: join(dir, '.launcher') };
    }
  }
  return { repoRoot: null, launcherDir: null };
}

/** Cartella nascosta dove girano gli agenti */
export function getAgentDir(role, instance) {
  const sub = instance ? `${role}-${instance}` : role;
  return join(JHT_AGENTS_DIR, sub);
}
