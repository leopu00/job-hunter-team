import { rm, lstat, readdir, writeFile } from 'node:fs/promises'
import { join } from 'node:path'
import clack from '../lib/clack-ui.js'
import pc from 'picocolors'
import { JHT_HOME } from '../jht-paths.js';
import { say, textLanguage } from '../lib/texts.js'
import { holdHomeWriters, inTeamContainer } from '../lib/home-writers.js'
import { isInteractive } from './_colors.js'
import { keyStoreDir } from '../../wizard/key-store.js'

/**
 * Spinner solo su TTY. [CLI-OUTPUT-NOT-MACHINE-SAFE]
 * Lo spinner di clack anima nascondendo il cursore (`\x1b[?25l`) e riscrivendo
 * la riga: sequenze che picocolors non disattiva perche' non sono colore.
 * Fuori dal terminale finiscono nel file o nella pipe del chiamante, quindi li
 * sostituiamo con due righe di log statiche.
 */
function spinner() {
  if (isInteractive()) return clack.spinner()
  return {
    start: (msg) => { if (msg) clack.log.info(msg) },
    stop:  (msg) => { if (msg) clack.log.info(msg) },
    message: (msg) => { if (msg) clack.log.info(msg) },
  }
}

const JHT_DIR     = JHT_HOME
const CONFIG_PATH = join(JHT_DIR, 'jht.config.json')
const CREDS_DIR   = join(JHT_DIR, 'credentials')
const SESSIONS_DIR = join(JHT_DIR, 'sessions')
// Il profilo del browser per LinkedIn (la sessione della persona) e il token Drive
// stanno in secrets/: un reset delle credenziali che li lasciasse sul disco non
// avrebbe cancellato la sessione.
const SECRETS_DIR  = join(JHT_DIR, 'secrets')
// La sessione LinkedIn che il CLOSER usava prima (profilo + lock) sta in .cache/linkedin: oggi nessuno la scrive, ma si toglie ancora.
const LINKEDIN_SESSION_DIR = join(JHT_DIR, '.cache', 'linkedin')
// The sign-in of the AI provider (a ChatGPT or Claude subscription): the program that drives the agents keeps it in a file of its own,
// outside credentials/. A reset of the credentials that left it there would leave the account signed in. The same closed lists as
// shared/skills/provider_signin.py (CREDENTIAL_FILES and PI_FILES; a test holds the two together).
export const PROVIDER_SIGNIN_FILES = [
  '.claude/.credentials.json', '.claude/credentials.json', '.config/claude/credentials.json', '.config/claude/auth.json',
  '.codex/auth.json', '.codex/credentials.json', '.config/codex/credentials.json',
  '.kimi/credentials/kimi-code.json', '.config/kimi-cli/credentials.json', '.kimi/credentials.json',
  '.pi/agent/auth.json',
]
const CLOUD_FILE = join(JHT_DIR, 'cloud.json')
// The API keys that `jht setup --api-key-file|--api-key-stdin` keeps for glm and kimi live on the container's volume, not in
// ~/.jht: a reset of the credentials (or of everything) must take them too, or a key would outlive the config that names it.
const KEY_STORE_TARGET = { path: keyStoreDir(), label: (lang) => say('reset.item.keys', {}, lang), dir: true }
// The host wrapper owns the container volumes. Exit 20 is an internal
// handshake: the CLI reached the end only after the existing confirmation,
// so the wrapper may now stop Compose and remove the broker data.
const HOST_RESET_PROTOCOL = process.env.JHT_HOST_RESET_PROTOCOL === '1'
const HOST_RESET_CONFIRMED_EXIT = 20
// the same list as the two wrappers, which remove them (tests/test_broker_reset_wrapper.py)
const BROKER_VOLUMES = [
  'jht-secrets', 'jht-broker-state', 'jht-broker-sock',
  'jht-telegram-secrets', 'jht-telegram-state', 'jht-telegram-inbox', 'jht-media-in', 'jht-media-out',
]

// ── Scope definitions ─────────────────────────────────────────────────────

const SCOPES = {
  config: {
    label:   (lang) => say('reset.label.config', {}, lang),
    targets: [{ path: CONFIG_PATH, label: '~/.jht/jht.config.json' }],
    warn:    (lang) => say('reset.warn.config', {}, lang),
  },
  creds: {
    label:   (lang) => say('reset.label.creds', {}, lang),
    targets: [
      { path: CONFIG_PATH,  label: '~/.jht/jht.config.json' },
      { path: CREDS_DIR,    label: '~/.jht/credentials/',    dir: true },
      { path: SESSIONS_DIR, label: '~/.jht/sessions/',       dir: true },
      { path: SECRETS_DIR,  label: '~/.jht/secrets/',        dir: true },
      { path: LINKEDIN_SESSION_DIR, label: '~/.jht/.cache/linkedin/', dir: true },
      // shown only when they are there: nobody has all of them
      ...PROVIDER_SIGNIN_FILES.map((file) => ({ path: join(JHT_DIR, file), label: `~/.jht/${file}`, quiet: true })),
      KEY_STORE_TARGET,
    ],
    warn:    (lang) => say('reset.warn.creds', {}, lang),
  },
  full: {
    label:   (lang) => say('reset.label.full', {}, lang),
    // the folder itself stays: in the container it is a mount, which can be emptied and not removed
    targets: [{ path: JHT_DIR, label: '~/.jht/', dir: true, contents: true }, KEY_STORE_TARGET],
    warn:    (lang) => pc.red(say('reset.warn.full', {}, lang)),
  },
}

// ── Helpers ───────────────────────────────────────────────────────────────

async function pathExists(p) {
  try { await lstat(p); return true } catch (error) { return error?.code !== 'ENOENT' && error?.code !== 'ENOTDIR' }
}

async function countFiles(dir) {
  try {
    const entries = await readdir(dir, { recursive: true })
    return entries.length
  } catch { return 0 }
}

async function buildDeleteList(targets, lang) {
  const list = []
  for (const t of targets) {
    const item = { ...t, label: typeof t.label === 'function' ? t.label(lang) : t.label }
    const exists = await pathExists(t.path)
    if (!exists) { if (!t.quiet) list.push({ ...item, exists: false }); continue }
    if (t.dir) {
      const n = await countFiles(t.path)
      if (t.contents && n === 0) { list.push({ ...item, exists: false }); continue }
      list.push({ ...item, exists: true, detail: say('reset.files', { n }, lang) })
    } else {
      list.push({ ...item, exists: true })
    }
  }
  return list
}

const RM = { recursive: true, force: true, maxRetries: 3, retryDelay: 100 }

/** Empties a folder and keeps it. One entry that resists does not stop the others; what is left comes back as [{ path, code }]. */
async function emptyFolder(dir) {
  let names
  try { names = await readdir(dir) } catch (error) { return [{ path: dir, code: error.code ?? 'error' }] }
  const left = []
  for (const name of names) {
    const path = join(dir, name)
    try { await rm(path, RM) } catch (error) {
      // a folder mounted inside this one (~/.jht/runtime in the container) is busy for ever: it is done when it is empty
      const mounted = error.code === 'EBUSY' && (await lstat(path).catch(() => null))?.isDirectory()
      left.push(...(mounted ? await emptyFolder(path) : [{ path: error.path ?? path, code: error.code ?? 'error' }]))
    }
  }
  return left
}

/** What went, what was not there, and what is STILL there: nothing is called deleted because `rm` was asked to delete it. */
async function executeReset(list) {
  const deleted = [], skipped = [], failed = []
  for (const t of list) {
    if (!t.exists) { skipped.push(t.label); continue }
    if (t.contents) {
      const left = await emptyFolder(t.path)
      if (left.length === 0) deleted.push(t.label)
      for (const { path, code } of left) failed.push({ label: path.replace(JHT_DIR, '~/.jht'), code })
      continue
    }
    try {
      await rm(t.path, RM)
      if (await pathExists(t.path)) failed.push({ label: t.label, code: 'EEXIST' })
      else deleted.push(t.label)
    } catch (error) { failed.push({ label: t.label, code: error.code ?? 'error' }) }
  }
  return { deleted, skipped, failed }
}

/** What is in a folder that was emptied. An empty folder is not a leftover: a mount inside it stays. */
async function leftIn(dir) {
  const left = []
  for (const name of await readdir(dir).catch(() => [])) {
    const path = join(dir, name)
    const inside = await readdir(path).catch(() => null)
    if (inside === null || inside.length > 0) left.push(path)
  }
  return left
}

/** Looks at the list again once everything is gone: a process still at work may have written a file back. */
async function cameBack(list) {
  const back = []
  for (const t of list) {
    if (!t.exists) continue
    if (t.contents) back.push(...(await leftIn(t.path)).map((path) => ({ of: t.label, label: path.replace(JHT_DIR, '~/.jht') })))
    else if (await pathExists(t.path)) back.push({ of: t.label, label: t.label })
  }
  return back
}

const TEAM_HALTED_FLAG = join(JHT_DIR, '.team-halted.flag')
/** A reset that did not finish leaves the team stopped: without this flag the watchdog would start the agents on what is left. */
async function keepTeamStopped() {
  const text = await pathExists(CONFIG_PATH) ? 'user-stop\n' : 'initial-setup\n'
  await writeFile(TEAM_HALTED_FLAG, text, { flag: 'wx', mode: 0o600 }).catch(() => {})
}

// ── Main handler ──────────────────────────────────────────────────────────

// Ogni uscita anticipata e' `process.exitCode` + `return`, mai `process.exit()`.
// Qui il motivo e' piu' concreto che altrove: l'ultima cosa che ogni ramo fa e'
// un `clack.outro(...)`, cioe' una scrittura sul terminale che dice all'utente
// se il reset e' stato eseguito o annullato. `process.exit()` sulla riga
// successiva puo' troncarla, e su un comando distruttivo la riga che dice
// "Annullato" e' esattamente quella che non si puo' perdere. I codici osservati
// non cambiano: 1 sugli errori d'uso, 0 sull'annullamento volontario.
// Vedi [CLI-NO-GLOBAL-ERROR-HANDLER].
export async function handleReset(opts, { hold = () => (inTeamContainer() ? holdHomeWriters() : null) } = {}) {
  // once, before anything goes: the choice of the language is in the files this command deletes
  const lang = textLanguage()
  const cancelled = () => clack.outro(pc.dim(say('reset.cancelled', {}, lang)))
  const refused = (message) => { clack.log.error(message); cancelled(); process.exitCode = 1 }

  clack.intro(pc.bold('JHT — Reset'))

  // ── Scope resolution ──────────────────────────────────────────────────

  let scopeKey = opts.scope

  if (!scopeKey) {
    if (opts.nonInteractive) return refused(say('reset.needs_scope', {}, lang))
    scopeKey = await clack.select({
      message: say('reset.select', {}, lang),
      options: Object.entries(SCOPES).map(([value, s]) => ({ value, label: s.label(lang) })),
      initialValue: 'config',
    })
    if (clack.isCancel(scopeKey)) return cancelled()
  }

  if (!Object.hasOwn(SCOPES, scopeKey)) return refused(say('reset.bad_scope', { scope: scopeKey }, lang))
  const scope = SCOPES[scopeKey]

  // ── Build delete list ─────────────────────────────────────────────────

  let files = await buildDeleteList(scope.targets, lang)
  const list = [...files]
  if (HOST_RESET_PROTOCOL) {
    list.push(...BROKER_VOLUMES.map(name => ({ label: say('reset.item.volume', { name }, lang), exists: true })))
  }

  if (!list.some(t => t.exists)) {
    clack.log.info(say('reset.nothing', {}, lang))
    clack.outro(pc.dim('JHT — Reset')); return
  }

  // ── Show preview ──────────────────────────────────────────────────────

  clack.log.warn(scope.warn(lang))
  if (HOST_RESET_PROTOCOL) clack.log.warn(say('reset.warn.broker', {}, lang))
  clack.log.message(pc.bold(say('reset.preview', {}, lang)))
  for (const t of list) {
    if (t.exists)
      clack.log.message(`  ${pc.red('✗')} ${t.label}${t.detail ? pc.dim(` (${t.detail})`) : ''}`)
    else
      clack.log.message(`  ${pc.dim('—')} ${t.label} ${pc.dim(say('reset.absent', {}, lang))}`)
  }

  // ── Confirm ───────────────────────────────────────────────────────────

  if (opts.nonInteractive) {
    if (!opts.confirmReset) return refused(say('reset.needs_confirm', {}, lang))
  } else {
    const ans = await clack.confirm({ message: say('reset.confirm', {}, lang), initialValue: false })
    if (clack.isCancel(ans) || !ans) return cancelled()
  }

  // ── Execute ───────────────────────────────────────────────────────────

  // The team first, the Assistente included: an agent at work would write its files back (the sign-in it renews, the database).
  // From here Ctrl+C does nothing: it would leave the team held still and some of the files gone.
  process.on('SIGINT', () => {})
  const held = await hold()
  if (held && !held.ok) {
    held.undo()
    return refused(say('reset.cannot_stop', {}, lang))
  }
  if (held) clack.log.info(say('reset.team_stopped', {}, lang))
  // what is there now, not what was there when the question was asked: the team was at work until a moment ago
  files = await buildDeleteList(scope.targets, lang)

  const s = spinner()
  s.start(say('reset.deleting', {}, lang))
  const result = await executeReset(files)
  // nobody was held still outside the container: whoever writes there gets the time to show
  if (!held) await new Promise((resolve) => { setTimeout(resolve, 200) })
  const back = (await cameBack(files)).filter(({ label }) => !result.failed.some((f) => f.label === label || label.startsWith(`${f.label}/`) || f.label.startsWith(`${label}/`)))
  const { skipped, failed } = result
  const deleted = result.deleted.filter((what) => !back.some(({ of }) => of === what))
  const unfinished = failed.length + back.length > 0
  s.stop(unfinished ? say('reset.stopped', {}, lang) : say('reset.files_done', {}, lang))

  for (const what of deleted) clack.log.success(say('reset.deleted', { what }, lang))
  for (const what of skipped) clack.log.info(pc.dim(say('reset.skipped', { what }, lang)))
  for (const { label, code } of failed) clack.log.error(say('reset.failed', { what: label, code }, lang))
  for (const { label } of back) clack.log.error(say('reset.came_back', { what: label }, lang))

  if (unfinished) {
    // the wrapper deletes the broker's volumes only after exit 20: without it the mail password is still there, and it is said
    if (HOST_RESET_PROTOCOL) clack.log.error(say('reset.failed_broker', {}, lang))
    if (held) {
      await keepTeamStopped()
      held.end({ restart: true })
      clack.log.info(say('reset.team_stays', {}, lang))
    }
    clack.outro(pc.red(say('reset.failed_end', {}, lang)))
    process.exitCode = 1
    return
  }
  if (scopeKey !== 'config') clack.log.info(say('reset.signin_valid', {}, lang))
  if (scopeKey === 'creds' && await pathExists(CLOUD_FILE)) clack.log.info(say('reset.cloud_stays', {}, lang))

  // under the wrapper nothing starts again: it stops the container now
  held?.end({ restart: !HOST_RESET_PROTOCOL })
  if (HOST_RESET_PROTOCOL) {
    // not «done» yet: the mail password goes now, and the wrapper says it volume by volume
    clack.outro(say('reset.broker_next', {}, lang))
    process.exitCode = HOST_RESET_CONFIRMED_EXIT
    return
  }
  clack.outro(pc.green(say('reset.done', {}, lang)))
}

// ── Registration ──────────────────────────────────────────────────────────

export function registerResetCommand(program) {
  program
    .command('reset')
    .description('Delete the settings, the saved keys and sign-ins, or everything — config | creds | full')
    .option('--scope <scope>', 'Scope: config | creds | full')
    .option('--non-interactive', 'Non-interactive mode')
    .option('--confirm-reset', 'confirm reset in --non-interactive mode')
    .action((opts) => handleReset(opts))
}
