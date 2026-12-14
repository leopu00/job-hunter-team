"use strict";
// T362: one measured snapshot, one reserve rule; no request ledger.
const fs = require("node:fs"),
  path = require("node:path");
const { execFileSync } = require("node:child_process");
const FALLBACK = 0.05,
  SHARE = 0.25,
  MAX_AGE = 120;
function json(file, limit = 65536) {
  const fd = fs.openSync(
    file,
    fs.constants.O_RDONLY | fs.constants.O_NONBLOCK | fs.constants.O_NOFOLLOW,
  );
  try {
    const s = fs.fstatSync(fd);
    if (!s.isFile() || s.nlink !== 1 || s.size > limit)
      throw Error("unreadable");
    return JSON.parse(fs.readFileSync(fd, "utf8"));
  } finally {
    fs.closeSync(fd);
  }
}
// The reserve is a rule of the burst of a budget in dollars. A home where that cannot be read (a configuration that is
// missing, empty, a link or not an object; no first run on record) is not one: nobody is held there, as before this rule.
function applies(home) {
  try {
    const c = json(path.join(home, "jht.config.json"), 1 << 20),
      b = c.team?.budget;
    if (
      c.providers?.[c.active_provider]?.auth_method !== "api_key" ||
      typeof b?.usd !== "number" ||
      !(b.usd > 0)
    )
      return null;
    return json(path.join(home, "state/first-run.json")).phase === "burst"
      ? c
      : null;
  } catch (_) {
    return null;
  }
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
// `turn` is the place of this session among those of its role (0 = the first): each one answers for itself and for the
// sessions before it, so the room that is left is shared out instead of being refused to all of them at once.
function decide(
  d,
  role,
  active,
  calls,
  policy = {},
  turn = Math.max(1, active) - 1,
) {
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
  const sessions = Math.max(1, active),
    each = calls * cost(role),
    spent = number(d.spent);
  turn = Math.min(Math.max(0, turn), sessions - 1);
  // Whoever is held needs a way out. The reserve is money for the work that waits after this role: with none waiting (nothing
  // to check and nothing to score for a Scout, nothing to score for an Analista) holding every session would leave the money
  // unspent and the whole chain still, so the first in turn is measured against the whole budget.
  const after =
    role === "scout"
      ? waiting("analista") + waiting("scorer")
      : waiting("scorer");
  const margin = (turn + 1) * each,
    limit = turn === 0 && after === 0 ? usd : usd - reserve;
  return {
    allowed: spent + margin <= limit + 1e-9,
    // near the line every session of the role still sends one call a reading, as if all of them were asking
    near: spent + 2 * sessions * each >= limit,
    reason: "burst-reserve",
    spent,
    margin,
    reserve,
    limit,
    calls,
    turn,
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
    const same = names
      .split("\n")
      .map((x) => x.trim())
      .filter((x) => x.toLowerCase().split("-")[0] === role)
      .sort();
    const n = same.length + Number(spawn);
    const me = same.indexOf(
      String(process.env.JHT_AGENT_NAME || "").toUpperCase(),
    );
    // A session that starts comes last. Among the live ones the turn moves on with the minutes of the brake's readings: nobody
    // waits for good behind a session that is not asking.
    const turn =
      spawn || me < 0 ? n - 1 : (me + Math.floor(number(s.at) / 60)) % n;
    calls = s.at > ended ? 1 : calls;
    return {
      ...decide(d, role, n, calls, c.team.burst_budget, turn),
      at: s.at,
    };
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
