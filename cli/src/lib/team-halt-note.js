/**
 * `jht up` starts the container, not the team: a team that the person stopped (`jht team stop --all`, Stop in the app) stays
 * stopped behind `.team-halted.flag` and the container does not start it. The flag that a first installation makes by itself
 * («initial-setup», the team waits for the setup) is not the person's stop and has its own way out: `jht setup`.
 */
import { existsSync, readFileSync } from 'node:fs';
import { join } from 'node:path';

const INITIAL_SETUP = /^initial-setup\b/;

/** True when `$JHT_HOME/.team-halted.flag` is there and is the person's stop. Never throws. */
export function teamStoppedByPerson(home) {
  try {
    return !INITIAL_SETUP.test(readFileSync(join(home, '.team-halted.flag'), 'utf8'));
  } catch {
    return false;
  }
}

/** True while the flag of the first installation is there: no setup has started the team yet. Never throws. */
export function teamNeverStarted(home) {
  try {
    return INITIAL_SETUP.test(readFileSync(join(home, '.team-halted.flag'), 'utf8'));
  } catch {
    return false;
  }
}

/** True while any of the two flags holds the team back. */
export function teamHalted(home) {
  return existsSync(join(home, '.team-halted.flag'));
}
