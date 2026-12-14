// A line typed in `jht team chat` / `jht team send` may be the answer to a card the agent asked («Save this
// profile?», the plan): the card says «Reply with the option number», and in a terminal there is no button. The line is
// first offered to shared/skills/agent_chat.py `reply`, which records it the way the app's button does and wakes the
// agent; only a line that is not an answer goes on to the agent as text, as it always did.

import { execScriptInContainer } from '../utils/container-proxy.js';
import { say, textLanguage } from './texts.js';

export const AGENT_CHAT_SCRIPT = '/app/shared/skills/agent_chat.py';
// The agents a person talks to (agent_chat.AGENTS); another session name is just text.
const ANSWERING_AGENTS = new Set(['capitano', 'assistente', 'mentor']);

// The fixed reasons agent_questions gives for a reply that meant a question and is not one of its options.
const INVALID_REASONS = {
  number_out_of_range: 'that number is not one of the options',
  code_mismatch: 'that code is not the open question’s',
  reply_not_an_option: 'that is not one of the options',
};

// The same reasons in the person's language (the CLI catalog, cli/src/lib/texts).
const REASON_TEXTS = {
  number_out_of_range: (language) => say('chat.answer.reason.number_out_of_range', {}, language),
  code_mismatch: (language) => say('chat.answer.reason.code_mismatch', {}, language),
  reply_not_an_option: (language) => say('chat.answer.reason.reply_not_an_option', {}, language),
};

function runInContainer(agent, message) {
  return execScriptInContainer(AGENT_CHAT_SCRIPT, ['reply', agent], {
    interpreter: 'python3', input: message, timeoutMs: 40_000,
  });
}

/**
 * {result: 'chat'} (send the line as text), {result: 'answered', label}, {result: 'closed'} or
 * {result: 'invalid', reason}. Anything that goes wrong in asking is `chat`: the line must never be lost.
 * `run(agent, message)` is the transport (the container); `usingContainer` says whether there is one.
 */
export function answerTyped(session, message, { usingContainer, run = runInContainer } = {}) {
  const agent = String(session || '').toLowerCase();
  if (!ANSWERING_AGENTS.has(agent) || !usingContainer || typeof message !== 'string' || !message.trim()) {
    return { result: 'chat' };
  }
  let reply;
  try {
    reply = run(agent, message);
  } catch {
    return { result: 'chat' };
  }
  if (!reply || reply.code !== 0) return { result: 'chat' };
  try {
    const found = JSON.parse(String(reply.stdout || '').trim().split('\n').pop());
    if (found && found.result === 'answered') return { result: 'answered', label: String(found.label || '') };
    // a number for the agent's last question, with a card still open: sent as text, and the person is told how to answer the card
    if (found && found.result === 'chat' && /^Q[0-9A-F]{4}$/i.test(String(found.openCard ?? ''))) {
      return { result: 'chat', openCard: found.openCard };
    }
    if (found && found.result === 'closed') return { result: 'closed' };
    if (found && found.result === 'invalid') {
      const reasonKey = Object.hasOwn(INVALID_REASONS, found.reason) ? found.reason : 'reply_not_an_option';
      return { result: 'invalid', reason: INVALID_REASONS[reasonKey], reasonKey, code: String(found.code || '') };
    }
  } catch {
    return { result: 'chat' };
  }
  return { result: 'chat' };
}

/** The line that says how to answer the card a number did not answer, or '' when there is none. */
export function openCardHint(found, message, language = textLanguage()) {
  return found.openCard ? say('chat.answer.card_still_open', { answer: `${found.openCard} ${message.trim()}` }, language) : '';
}

/** The line to print for a result that is not `chat`, in the person's language, and whether the line counts as a failure. */
export function describeAnswer(found, language = textLanguage()) {
  if (found.result === 'answered') {
    return { text: found.label ? say('chat.answer.recorded_label', { label: found.label }, language) : say('chat.answer.recorded', {}, language), failed: false };
  }
  if (found.result === 'closed') return { text: say('chat.answer.closed', {}, language), failed: false };
  const reason = Object.hasOwn(REASON_TEXTS, found.reasonKey ?? '') ? REASON_TEXTS[found.reasonKey](language) : found.reason;
  return { text: say('chat.answer.not_sent', { reason }, language), failed: true };
}
