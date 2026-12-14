"""A first run with a budget in dollars reaches scores (JHT-T362, points 12 and 16): the brake and the reserve on a team with no
model.

The clock, the sessions and their costs are stand-ins. The brake is the real one (`pi_spend_cap.step`, with its halt flag and
its `spend-now.json`) and so is the rule of the reserve (`decide()` of burst-budget.js, asked in Node at every request). What a
session does around that rule (its turn among the sessions of its role, the wait for a fresh reading near the line) is restated
here in a few lines: the handlers themselves are tested in test_burst_reserve_simple.py.

The costs are round numbers of a dear model, chosen so that finding and checking fifty positions costs more than the budget:
the run that showed the defect spent everything on the research before a Scorer could start.

Run:
    pytest tests/test_first_run_reaches_scores.py -v
"""
from __future__ import annotations

import heapq
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "shared" / "runtime" / "pi-harness" / "burst-budget.js"
sys.path.insert(0, str(ROOT / "shared" / "skills"))
import pi_spend_cap as cap  # noqa: E402

T0 = datetime(2026, 12, 10, 9, 0, tzinfo=timezone.utc).timestamp()
# first = the first call after a start, cost = a later call, seconds = how long a call takes, each = dollars for one position
PROFILE = {"scout": dict(first=.10, cost=.02, seconds=10, each=.06), "analista": dict(first=.10, cost=.02, seconds=20, each=.03),
           "scorer": dict(first=.15, cost=.05, seconds=10, each=.05), "capitano": dict(first=.10, cost=.02, seconds=20, each=None)}
SCOUTS, ANALYSTS, FIRST_PASS = 5, 3, 50
SCORER_FROM_S = 480   # the Scorer can start only eight minutes in: whatever held it, its share must still be there


def iso(moment: float) -> str:
    return datetime.fromtimestamp(moment, timezone.utc).isoformat()


@pytest.fixture
def reserve_rule():
    """decide() of the product, kept open in one Node process: a question a line, an answer a line."""
    code = ("const m=require(process.argv[1]);require('node:readline').createInterface({input:process.stdin}).on('line',l=>{"
            "const q=JSON.parse(l);let r;try{r=m.decide(q.d,q.role,q.active,q.calls,{},q.turn)}catch(e){r={error:String(e)}}"
            "process.stdout.write(JSON.stringify(r)+'\\n')})")
    child = subprocess.Popen(["node", "-e", code, str(MODULE)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)

    def ask(d, role, active, calls, turn):
        child.stdin.write(json.dumps(dict(d=d, role=role, active=active, calls=calls, turn=turn)) + "\n")
        child.stdin.flush()
        answer = json.loads(child.stdout.readline())
        assert "error" not in answer, answer
        return answer

    yield ask
    child.stdin.close()
    child.wait(timeout=10)


class Team:
    def __init__(self, home: Path, monkeypatch, ask, *, usd: float, reserve: bool):
        self.home, self.ask, self.usd, self.reserve = home, ask, usd, reserve
        (home / "state").mkdir(parents=True)
        (home / "logs").mkdir()
        self.flag = home / "logs" / "daily-halt.flag"
        self.config = {"active_provider": "anthropic", "providers": {"anthropic": {"auth_method": "api_key"}},
                       "team": {"budget": {"usd": usd, "duration_minutes": 30, "saved_at": iso(T0 - 60)}}}
        (home / "jht.config.json").write_text(json.dumps(self.config), encoding="utf-8")
        self.now, self.queue, self.order, self.events = T0, [], 0, []
        self.agents: dict[str, dict] = {}
        self.sample, self.last_stage = None, -1e9
        self.found = self.new = self.checked = self.scored = 0
        self.flying, self.stall, self.longest_stall = 0, 0.0, 0.0
        self.run = SimpleNamespace(state={"no_quota_declared": {"reason": "api_key"}}, now_h="", _bi_on=False, parsed=None,
                                   fail_reason="no_quota_data:api_key")
        self.api = SimpleNamespace(
            time=SimpleNamespace(time=lambda: self.now),
            session_exists=lambda name: name in self.agents or name in ("SENTINELLA", "ASSISTENTE"),
            jht_tmux_send=self.send, CAPITANO_SESSION="CAPITANO", SENTINELLA_SESSION="SENTINELLA",
            _read_config_json=lambda: self.config,
            _path=lambda name: self.flag if name == "DAILY_HALT_FLAG" else self.home,
            _daily_halt_active=lambda: self.flag.exists(), _activate_daily_halt=self.activate,
            _write_daily_halt_payload=self.write, list_tmux_sessions=lambda: list(self.agents))
        monkeypatch.setenv("JHT_HOME", str(home))
        monkeypatch.setattr(cap.pi_sessions, "usage_events",
                            lambda home, since=None, *a, **k: [e for e in self.events if since is None or e["ts"] >= since])
        monkeypatch.setattr(cap.pi_sessions, "search_events", lambda *a, **k: [])
        monkeypatch.setattr(cap.provider_credit, "exhausted", lambda *a, **k: None)
        monkeypatch.setattr(cap, "_chain", lambda home=None: {"scorer": self.checked, "analista": self.new, "scouts_done": self.full()})

    # --- what the bridge does for the brake
    def write(self, payload):
        self.flag.write_text(json.dumps(payload), encoding="utf-8")
        return True

    def activate(self, consumed, cap_pct, budget, extra=None):
        self.write(dict(consumed_pct=consumed, sessions=list(self.agents), **(extra or {})))
        return list(self.agents)

    def send(self, session, text):
        agent = self.agents.get(session)
        if agent and agent["state"] == "stop" and not self.flag.exists():   # a resume wakes the session it writes to
            agent.update(state="go", first=True)
            self.push(self.now + 2, "call", session)
        return True

    # --- the team
    def push(self, moment, kind, who=None):
        self.order += 1
        heapq.heappush(self.queue, (moment, self.order, kind, who))

    def full(self):
        return self.found >= FIRST_PASS

    def spawn(self, name):
        self.agents[name] = dict(state="go", first=True, calls=0, ended=0.0, bank=0.0, role=name.split("-")[0].lower())
        self.push(self.now + 5, "call", name)

    def pending(self):
        try:
            return json.loads((self.home / "state" / "pace-wake-queue.json").read_text(encoding="utf-8")).get("pending") or ()
        except (OSError, ValueError):
            return ()

    def has_work(self, role):
        return {"scout": not self.full(), "analista": self.new > 0, "scorer": self.checked > 0}.get(role, True)

    def may_start(self, role):
        """The check of the launcher: a session that starts comes last in the turn of its role."""
        if not self.reserve:
            return True
        if self.sample is None or self.now - self.sample[0] > 120:
            return False
        live = sum(1 for agent in self.agents.values() if agent["role"] == role)
        return self.ask(self.sample[1], role, live + 1, 1, live)["allowed"]

    def held(self, name):
        """The wait of a session before a request: no fresh reading, no room in its turn, or near the line with nothing read
        since its last call."""
        agent = self.agents[name]
        if not self.reserve or agent["role"] not in ("scout", "analista"):
            return False
        if self.sample is None or self.now - self.sample[0] > 120:
            return True
        at, pipeline = self.sample
        calls = 1 if at > agent["ended"] else agent["calls"] + 1
        same = sorted(n for n, other in self.agents.items() if other["role"] == agent["role"])
        turn = (same.index(name) + int(at // 60)) % len(same)
        answer = self.ask(pipeline, agent["role"], len(same), calls, turn)
        if not answer["allowed"] or (answer["near"] and at <= agent["ended"]):
            return True
        agent["calls"] = calls
        return False

    def on_roster(self, _):
        if not self.flag.exists():
            scouts = [name for name in self.agents if name.startswith("SCOUT")]
            stage = 60 if self.reserve else 0   # the staged starts of a dollar burst
            while len(scouts) < SCOUTS and self.now - self.last_stage >= stage and not self.full() and self.may_start("scout"):
                scouts.append("SCOUT-%d" % (len(scouts) + 1))
                self.spawn(scouts[-1])
                self.last_stage = self.now
                if stage:
                    break
            for number in range(1, ANALYSTS + 1):
                if "ANALISTA-%d" % number not in self.agents and self.may_start("analista"):
                    self.spawn("ANALISTA-%d" % number)
            if self.now - T0 >= SCORER_FROM_S and "SCORER-1" not in self.agents:
                self.spawn("SCORER-1")
        # a stall: money for some calls, work to do, the Scorer there, and no worker calling
        left = self.usd - sum(e["cost"] for e in self.events)
        work = not self.full() or self.new > 0 or self.checked > 0
        if not self.flag.exists() and "SCORER-1" in self.agents and work and not self.flying and left >= .2:
            self.stall += 10
            self.longest_stall = max(self.longest_stall, self.stall)
        else:
            self.stall = 0.0
        self.push(self.now + 10, "roster")

    def on_call(self, name):
        agent = self.agents[name]
        if agent["state"] != "go":
            return
        if self.flag.exists() or name in self.pending():
            agent["state"] = "stop"
            return
        if not self.has_work(agent["role"]):
            self.push(self.now + 5, "call", name)
            return
        if self.held(name):
            self.push(self.now + 1, "call", name)
            return
        profile = PROFILE[agent["role"]]
        agent["cost"] = profile["first"] if agent["first"] else profile["cost"]
        agent["was_first"], agent["first"] = agent["first"], False
        self.flying += agent["role"] != "capitano"
        self.push(self.now + profile["seconds"] * (1.5 if agent["was_first"] else 1), "done", name)

    def on_done(self, name):
        agent = self.agents[name]
        self.events.append(dict(ts=self.now, agent=name.lower(), session=name.lower(), model="m", provider="anthropic",
                                cost=agent["cost"], input=0, output=100, cache_read=0, cache_write=0))
        agent["ended"] = self.now
        self.flying -= agent["role"] != "capitano"
        each = PROFILE[agent["role"]]["each"]
        if each:
            agent["bank"] += 0 if agent["was_first"] else agent["cost"]
            while agent["bank"] >= each - 1e-9:
                if agent["role"] == "scout":
                    if self.full():
                        break
                    self.found += 1
                    self.new += 1
                elif agent["role"] == "analista":
                    if not self.new:
                        break
                    self.new -= 1
                    self.checked += 1
                else:
                    if not self.checked:
                        break
                    self.checked -= 1
                    self.scored += 1
                agent["bank"] -= each
        self.push(self.now + .5, "call", name)

    def on_look(self, _):
        was = self.flag.exists()
        cap.step(self.api, self.run, notify_user=lambda *a: None)
        snapshot = self.home / "state" / "spend-now.json"
        assert snapshot.exists(), "the brake wrote no reading: its look failed on the stand-ins of this test"
        read = json.loads(snapshot.read_text(encoding="utf-8"))
        assert "pipeline" in read, "the reading of the brake has no figures for the reserve"
        self.sample = (self.now, read["pipeline"])
        if was and not self.flag.exists() and self.agents["CAPITANO"]["state"] == "stop":
            self.send("CAPITANO", "")
        self.push(self.now + cap.look_every(self.home, self.now), "look")

    def go(self, minutes=35):
        self.spawn("CAPITANO")
        self.push(self.now + 5, "look")
        self.push(self.now + 1, "roster")
        end = T0 + minutes * 60
        while self.queue and self.queue[0][0] <= end:
            self.now, _, kind, who = heapq.heappop(self.queue)
            getattr(self, "on_" + kind)(who)
        by_role: dict[str, float] = {}
        for event in self.events:
            role = event["agent"].split("-")[0]
            by_role[role] = round(by_role.get(role, 0.0) + event["cost"], 3)
        return dict(found=self.found, waiting_check=self.new, waiting_score=self.checked, scored=self.scored,
                    spent=round(sum(by_role.values()), 3), by_role=by_role, longest_stall_s=self.longest_stall,
                    halted=self.flag.exists())


@pytest.mark.parametrize("usd", [3.5, 5.0])
def test_with_the_reserve_the_positions_found_reach_scores_before_the_budget_ends(tmp_path, monkeypatch, reserve_rule, usd):
    seen = Team(tmp_path / "home", monkeypatch, reserve_rule, usd=usd, reserve=True).go()
    assert seen["scored"] >= 5, seen
    assert seen["by_role"].get("scorer", 0) > 0 and seen["spent"] <= usd + .5, seen
    # whoever is held has a way out: with money, work and the Scorer there, the team is never still for minutes
    assert seen["longest_stall_s"] < 180, seen


@pytest.mark.parametrize("usd", [3.5, 5.0])
def test_without_the_reserve_the_research_spends_the_budget_before_a_single_score(tmp_path, monkeypatch, reserve_rule, usd):
    """The counter-proof: the same team and the same late Scorer with no reserve and no staged starts is the run that failed."""
    seen = Team(tmp_path / "home", monkeypatch, reserve_rule, usd=usd, reserve=False).go()
    assert seen["found"] >= 25 and seen["scored"] == 0, seen
    assert seen["halted"], seen
