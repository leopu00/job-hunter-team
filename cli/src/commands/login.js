import { t } from '../../wizard/i18n.js';
import { loginChatGpt } from '../auth/chatgpt-login.js';
import { teamNeverStarted } from '../lib/team-halt-note.js';
import { setupOpen } from '../lib/setup-open.js';
import { JHT_HOME } from '../jht-paths.js';

export function registerLoginCommand(program) {
  program.command('login <provider>')
    .description(t('chatgpt_login.description'))
    .action(async (provider) => {
      if (provider !== 'chatgpt') throw new Error(t('chatgpt_login.usage'));
      const result = await loginChatGpt();
      process.exitCode = result.status;
      // a sign-in done by itself after a setup that stopped at it: the team has never started, and nothing else says so
      if (result.status === 0 && teamNeverStarted(JHT_HOME) && !setupOpen(JHT_HOME)) console.log(t('chatgpt_login.start_next'));
    });
}
