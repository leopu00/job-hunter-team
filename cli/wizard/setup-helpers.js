/**
 * JHT Setup Wizard — Costanti, provider, validazione, config IO
 */
import fs from 'node:fs';
import { writePrivateJson } from '../src/lib/secure-config-io.js';
import path from 'node:path';
import os from 'node:os';
import { CODEX_MODEL } from '../../shared/runtime/role-models.js';
import { PI_API_MODELS, PI_API_PROVIDERS, piApiProvider } from '../../shared/runtime/provider-models.js';
import { summarizeRoleModels } from './setup-models.js';
import { harnessProblem, DEFAULT_HARNESS } from '../../shared/runtime/agent-harness.js';
import { t, tf } from './i18n.js';

// Path fissi JHT (specchio di shared/paths.js, con override env var).
// cli/wizard e' ESM .js e non puo' importare shared/*.ts direttamente.
export const JHT_CONFIG_DIR = process.env.JHT_HOME || path.join(os.homedir(), '.jht');
export const JHT_CONFIG_PATH = path.join(JHT_CONFIG_DIR, 'jht.config.json');

// Codex is the recommended provider: first, and the wizard's default.
export const RECOMMENDED_PROVIDER = 'openai';

export const AI_PROVIDERS = [
  {
    value: 'openai',
    label: 'Codex (OpenAI)',
    keyPrefix: 'sk-',
    keyPlaceholder: 'sk-proj-...',
    docsUrl: 'https://platform.openai.com/api-keys',
    models: Object.values(CODEX_MODEL).map((value) => ({ value, label: value })),
  },
];

// --- Config IO (compatibile con shared/config/io.ts) ---
export function readConfigFileSnapshot() {
  if (!fs.existsSync(JHT_CONFIG_PATH)) {
    return { exists: false, config: null };
  }
  try {
    const raw = fs.readFileSync(JHT_CONFIG_PATH, 'utf-8');
    const config = JSON.parse(raw);
    return { exists: true, config };
  } catch {
    return { exists: true, config: null };
  }
}

// --- Providers that run only on pi (kept out of the catalog above, which is what the wizard offers) ---
/**
 * The providers that run only on the pi harness with an API key (GLM of Z.ai, Kimi of Moonshot): offered by the
 * non-interactive setup (`--provider glm|kimi --harness pi`), not by the wizard's list. Same shape as AI_PROVIDERS,
 * plus the variable their key goes in. The names, variables and models are shared/runtime/provider-models.list.
 */
export const PI_API_CHOICES = Object.entries(PI_API_PROVIDERS).map(([value, { label, keyVariable }]) => ({
  value,
  label,
  keyVariable,
  keyPrefix: '',
  keyPlaceholder: '',
  piOnly: true,
  models: [...new Set(Object.values(PI_API_MODELS[value]))].map((id) => ({ value: id, label: id })),
}));

/** The choice of a provider typed on the command line (moonshot is kimi), among the two lists. */
/**
 * OpenAI with an API key, on pi: not pi-only (OpenAI also runs on Codex with the ChatGPT subscription), the models of the Codex
 * table (shared/runtime/role-models.list), the key in OPENAI_API_KEY. What the setup offers for «openai» when the release offers it
 * on pi with a key (shared/runtime/release-providers.js).
 */
export const OPENAI_PI_CHOICE = Object.freeze({
  value: 'openai',
  label: 'OpenAI',
  keyVariable: 'OPENAI_API_KEY',
  keyPrefix: 'sk-',
  keyPlaceholder: 'sk-proj-...',
  keyOnPi: true,
  models: AI_PROVIDERS[0].models,
});

export function findProviderChoice(name) {
  const piApi = piApiProvider(name);
  return piApi ? PI_API_CHOICES.find((p) => p.value === piApi) : AI_PROVIDERS.find((p) => p.value === name);
}

/** Il nome di una variabile da cui il launcher può prendere una chiave (le stesse regole di shared/skills/api_key_file.py). */
export function isKeyVariable(name) {
  if (typeof name !== 'string' || !/^[A-Za-z_][A-Za-z0-9_]{0,63}$/.test(name)) return false;
  const upper = name.toUpperCase();
  return upper.endsWith('_API_KEY') && !['JHT_', 'FLEET', 'SUPABASE', 'TELEGRAM', 'NEXT_', 'LD_', 'PYTHON', 'NODE_'].some((p) => upper.startsWith(p));
}

/** Un riferimento a una chiave (SecretRef: env, file o exec) scritto bene: la chiave non è nel config, ma si trova. */
export function hasKeyRef(ref) {
  if (!ref || typeof ref !== 'object' || ref.type !== 'ref') return false;
  if (ref.source === 'file') return typeof ref.path === 'string' && ref.path !== '';
  if (ref.source === 'env') return isKeyVariable(ref.id);
  if (ref.source === 'exec') return typeof ref.command === 'string' && ref.command !== '';
  return false;
}

/**
 * Valida la config prima di scriverla.
 * Replica le regole di shared/config/schema.ts (Zod) in JS puro.
 */
export function validateConfigBeforeWrite(config) {
  const errors = [];
  // Accettiamo sia il nome-VENDOR (openai/anthropic/kimi — quello che scrive
  // `jht providers use`) sia il nome-CLI storico (codex/claude). Storicamente la
  // lista mescolava i registri ('claude' CLI + 'openai' vendor): un active_provider
  // vendor-canonico come 'anthropic' veniva rifiutato. Allineato a config_ready()
  // in .launcher/agent-watchdog.sh. Vedi postmortem 2026-07-18-provider-vendor-enum-config-ready.
  const validProviders = ['claude', 'anthropic', 'openai', 'codex', 'kimi', 'glm'];

  if (typeof config.version !== 'number' || config.version < 1) {
    errors.push('version must be a positive number');
  }
  if (!validProviders.includes(config.active_provider)) {
    errors.push(`active_provider must be one of: ${validProviders.join(', ')}`);
  }
  if (!config.providers || typeof config.providers !== 'object') {
    errors.push('providers is required');
  }
  if (config.active_provider && !config.providers?.[config.active_provider]) {
    errors.push('The active provider must have an entry in providers');
  }
  // La CLI che guida gli agenti: assente = codex; pi solo dove il launcher lo fa partire.
  if (config.harness !== undefined) {
    const issue = harnessProblem(config.harness, config.active_provider, config.providers?.[config.active_provider]?.auth_method);
    if (issue) errors.push(`harness: ${issue}`);
  }
  // Valida ogni provider configurato
  for (const key of validProviders) {
    const prov = config.providers?.[key];
    if (!prov) continue;
    if (!validProviders.includes(prov.name)) {
      errors.push(`providers.${key}.name is invalid`);
    }
    if (prov.auth_method === 'api_key' && !prov.api_key && !hasKeyRef(prov.api_key_ref)) {
      errors.push(`providers.${key}: api_key is required when auth_method = 'api_key' (or an api_key_ref to a file or an environment variable)`);
    }
    // Per auth_method = 'subscription' non imponiamo piu' un blocco
    // 'subscription' nel config: l'autenticazione vera e' OAuth device-flow
    // gestita dal CLI provider (claude/codex/kimi), che salva il token in
    // ~/.claude/ (e similari) DENTRO al container, non in jht.config.json.
  }
  // workspace non e' piu' parte del config: i path JHT sono fissi
  // (~/.jht + ~/Documents/Job Hunter Team).

  return { success: errors.length === 0, errors };
}

/**
 * Scrive jht.config.json dopo validazione.
 * Compatibile con shared/config/io.ts writeConfig().
 */
export function writeConfigFile(config) {
  const validation = validateConfigBeforeWrite(config);
  if (!validation.success) {
    throw new Error(`Invalid configuration:\n${validation.errors.join('\n')}`);
  }
  writePrivateJson(JHT_CONFIG_PATH, config);
}

// --- Validazione ---

export function validateApiKey(provider, value) {
  if (!value || value.trim().length === 0) {
    return 'The API key cannot be empty';
  }
  const trimmed = value.trim();
  if (trimmed.length < 10) {
    return 'The API key appears too short';
  }
  if (provider.keyPrefix && !trimmed.startsWith(provider.keyPrefix)) {
    return `The key for ${provider.label} should start with "${provider.keyPrefix}"`;
  }
  return undefined;
}

export function validateEmail(value) {
  if (!value || value.trim().length === 0) {
    return 'Email cannot be empty';
  }
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value.trim())) {
    return 'Invalid email';
  }
  return undefined;
}

export function validateTelegramToken(value) {
  if (!value || value.trim().length === 0) {
    return 'The token cannot be empty';
  }
  if (!/^\d+:[A-Za-z0-9_-]+$/.test(value.trim())) {
    return 'Invalid token format (expected: 123456:ABC...)';
  }
  return undefined;
}

export function validateChatId(value) {
  if (value && value.trim().length > 0 && !/^-?\d+$/.test(value.trim())) {
    return 'The chat ID must be a number';
  }
  return undefined;
}

// --- Summarize existing config ---

export function summarizeExistingConfig(config) {
  const lines = [];
  if (config.active_provider) {
    const prov = AI_PROVIDERS.find((p) => p.value === config.active_provider);
    lines.push(`${t('wizard.summary.provider')}: ${prov?.label ?? config.active_provider}`);
  }
  if (config.harness) lines.push(`${t('wizard.summary.harness')}: ${config.harness}`);
  const activeProviderConfig = config.providers?.[config.active_provider];
  const models = summarizeRoleModels(config);
  if (models) lines.push(models);
  if (activeProviderConfig?.auth_method) {
    lines.push(`${t('wizard.summary.auth')}: ${authWord(activeProviderConfig.auth_method)}`);
  }
  const bots = config.channels?.telegram?.bots;
  if (bots?.assistente?.bot_token && bots?.capitano?.bot_token && bots?.mentor?.bot_token) {
    lines.push(t('wizard.summary.telegram_all'));
  } else if (bots) {
    const present = ['assistente', 'capitano', 'mentor'].filter((r) => bots?.[r]?.bot_token);
    lines.push(tf('wizard.summary.telegram_some', present.length));
  }
  return lines.join('\n') || t('wizard.summary.empty');
}

/** How the team signs in, in the words of the person (api_key, subscription, cli); a value it does not know is shown as it is. */
const AUTH_WORD = { api_key: 'wizard.summary.auth_api_key', subscription: 'wizard.summary.auth_subscription', cli: 'wizard.summary.auth_cli' };
function authWord(method) {
  return AUTH_WORD[method] ? t(AUTH_WORD[method]) : String(method);
}

/**
 * Whether the setup moves a team that is already saved to another service or another CLI (GLM → Claude, pi → codex): the agents
 * that are running read the service when their session STARTS, so they stay on the old one until they are stopped. No saved
 * team (or none with a provider) is no change; «moonshot» and «kimi» are the same service.
 *
 * How the agents sign in is read at their start too. `access` says what this setup saved: another `authMethod` than the saved
 * one (a key, then the ChatGPT subscription) is a change, and so is a key that is not the one of before (`keyReplaced`): agents
 * left on the old access go on being refused, or go on being billed.
 */
export function serviceChanged(previous, providerName, harness, { authMethod, keyReplaced = false } = {}) {
  if (!previous || typeof previous !== 'object' || typeof previous.active_provider !== 'string') return false;
  const was = piApiProvider(previous.active_provider) ?? previous.active_provider;
  const now = piApiProvider(providerName) ?? providerName;
  if (was !== now || (previous.harness ?? DEFAULT_HARNESS) !== harness) return true;
  const savedAuth = previous.providers?.[previous.active_provider]?.auth_method;
  if (authMethod && savedAuth && savedAuth !== authMethod) return true;
  return keyReplaced === true;
}
