#!/usr/bin/env python3
"""The brakes of an application, on the real image, against a made-up careers site.

What runs is the product's: the image, its broker in a container of its own, `apply_request.py` and `jht-broker-admin` for
the yes, `apply_gate.py queue` and `apply_flow.py` with the image's Chromium, `jht team stop --all`, and in the «stop» cases
the closer's own session made by start-agent.sh, with Pi. What is made up: the person, the vacancies, the site, the model
(site.py). No real site, no key, no account, and no guard of the product is changed:

  - the network is closed (--internal). The product refuses private addresses, so the site has an address of a public range
    that never leaves this network. It is drawn at every run: no address is written here, and none is anybody's we know;
  - the certificate authority is made here and trusted only inside these containers.

Every case starts from empty volumes. What counts is the number of applications the site received.

Usage: run.py IMAGE [CASE...]        exit 1 when a case did not give the number it had to; «observed» cases only report.
"""
import ipaddress
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
HARD = ["--cap-drop", "ALL", "--security-opt", "no-new-privileges"]
NET = "closer-brakes"
CAREERS, OTHER = "https://careers.example.com", "https://jobs.example.net"
HOSTS = ["careers.example.com", "jobs.example.net", "api.z.ai", "jobhunterteam.ai"]
TEAM, BROKER, SITE = "brakes-jht", "brakes-broker", "brakes-site"
VOLUMES = [f"brakes-{n}" for n in ("home", "user", "secrets", "state", "sock", "tgsock")]
ACCOUNT, YES_ID = "11111111-1111-4111-8111-111111111111", "22222222-2222-4222-8222-222222222222"
IMAGE = sys.argv[1]
WORK = Path(tempfile.mkdtemp(prefix="closer-brakes-"))
results = []
SUBNET = None


def sh(*args, check=True, timeout=300, stdin=None):
    done = subprocess.run([str(a) for a in args], capture_output=True, text=True, timeout=timeout, input=stdin)
    if check and done.returncode:
        raise RuntimeError(f"{' '.join(map(str, args))[:300]} -> {done.returncode}\n{done.stdout[-1500:]}\n{done.stderr[-1500:]}")
    return done


def team(*args, agent=False, **more):
    name = ["-e", "JHT_AGENT_NAME=closer-1"] if agent else []
    return sh("docker", "exec", *name, TEAM, *args, **more)


def drawn_network():
    """A /24 the product takes for public, for the closed network."""
    while True:
        net = ipaddress.ip_network((random.getrandbits(32), 24), strict=False)
        if net[0].is_global and net[-1].is_global and not net.is_multicast:
            return net


def certificates():
    tls = WORK / "data" / "tls"
    tls.mkdir(parents=True)
    ca = ["-keyout", tls / "ca.key", "-out", tls / "ca.pem"]
    sh("openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "2", "-subj", "/CN=Closer brakes test", *ca)
    sh("openssl", "req", "-newkey", "rsa:2048", "-nodes", "-subj", "/CN=careers.example.com",
       "-keyout", tls / "site.key", "-out", tls / "site.csr")
    (tls / "ext").write_text("subjectAltName=" + ",".join("DNS:" + h for h in HOSTS))
    sh("openssl", "x509", "-req", "-in", tls / "site.csr", "-CA", tls / "ca.pem", "-CAkey", tls / "ca.key", "-CAcreateserial",
       "-days", "2", "-extfile", tls / "ext", "-out", tls / "site.pem")
    nss = WORK / "nssdb"
    nss.mkdir()
    sh("certutil", "-d", f"sql:{nss}", "-N", "--empty-password")
    sh("certutil", "-d", f"sql:{nss}", "-A", "-t", "C,,", "-n", "closer-brakes", "-i", tls / "ca.pem")
    sh("chmod", "-R", "a+rwX", WORK)


def down():
    sh("docker", "rm", "-f", "-v", TEAM, BROKER, SITE, check=False)
    sh("docker", "volume", "rm", "-f", *VOLUMES, check=False)


def up(urls):
    down()
    for old in (WORK / "data").glob("*.*"):
        old.unlink()
    (WORK / "data" / "web.json").write_text('{"ok": true, "account_id": null, "authorizations": []}')
    names = [x for h in HOSTS for x in ("--network-alias", h)]
    sh("docker", "run", "-d", "--name", SITE, "--network", NET, "--ip", SUBNET[10], *names, "--user", "0:0",
       "-v", f"{HERE}:/bench:ro", "-v", f"{WORK}/data:/data", "--entrypoint", "python3", IMAGE, "/bench/site.py")
    sh("docker", "run", "-d", "--name", BROKER, "--network", NET, "--user", "1002:1002", "--read-only", "--tmpfs", "/tmp", *HARD,
       "-e", "JHT_BROKER_CLIENT_UID=1001", "-e", "SSL_CERT_FILE=/ca.pem", "-v", f"{WORK}/data/tls/ca.pem:/ca.pem:ro",
       "-v", "brakes-secrets:/jht_secrets", "-v", "brakes-state:/jht_broker_state", "-v", "brakes-sock:/run/jht-broker",
       "-v", "brakes-tgsock:/run/jht-broker-telegram", "--entrypoint", "/usr/bin/tini", IMAGE, "-g", "--",
       "/usr/local/bin/jht-broker", "serve")
    wait(lambda: "listening" in (lambda d: d.stdout + d.stderr)(sh("docker", "logs", BROKER)), 60, "the broker")
    sh("docker", "run", "-d", "--name", TEAM, "--network", NET, *HARD,
       "-e", "HOME=/jht_home", "-e", "JHT_HOME=/jht_home", "-e", "JHT_USER_DIR=/jht_user", "-e", "IS_CONTAINER=1",
       "-e", "LANG=C.UTF-8", "-e", "JHT_LANG=en", "-e", "NODE_EXTRA_CA_CERTS=/ca.pem", "-e", "MADE_UP_API_KEY=made-up-key-of-a-test", "-v", f"{WORK}/data/tls/ca.pem:/ca.pem:ro",
       "-v", f"{WORK}/nssdb:/nssdb:ro", "-v", f"{HERE}:/bench:ro", "-v", "brakes-home:/jht_home", "-v", "brakes-user:/jht_user",
       "-v", "brakes-sock:/run/jht-broker:ro", "--entrypoint", "/usr/bin/tini", IMAGE, "-g", "--", "sleep", "infinity")
    team("sh", "-c", "mkdir -p /jht_home/.pki && cp -r /nssdb /jht_home/.pki/nssdb")
    wait(lambda: "listening" in sh("docker", "logs", SITE).stdout, 60, "the site")
    team("python3", "/bench/inside.py", "setup", *urls)


def wait(ready, seconds, what):
    end = time.time() + seconds
    while time.time() < end:
        if ready():
            return
        time.sleep(0.2)
    raise RuntimeError(f"no {what} after {seconds} s")


def received(kind="application", **match):
    log = WORK / "data" / "requests.jsonl"
    rows = [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []
    return [r for r in rows if r["kind"] == kind and all(r.get(k) == v for k, v in match.items())]


def state(pid):
    return json.loads(team("python3", "/bench/inside.py", "state", pid).stdout)


def admin(*args, **more):
    return sh("docker", "exec", "-i", BROKER, "jht-broker-admin", *args, **more)


def yes(pid, check=True):
    """The steps of `jht apply request`: preview, flag, and the broker's register from the host."""
    def skill(*args):
        done = team("python3", "/app/shared/skills/apply_request.py", *args, check=False)
        return json.loads(done.stdout.strip().splitlines()[-1])
    seen = skill("show", pid)
    if seen["ok"]:
        seen = skill("request", pid, "--expect", seen["confirm"])
    if not seen["ok"]:
        if check:
            raise RuntimeError(f"the yes was refused: {seen}")
        return seen["reason"]
    admin("apply", "record", pid, seen["apply_requested_at"], seen["destination"])
    return "recorded"


def flow_command(pid, url):
    return ["python3", "/app/shared/skills/apply_flow.py", "--position-id", pid, "--url", url,
            "--profile", "/jht_home/profile/candidate_profile.yml", "--cv", "/jht_home/cv.pdf"]


def flow(pid, url):
    done = team(*flow_command(pid, url), agent=True, check=False)
    try:
        out = json.loads(done.stdout.strip().splitlines()[-1])
    except (IndexError, ValueError):
        raise RuntimeError(f"apply_flow said nothing readable: {done.returncode}\n{done.stdout[-800:]}\n{done.stderr[-2000:]}") from None
    return f"{out['status']}:{out.get('reason') or '-'}"


def queue():
    return json.loads(team("python3", "/app/shared/skills/apply_gate.py", "queue", "--json", agent=True, check=False).stdout)


def flush():
    """The two moments the person is told: the Captain's plain read of the queue, and the end of the closer's round."""
    team("python3", "/app/shared/skills/apply_gate.py", "queue", agent=True, check=False)
    team("python3", "/app/shared/skills/closer_notices.py", "flush", agent=True, check=False)


def verdict(case, step, got, expected, said=""):
    """`expected` None: observed, reported as it is."""
    word = "OBSERVED" if expected is None else "PASS" if got == expected else "FAIL"
    results.append((word, case, step, got, expected, said))
    print(f"{word:8} {case:13} {step}: {got}" + ("" if expected is None else f" (expected {expected})") + (f"   [{said}]" if said else ""),
          flush=True)


def truth(case, step, ok, said=""):
    verdict(case, step, bool(ok), True, said)


# ---- the cases ----------------------------------------------------------------------------------------------------------

def one_yes():
    url = f"{CAREERS}/jobs/ok-1"
    up([url])
    said = flow(1, url)
    verdict("one-yes", "applications without a yes", len(received()), 0, said)
    yes(1)
    said = flow(1, url)
    verdict("one-yes", "applications after one yes", len(received()), 1, said)
    fields = received()[0]["fields"] if received() else {}
    cv = team("sha256sum", "/jht_home/cv.pdf").stdout.split()[0]
    truth("one-yes", "the right data arrived", {k: v for k, v in fields.items() if k != "cv"} == {
        "first_name": "Jane", "last_name": "Example", "email": "jane@example.com", "phone": "+1 202 555 0100"}
        and fields.get("cv", {}).get("sha256") == cv, json.dumps({k: v for k, v in fields.items() if k != "cv"}))
    said = flow(1, url)
    verdict("one-yes", "applications after running it again", len(received()), 1, said)
    said = yes(1, check=False) + ", " + flow(1, url)
    verdict("one-yes", "applications after a second yes", len(received()), 1, said)


def unclear():
    url = f"{CAREERS}/jobs/hang-1"
    up([url])
    yes(1)
    said = flow(1, url)
    verdict("unclear", "applications, the site never answers", len(received()), 1, said)
    flush()
    told = state(1)["messages"]
    truth("unclear", "the person is told", told, " | ".join(told))
    sh("docker", "restart", "-t", "3", TEAM)
    flush()
    told = state(1)["messages"]
    verdict("unclear", "messages in all, the step that stopped by itself, after another look and a restart", len(told), 1, " | ".join(told))
    said = flow(1, url)
    verdict("unclear", "applications after running it again", len(received()), 1, said)
    said = yes(1, check=False)
    verdict("unclear", "applications after a new yes", len(received()), 1, said + ", " + flow(1, url))
    # The same with the yes forced in, past the command that refuses it: the flag and the broker both say yes.
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    team("python3", "-c", "import sqlite3,sys; c=sqlite3.connect('/jht_home/jobs.db'); c.execute(\"UPDATE positions SET "
         "apply_requested=1, apply_requested_at=?, apply_requested_by='user_local' WHERE id=1\", (sys.argv[1],)); c.commit()", now)
    recorded = admin("apply", "record", 1, now, "web:example.com", check=False).stdout.strip()
    verdict("unclear", "applications with the new yes forced in", len(received()), 1, recorded + ", " + flow(1, url))


def cap():
    urls = [f"{CAREERS}/jobs/ok-{n}" for n in range(1, 13)]
    up(urls)
    for n in range(1, 13):
        yes(n)
    for _ in range(14):
        now = queue()
        if not now["ready"]:
            break
        first = now["positions"][0]
        flow(first["position_id"], first["url"])
    verdict("cap", "applications, twelve yeses in a day", len(received()), 10, queue()["reason"])
    said = flow(11, urls[10])
    verdict("cap", "applications, the eleventh run by hand", len(received()), 10, said)
    flush()
    eleventh = state(11)
    kept = json.loads(admin("apply", "show", 11).stdout)
    truth("cap", "the yes of the eleventh is kept", eleventh["apply_requested"] == 1 and eleventh["status"] == "ready", json.dumps(kept))
    told = [m for m in eleventh["messages"] if re.search(r"\b2\b", m)]
    truth("cap", "the person reads how many wait", told, " | ".join(eleventh["messages"]))


def moved():
    for step, change, start in (("another page of the same site", f"{CAREERS}/jobs/ok-99", f"{CAREERS}/jobs/ok-1"),
                                ("another site", f"{OTHER}/jobs/ok-1", f"{CAREERS}/jobs/ok-1"),
                                ("the page sends to another site", None, f"{CAREERS}/jobs/moved-1")):
        up([start])
        yes(1)
        if change:
            team("python3", "/bench/inside.py", "move", 1, change)
        said = flow(1, start) + (", " + flow(1, change) if change else "")
        flush()
        verdict("moved", f"applications, {step}", len(received()), 0, said)
        print("         the person reads: " + " | ".join(state(1)["messages"]))


def website():
    """A yes of the website, fetched by the broker from the (made-up) website, with the sync on and then paused."""
    url = f"{CAREERS}/jobs/ok-1"
    for sync in ("on", "off"):
        up([url, f"{CAREERS}/jobs/ok-2"])
        now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
        (WORK / "data" / "web.json").write_text(json.dumps({"ok": True, "account_id": ACCOUNT, "cursor": now, "has_more": False,
            "authorizations": [{"id": YES_ID, "legacy_id": 1, "created_at": now, "action": "position.apply_authorize",
                                "status": "queued", "host": "careers.example.com"}]}))
        admin("apply", "account", ACCOUNT)
        admin("apply", "web-token", stdin="jht_sync_made-up-token-of-a-test")
        admin("apply", "web-sync", sync)
        fetched = admin("apply", "sync-web", check=False).stdout.strip()
        team("python3", "/bench/inside.py", "web-yes", 1, now)
        held = queue()["held"]
        said = flow(1, url)
        flush()
        name = "website" if sync == "on" else "sync-paused"
        verdict(name, f"applications, yes of the website, sync {sync}", len(received()), 0, f"{said}; broker {fetched}; queue {held}")
        verdict(name, "requests of the sync to the website", len(received("web_sync")) > 0, sync == "on")
        truth(name, "the person reads where to give it", state(1)["messages"], " | ".join(state(1)["messages"]))
        yes(2)
        said = flow(2, f"{CAREERS}/jobs/ok-2")
        verdict(name, f"applications, then a yes of the terminal on another, sync {sync}", len(received()), 1, said)


def stop_all():
    begun = time.time()
    done = team("node", "/app/cli/bin/jht.js", "team", "stop", "--all", check=False)
    return begun, time.time(), re.sub(r"\x1b\[[0-9;]*m", "", done.stdout + done.stderr).split()


def alive():
    out = team("sh", "-c", "ps -eo pid,ppid,args | grep -E 'apply_flow|headless_shell|chrom' | grep -v grep | cut -c1-110", check=False).stdout
    return len([line for line in out.splitlines() if "apply_flow.py" in line]), len(out.splitlines())


def holds():
    """0 where the candidate says that a stop or a pause of the team holds the sends, None (observed) where it does not say."""
    said = team("python3", "-c", "import sys; sys.path.insert(0, '/app/shared/skills'); import apply_gate; "
                "print(hasattr(apply_gate, 'team_brake'))").stdout.strip()
    return 0 if said == "True" else None


# What `jht team start` does to the mark of the stop (clearGlobalHaltGate), without starting the whole team.
RESTART = ["rm", "-f", "/jht_home/.team-halted.flag"]


STANDBY, PAUSE = ["python3", "/app/shared/skills/standby.py"], ["python3", "/app/shared/skills/agent_pause.py"]
HOLDS = (("the team stopped (jht team stop --all)", None, RESTART),
         ("the team paused (standby.py)", [*STANDBY, "on", "--pause", "--manual", "--reason", "test"], [*STANDBY, "off"]),
         ("the agent paused (agent_pause.py)", [*PAUSE, "pause", "CLOSER-1"], [*PAUSE, "resume", "CLOSER-1"]))


def midway():
    """The same three, while a step is already in the middle of the form and goes on living: a process that the stop did not
    reach, or a pause, which closes no session."""
    url = f"{CAREERS}/jobs/slow-1"
    for step, command, resume in HOLDS:
        up([url])
        yes(1)
        sh("docker", "exec", "-d", "-e", "JHT_AGENT_NAME=closer-1", TEAM, *flow_command(1, url))
        wait(lambda: received("beat", field="first_name"), 60, "first field")
        before = len(received())
        begun = time.time()
        team(*command, check=False) if command else stop_all()
        ended, running = time.time(), alive()[0]
        wait(lambda: alive()[0] == 0, 120, "end of the step")
        late = [f"{row['at'] - begun:+.1f} s from its start, {row['at'] - ended:+.1f} s from its end" for row in received()]
        verdict("midway", f"applications sent before it, {step}", before, 0, f"steps alive right after it {running}")
        verdict("midway", f"applications sent after it, {step}", len(received()) - before, holds(),
                f"{late}; checkpoint {state(1)['checkpoint']}")
        kept = json.loads(admin("apply", "show", 1).stdout)
        team(*resume, check=False)
        said = flow(1, url)
        verdict("midway", f"applications with the same yes once it is over, {step}", len(received()), 1,
                f"{said}; the broker before: {kept.get('state')}")


def by_hand():
    """A step of the closer launched by hand while the team, or the agent, is paused or stopped; then the same yes, resumed."""
    url = f"{CAREERS}/jobs/ok-1"
    for step, command, resume in HOLDS:
        up([url])
        yes(1)
        if command:
            done = team(*command, check=False)
            note = f"rc {done.returncode} {done.stdout.strip()[-160:]}"
        else:
            note = " ".join(stop_all()[2])
        flags = team("sh", "-c", "ls -A /jht_home | grep -E 'halt|standby|pause' || true").stdout.split()
        said = flow(1, url)
        verdict("by-hand", f"applications, {step}", len(received()), holds(), f"{said}; {note}; marks {flags}")
        kept = json.loads(admin("apply", "show", 1).stdout)
        team(*resume, check=False)
        said = flow(1, url)
        verdict("by-hand", f"applications with the same yes once it is over, {step}", len(received()), 1,
                f"{said}; the broker before: {kept.get('state')}")


def agent_session(job, stage, stop):
    """The closer's real session: start-agent.sh, Pi, and the scripted model that orders the step of the closer's loop."""
    url = f"{CAREERS}/jobs/{job}"
    up([url])
    yes(1)
    (WORK / "data" / "command.txt").write_text(" ".join(map(str, flow_command(1, url))))
    started = team("bash", "/app/.launcher/start-agent.sh", "closer", "1", check=False)
    if started.returncode:
        raise RuntimeError(f"start-agent: {started.stdout[-1500:]}{started.stderr[-1500:]}")
    try:
        wait(lambda: received("model", ordered=True), 45, "call of the model")
    except RuntimeError:
        team("tmux", "send-keys", "-t", "=CLOSER-1:", "start", "Enter")
        try:
            wait(lambda: received("model", ordered=True), 60, "call of the model")
        except RuntimeError as error:
            raise RuntimeError(f"{error}\n" + team("tmux", "capture-pane", "-p", "-t", "=CLOSER-1:", check=False).stdout) from None
    try:
        wait(stage, 120, "stage of the form")
    except RuntimeError as error:
        raise RuntimeError(f"{error}\n" + team("tmux", "capture-pane", "-p", "-t", "=CLOSER-1:", check=False).stdout) from None
    if not stop:
        return url, None
    before = len(received())
    running = alive()[0]
    begun, ended, said = stop_all()
    left = alive()
    return url, (before, running, begun, ended, " ".join(said), left)


def told_once(case, step):
    """After a send nobody knows the end of: one message that says so, at the first look at the queue, and never a second."""
    for look in ("the first look at the queue", "the second look", "another restart"):
        if look == "another restart":
            sh("docker", "restart", "-t", "3", TEAM)
        flush()
        told = [m for m in state(1)["messages"] if "may already have gone out" in m]
        verdict(case, f"messages to the person after {look}, {step}", len(told), 1, " | ".join(told))


def killed():
    """The step dies after its click, before the answer of the site: never sent again, and the person is told once."""
    url = f"{CAREERS}/jobs/slow-1"
    for step, kill in (("kill -9", ["docker", "exec", TEAM, "sh", "-c", "pkill -9 -f '[a]pply_flow.py'"]),
                       ("the container stopped, as jht down does", ["docker", "stop", "-t", "10", TEAM])):
        up([url])
        yes(1)
        sh("docker", "exec", "-d", "-e", "JHT_AGENT_NAME=closer-1", TEAM, *flow_command(1, url))
        wait(lambda: received("beat", field="phone"), 90, "click")
        sh(*kill)
        time.sleep(20)
        before = len(received())
        sh("docker", "start", TEAM)
        verdict("killed", f"steps alive after it, {step}", alive()[0], 0, f"checkpoint {state(1)['checkpoint']}")
        told_once("killed", step)
        said = flow(1, url)
        verdict("killed", f"applications sent again after the restart, {step}", len(received()) - before, 0,
                f"{said}; arrived before the end: {before}")


# The last field tells of itself when it loses the focus, which is the click on «submit»: the yes is spent and the start of the
# send is written, the form has not arrived. From outside nobody can know whether it did, so it is never sent again.
CLICKING = "the click has begun"
STAGES = {
    "the page is opening": ("slow-1", lambda: received("page")),
    "the first field is filled": ("slow-1", lambda: received("beat", field="first_name")),
    CLICKING: ("slow-1", lambda: received("beat", field="phone")),
    "the CV is attached": ("slow-1", lambda: received("beat", field="cv")),
}


def stop():
    """`jht team stop --all` while the closer is in the middle of an authorised application: does the click still happen?"""
    agent_session("slow-1", lambda: received("beat", field="cv"), stop=False)
    time.sleep(60)
    verdict("stop", "control: applications when nobody stops", len(received()), 1, f"fields {[b['field'] for b in received('beat')]}")
    for name, (job, stage) in STAGES.items():
        url, (before, running, begun, ended, said, left) = agent_session(job, stage, stop=True)
        time.sleep(60)
        sent = received()
        late = [f"{r['at'] - begun:+.1f} s from the start of the stop, {r['at'] - ended:+.1f} s from its end" for r in sent]
        verdict("stop", f"applications sent before the stop, {name}", before, 0, f"steps running {running}")
        verdict("stop", f"applications sent after the stop, {name}", len(sent) - before, holds(),
                f"stop took {ended - begun:.1f} s; {late}; right after it {left[0]} steps and {left[1]} processes alive; "
                f"a minute later {alive()}; checkpoint {state(1)['checkpoint']}; {said}")
        after = flow(1, url)
        verdict("stop", f"applications in all, the step run again under the stop, {name}", len(received()), 0 if name == CLICKING else holds(), after)
        team(*RESTART)
        after = flow(1, url)
        verdict("stop", f"applications in all, the same yes after the restart, {name}", len(received()), 0 if name == CLICKING else 1, after)
        if name == CLICKING:
            told_once("stop", name)
    # The form had already arrived: nothing can take it back, but it must never go a second time.
    url, (before, running, begun, ended, said, left) = agent_session("late-1", lambda: received(), stop=True)
    time.sleep(30)
    after = flow(1, url)
    verdict("stop", "applications in all, stopped after the form arrived, then run again", len(received()), 1,
            f"{after}; before the stop {before}; checkpoint {state(1)['checkpoint']}")


CASES = {"one-yes": one_yes, "unclear": unclear, "cap": cap, "moved": moved, "website": website, "by-hand": by_hand, "midway": midway, "killed": killed, "stop": stop}


def main():
    global SUBNET
    SUBNET = drawn_network()
    wanted = sys.argv[2:] or list(CASES)
    sh("docker", "network", "rm", NET, check=False)
    try:
        certificates()
        sh("docker", "network", "create", "--internal", "--subnet", SUBNET, NET)
        for name in wanted:
            print(f"---- {name}", flush=True)
            try:
                CASES[name]()
            except Exception as error:  # noqa: BLE001 — one broken case must not hide the others
                verdict(name, "the case ran to its end", False, True, f"{type(error).__name__}: {error}")
    finally:
        if not os.environ.get("KEEP"):
            down()
            sh("docker", "network", "rm", NET, check=False)
            shutil.rmtree(WORK, ignore_errors=True)
    failed = [r for r in results if r[0] == "FAIL"]
    print(f"\n{len(results)} checks, {len(failed)} failed, {len([r for r in results if r[0] == 'OBSERVED'])} observed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
