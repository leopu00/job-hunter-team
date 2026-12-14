/**
 * The other processes of the team's container, held still while `jht reset` deletes the files they write (JHT-T388).
 *
 * Closing the agents is not enough: the bridges, the counters and the watchdogs write in the home too, and pid1 starts them again.
 * SIGSTOP stops them all, whoever would start them again included; a stopped process writes nothing, and can go on if the reset
 * cannot begin. Only inside the container of the team, whose PID 1 is tini and which holds nothing else.
 */
import { readFileSync, readdirSync } from 'node:fs';
import { isContainer } from '../../../shared/runtime/container.js';

/** { pid, ppid, state } of a process, or null when it is gone. The name, in brackets, may hold spaces and brackets of its own. */
function readProcess(pid) {
  try {
    const stat = readFileSync(`/proc/${pid}/stat`, 'utf8');
    const [state, ppid] = stat.slice(stat.lastIndexOf(')') + 2).split(' ');
    return { pid, ppid: Number(ppid), state };
  } catch { return null; }
}

const allProcesses = () => readdirSync('/proc').filter((name) => /^[0-9]+$/.test(name)).map((name) => readProcess(Number(name))).filter(Boolean);

/** This process and those above it: the terminal that runs the reset. */
function ownLine() {
  const line = new Set([1]);
  for (let pid = process.pid; pid > 1 && !line.has(pid);) { line.add(pid); pid = readProcess(pid)?.ppid ?? 0; }
  return line;
}

const pause = (ms) => new Promise((resolve) => { setTimeout(resolve, ms); });
const signal = (pid, name) => { try { process.kill(pid, name); } catch { /* gone, or not ours: the next look says which */ } };

export function inTeamContainer() {
  if (process.platform !== 'linux' || !isContainer()) return false;
  try { return readFileSync('/proc/1/comm', 'utf8').trim() === 'tini'; } catch { return false; }
}

/**
 * Stops every other process. Returns { ok, undo, end }: `ok` false when one could not be stopped in `waitMs`; `undo()` lets them
 * all go on; `end({ restart })` closes them, and with `restart` lets the supervisor (the child of PID 1) start the services again.
 * `among` narrows the processes it looks at (the tests: a machine that is not a container of ours).
 */
export async function holdHomeWriters({ waitMs = 10_000, among = allProcesses } = {}) {
  const own = ownLine();
  const held = new Map();
  const deadline = Date.now() + waitMs;
  let ok = false;
  // until a whole look finds nobody running: a process may have started another one just before it was stopped
  for (;;) {
    const running = among().filter((p) => !own.has(p.pid) && !'ZXTt'.includes(p.state));
    if (running.length === 0) { ok = true; break; }
    if (Date.now() > deadline) break;
    for (const p of running) { held.set(p.pid, p); signal(p.pid, 'SIGSTOP'); }
    await pause(20);
  }
  return {
    ok,
    undo() { for (const pid of held.keys()) signal(pid, 'SIGCONT'); },
    end({ restart = false } = {}) {
      const supervisors = [...held.values()].filter((p) => p.ppid === 1 && /\bpid1\b/.test(commandLine(p.pid)));
      for (const p of held.values()) if (!supervisors.includes(p)) signal(p.pid, 'SIGKILL');
      if (restart) for (const p of supervisors) signal(p.pid, 'SIGCONT');
    },
  };
}

function commandLine(pid) {
  try { return readFileSync(`/proc/${pid}/cmdline`, 'utf8').replaceAll('\0', ' '); } catch { return ''; }
}
