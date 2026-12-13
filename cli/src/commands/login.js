import { t } from '../../wizard/i18n.js';
import { loginChatGpt } from '../auth/chatgpt-login.js';
import { teamHalted } from '../lib/team-halt-note.js';
import { AGENTS, JHT_HOME, getActiveSessions, isAgentSession } from './team/agents.js';

/** Some agent is on and nothing holds the team back. The Assistente can be on by itself while the team waits for its first start. */
const teamRuns = () => !teamHalted(JHT_HOME) && getActiveSessions().some((name) => AGENTS.some((agent) => isAgentSession(name, agent)));

export function registerLoginCommand(program) {
  program.command('login <provider>')
    .description(t('chatgpt_login.description'))
    .action(async (provider) => {
      if (provider !== 'chatgpt') throw new Error(t('chatgpt_login.usage'));
      const result = await loginChatGpt();
      process.exitCode = result.status;
      // A sign-in done by itself, after a setup that stopped at it, starts nothing, and nothing else says so. The setup that signs
      // in does not come through here; the mark of one closed half-way stays two hours and must not silence this.
      if (result.status === 0 && !teamRuns()) console.log(t('chatgpt_login.start_next'));
    });
}
