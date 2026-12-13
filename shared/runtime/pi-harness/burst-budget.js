"use strict";
// T362: one measured snapshot, one reserve rule; no request ledger.
const fs = require("node:fs"),
  path = require("node:path");
const { execFileSync } = require("node:child_process");
const FALLBACK = 0.05,
  SHARE = 0.25,
  MAX_AGE = 120;
function json(file) {
  const fd = fs.openSync(
    file,
    fs.constants.O_RDONLY | fs.constants.O_NONBLOCK | fs.constants.O_NOFOLLOW,
  );
  try {
    const s = fs.fstatSync(fd);
    if (!s.isFile() || s.nlink !== 1 || s.size > 65536)
      throw Error("unreadable");
    return JSON.parse(fs.readFileSync(fd, "utf8"));
  } finally {
    fs.closeSync(fd);
  }
}
function applies(home) {
  const c = json(path.join(home, "jht.config.json")),
    b = c.team?.budget;
  if (
    c.providers?.[c.active_provider]?.auth_method !== "api_key" ||
    typeof b?.usd !== "number" ||
    !(b.usd > 0)
  )
    return null;
  let run;
  // No first run on record is not a burst; a file that is there and cannot be read still waits.
  try {
    run = json(path.join(home, "state/first-run.json"));
  } catch (e) {
    if (e.code === "ENOENT") return null;
    throw e;
  }
  return run.phase === "burst" ? c : null;
}
function key(c) {
  const b = c.team.budget;
  return [b.usd, b.saved_at || b.starts_at, b.duration_minutes || b.ends_at];
}
function number(x) {
  if (typeof x !== "number" || !Number.isFinite(x) || x < 0)
    throw Error("invalid number");
  return x;
}
function decide(d, role, active, calls, policy = {}) {
  const usd = number(d.usd);
  const cost = (r) => Math.max(FALLBACK, number(d.last[r] ?? FALLBACK));
  // A queue the brake could not count is held as waiting work: the share stays reserved, and nobody waits on the count.
  const waiting = (r) => (d.queues[r] == null ? 1 : number(d.queues[r]));
  let reserve = 0;
  for (const r of ["analista", "scorer"]) {
    if (r === role) continue;
    const needed =
      waiting(r) > 0 || (r === "scorer" && waiting("analista") > 0);
    const share = number(policy[r + "_share"] ?? SHARE);
    if (share >= 1) throw Error("invalid share");
    reserve += needed
      ? Math.max(0, usd * share - number(d.paid[r] ?? 0))
      : Math.min(cost(r), usd * 0.1);
  }
  const margin = Math.max(1, active) * calls * cost(role),
    limit = usd - reserve,
    spent = number(d.spent);
  return {
    allowed: spent + margin <= limit + 1e-9,
    near: spent + 2 * margin >= limit,
    reason: "burst-reserve",
    spent,
    margin,
    reserve,
    limit,
    calls,
  };
}
function check(
  role,
  calls = 1,
  ended = 0,
  spawn = false,
  home = process.env.JHT_HOME || "/jht_home",
) {
  if (!["scout", "analista"].includes(role)) return { allowed: true };
  try {
    const c = applies(home);
    if (!c) return { allowed: true };
    const s = json(path.join(home, "state/spend-now.json")),
      d = s.pipeline;
    const age = Date.now() / 1000 - number(s.at);
    if (age < 0 || age > MAX_AGE)
      return { allowed: false, retry: true, reason: "snapshot-stale" };
    if (!d || JSON.stringify(d.key) !== JSON.stringify(key(c)))
      throw Error("snapshot budget mismatch");
    const names = execFileSync(
      "tmux",
      ["list-sessions", "-F", "#{session_name}"],
      { encoding: "utf8", timeout: 1000 },
    );
    const n =
      names.split("\n").filter((x) => x.toLowerCase().split("-")[0] === role)
        .length + Number(spawn);
    calls = s.at > ended ? 1 : calls;
    return { ...decide(d, role, n, calls, c.team.burst_budget), at: s.at };
  } catch (_) {
    return { allowed: false, retry: true, reason: "snapshot-unavailable" };
  }
}
function stage(command, home = process.env.JHT_HOME || "/jht_home", session) {
  const file = path.join(home, "state/scout-last-start.json");
  let ready = false;
  try {
    if (!applies(home)) return { allowed: true };
    if (command === "stage") {
      let age = 60;
      try {
        age = Date.now() / 1000 - number(json(file).at);
      } catch (_) {}
      return {
        applies: true,
        allowed: age < 0 || age >= 60,
        reason: "burst-stage",
        retry_after_s: Math.max(0, 60 - age),
      };
    }
    const script = path.resolve(__dirname, "../../skills/agent_observer.py");
    const observed = JSON.parse(
      execFileSync("python3", [script], { encoding: "utf8", timeout: 3000 }),
    );
    if (
      !observed.agents.some(
        (a) =>
          a.session === session &&
          a.identity?.model &&
          ["lavora", "idle", "aspetta_umano"].includes(a.state),
      )
    )
      return { allowed: true, ready: false };
    ready = true;
    const temp = file + "." + process.pid + ".tmp";
    let fd;
    try {
      fs.mkdirSync(path.dirname(file), { recursive: true });
      fd = fs.openSync(temp, "wx", 0o600);
      fs.writeSync(fd, JSON.stringify({ at: Date.now() / 1000 }));
      fs.renameSync(temp, file);
    } finally {
      if (fd !== undefined) {
        fs.closeSync(fd);
        try {
          fs.unlinkSync(temp);
        } catch (_) {}
      }
    }
  } catch (_) {
    /* Stage I/O never stops the team. */
  }
  return { allowed: true, ready };
}
module.exports = { decide, check, stage, key, MAX_AGE };
if (require.main === module) {
  const [command, role, extra] = process.argv.slice(2);
  let result;
  if (command === "mode") {
    try {
      result = { allowed: !!applies(process.env.JHT_HOME || "/jht_home") };
    } catch (_) {
      result = { allowed: false };
    }
  } else
    result =
      command === "check"
        ? check(role, 1, 0, extra === "spawn")
        : stage(command, undefined, role);
  process.stdout.write(JSON.stringify(result) + "\n");
  process.exitCode = result.allowed ? 0 : 75;
}
