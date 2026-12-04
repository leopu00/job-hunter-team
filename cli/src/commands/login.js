import { t } from '../../wizard/i18n.js';
import { loginChatGpt } from '../auth/chatgpt-login.js';

export function registerLoginCommand(program) {
  program.command('login <provider>')
    .description(t('chatgpt_login.description'))
    .action(async (provider) => {
      if (provider !== 'chatgpt') throw new Error(t('chatgpt_login.usage'));
      const result = await loginChatGpt();
      process.exitCode = result.status;
    });
}
