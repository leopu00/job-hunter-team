#!/usr/bin/env node

/**
 * JHT Setup Wizard — Entry point
 */

import '../src/lib/terminal-init.js';
import clack from '../src/lib/clack-ui.js';
import pc from 'picocolors';
import { createClackPrompter } from './clack-prompter.js';
import { WizardCancelledError } from './prompts.js';
import { runSetupWizard, setupExitCode } from './setup.js';
import { t } from './i18n.js';

/**
 * Ripristina il terminale al suo stato normale.
 * @clack/prompts usa raw mode durante l'input — se il processo termina
 * senza ripristinarlo, il terminale resta bloccato (no echo, Ctrl+C rotto).
 */
function restoreTerminal() {
  if (process.stdin.isTTY) {
    try { process.stdin.setRawMode(false); } catch { /* ignora se non disponibile */ }
  }
}

// Garantisce il ripristino del terminale su qualsiasi uscita
process.on('exit', restoreTerminal);

// Handler SIGINT esplicito — necessario perché in raw mode il kernel
// non converte Ctrl+C in SIGINT automaticamente su tutti i sistemi.
let sigintHandled = false;
process.on('SIGINT', () => {
  if (sigintHandled) return;
  sigintHandled = true;
  restoreTerminal();
  process.stdout.write('\n');
  clack.cancel(pc.red(t('wizard.cli.interrupted')));
  process.exit(1);
});

async function main() {
  const prompter = createClackPrompter();

  try {
    process.exitCode = setupExitCode(await runSetupWizard(prompter)) || process.exitCode;
  } catch (err) {
    if (err instanceof WizardCancelledError) {
      process.exit(1);
    }
    console.error(pc.red(t('wizard.cli.unexpected_error')), err.message);
    process.exit(1);
  }
}

main();
