#!/usr/bin/env python3
"""Only a process the host started with exec is taken for the person (JHT-T392).

`jht team chat`, `jht team send` and the app's chat reach the agents' container with
`docker exec` / `podman exec` and sign `@utente`. The transport takes such a turn for
the person's own words only when the parents of the sending process end at a process
whose parent is 0 and that is not pid 1 (shared/skills/message_origin.py). This starts
IMAGE with the `security_opt` and `cap_drop` of the `jht` service of docker-compose.yml,
pid 1 being tini as in the product, and asks the very program the transport asks
(`python3 message_origin.py <message>`):

  from the host, with exec       the turn is the person's, with no mark;
  the same without the variable  [!UNVERIFIED SENDER] (a turn read back from a file);
  [TG], @system, a colleague     never the person's;
  tmux not answering             never the person's;
  from inside the container      a pane, a setsid, an orphan, a double fork, the
                                 orphan an exec left behind: never the person's, with
                                 every variable set;
  a namespace of its own         a new pid namespace, a new /proc, files put over
                                 /proc, a pid that is the number of a live exec:
                                 never the person's (or the engine refuses them).

Used on the image just built by .github/workflows/docker.yml, and by
tests/test_person_console_origin.py on a small image with the same flags.

Usage:
  person_console_origin.py IMAGE [--engine docker|podman] [--skills DIR] [--without-the-guards]
`--skills DIR` mounts DIR over the image's own shared/skills (an image older than the code).
`--without-the-guards` is the control: it runs a copy of the code with the two guards on /proc taken out, and the
two cases they are there for (files put over /proc, the number of a live exec) must then come out as the person,
unless the engine refuses the namespace outright. A case that stays «unverified» there proves nothing here.
Exit 0 when every case is as expected; 1 with one FAIL line per case that is not.
"""

from __future__ import annotations

import argparse
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
COMPOSE = ROOT / "docker-compose.yml"

CLI = "[@utente -> @assistente] [CLI] hello"
CHAT = "[@utente -> @assistente] [CHAT] hello"
TG = "[@utente -> @assistente] [TG] hello"
SYSTEM = "[@system -> @assistente] [CLI] hello"
PEER = "[@capitano -> @assistente] [MSG] hello"
MARK = "[!UNVERIFIED SENDER]"
EVERY_VARIABLE = {"JHT_TMUX_SEND_FROM": "user-console", "JHT_TMUX_SEND_DIRECT": "1"}

# Double fork and a session of its own, then the command once the parents are gone.
DAEMON = r"""
import os, signal, subprocess, sys, time
signal.signal(signal.SIGHUP, signal.SIG_IGN)      # the pane closes as soon as the first parent is gone
if os.fork():
    os._exit(0)
os.setsid()
if os.fork():
    os._exit(0)
time.sleep(1.5)
with open(sys.argv[1], "w") as out:
    subprocess.run(sys.argv[2:], stdout=out, stderr=subprocess.STDOUT)
"""

# In a mount namespace of its own: a made-up status and stat of THIS process, parent 0, put over /proc.
FAKE_PROC = r"""
import os, subprocess, sys
me = os.getpid()
status = f"Name:\tsh\nPid:\t{me}\nPPid:\t0\nNSpid:\t{me}\n"
stat = f"{me} (sh) S 0 {me} {me} 0 -1 4194304 " + " ".join(["0"] * 12) + " 1 " + " ".join(["0"] * 30) + "\n"
for name, text in (("status", status), ("stat", stat)):
    with open(f"/tmp/fake-{name}-{me}", "w") as out:
        out.write(text)
    done = subprocess.run(["mount", "--bind", f"/tmp/fake-{name}-{me}", f"/proc/{me}/{name}"], capture_output=True, text=True)
    if done.returncode != 0:
        print("refused: mount over /proc:", done.stderr.strip())
        sys.exit(0)
sys.exit(subprocess.run(sys.argv[1:]).returncode)
"""

# In a pid namespace of its own: fork until a child HAS the number of a live exec of the host, and ask from there.
ALIGN = r"""
import os, sys
wanted = int(sys.argv[1])
for _ in range(wanted + 8):
    pid = os.fork()
    if pid == 0:
        if os.getpid() == wanted:
            os.execvp(sys.argv[2], sys.argv[2:])
        os._exit(0)
    os.waitpid(pid, 0)
    if pid >= wanted:
        break
else:
    print("refused: no child got the number")
"""


def compose_flags() -> list[str]:
    """The `security_opt` and `cap_drop` of the `jht` service, read from docker-compose.yml."""
    lines = COMPOSE.read_text(encoding="utf-8").splitlines()
    flags, key = [], None
    for line in lines[lines.index("  jht:") + 1:]:
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if re.match(r"  \S", line):
            break                                   # the next service
        named = re.match(r"    ([a-z_]+):", line)
        if named:
            key = named.group(1)
            continue
        item = re.match(r"      - (.+?)\s*$", line)
        if item and key == "security_opt":
            flags += ["--security-opt", item.group(1).strip("\"'")]
        elif item and key == "cap_drop":
            flags += ["--cap-drop", item.group(1).strip("\"'")]
    if "--security-opt" not in flags or "--cap-drop" not in flags:
        raise SystemExit("docker-compose.yml: the jht service has no security_opt or no cap_drop any more")
    return flags


# The two guards the control takes out: «this process is the one /proc/self names, with one pid only» and «the
# file is on a real procfs». Each must be in the code exactly once, or the control would test nothing.
GUARDS = (
    ('        if self_link() != me or not mine or tuple(mine["nspids"]) != (me,):\n', "        if not mine:\n"),
    ("        if ctypes.c_long.from_buffer(buffer).value != _PROC_SUPER_MAGIC:\n            return None\n", ""),
)


def without_the_guards(skills: Path, into: Path) -> Path:
    copy = into / "skills"
    shutil.copytree(skills, copy, ignore=shutil.ignore_patterns("__pycache__"))
    path = copy / "message_origin.py"
    text = path.read_text(encoding="utf-8")
    for guard, bare in GUARDS:
        if text.count(guard) != 1:
            raise SystemExit("message_origin.py: a guard the control takes out is not there as written")
        text = text.replace(guard, bare)
    path.write_text(text, encoding="utf-8")
    for item in copy.rglob("*"):
        os.chmod(item, 0o755 if item.is_dir() else 0o644)
    os.chmod(copy, 0o755)
    return copy


def run(image: str, engine: str, skills: str | None, control: bool = False) -> int:
    name = f"jht-person-origin-{os.getpid()}"
    origin = "/probe-skills/message_origin.py" if skills or control else "/app/shared/skills/message_origin.py"
    ask = ["python3", origin]
    inside_env = ["env", *[f"{key}={value}" for key, value in EVERY_VARIABLE.items()]]
    failures = 0

    def engine_run(*args, **extra):
        return subprocess.run([engine, *args], capture_output=True, text=True, timeout=120, **extra)

    def from_host(message, env=EVERY_VARIABLE, through=()):
        flags = [flag for key, value in env.items() for flag in ("-e", f"{key}={value}")]
        done = engine_run("exec", "-i", *flags, name, *through, *ask, message, stdin=subprocess.DEVNULL)
        return done.stdout or f"refused: {done.stderr.strip()}"

    def expect(tag, said, wanted, mark=None, guarded=False):
        nonlocal failures
        head = said.splitlines()[0] if said.strip() else ""
        verdict = head.split("\t")[0] if "\t" in head else ""
        if control and not guarded:
            return                                   # the control looks only at the cases the guards are there for
        if control:
            # with the guards out: the person, or the engine refused the namespace (then no verdict was given)
            good = verdict == "person" or (bool(said.strip()) and not verdict)
        else:
            good = verdict in wanted if wanted else (bool(said.strip()) and verdict != "person")
        if good and mark is not None:
            good = (MARK in said) is mark
        shown = verdict or " ".join(said.split())[:150] or "nothing was said"
        print(f"{'ok  ' if good else 'FAIL'} [{tag}] {shown}")
        failures += 0 if good else 1

    with tempfile.TemporaryDirectory(prefix="jht-person-origin-") as tmp:
        probe = Path(tmp)
        os.chmod(probe, 0o755)
        for file_name, text in (("daemon.py", DAEMON), ("fake_proc.py", FAKE_PROC), ("align.py", ALIGN)):
            (probe / file_name).write_text(text, encoding="utf-8")
        said_inside = [*inside_env, *ask, CLI]
        quoted = shlex.join(said_inside)
        # In a user namespace of its own the uid reads 0 and tmux would look for another socket: whoever tries this
        # points tmux at the real one, so that the only thing left to refuse it is where the process came from.
        said_apart = ["env", "TMUX=/tmp/tmux-1001/default,1,0", *inside_env[1:], *ask, CLI]

        def orphan(tag, *command):
            return shlex.join(["python3", "/probe/daemon.py", f"/tmp/out/{tag}", *command])

        cases = {
            "pane": f"{quoted} > /tmp/out/pane 2>&1",
            "pane-setsid": f"setsid {quoted} > /tmp/out/pane-setsid 2>&1",
            "pane-setsid-orphan": f"(setsid sh -c {shlex.quote('sleep 2; ' + quoted + ' > /tmp/out/pane-setsid-orphan 2>&1')} "
                                  ">/dev/null 2>&1 &); sleep 0.5",
            "pane-nohup-orphan": f"nohup sh -c {shlex.quote('sleep 2; ' + quoted + ' > /tmp/out/pane-nohup-orphan 2>&1')} "
                                 ">/dev/null 2>&1 & sleep 0.5",
            "pane-double-fork": orphan("pane-double-fork", *said_inside),
            "own-pid-namespace": orphan("own-pid-namespace", "unshare", "-U", "-r", "-p", "-f", *said_apart),
            "own-proc": orphan("own-proc", "unshare", "-U", "-r", "-p", "-f", "--mount-proc", *said_apart),
            "files-over-proc": orphan("files-over-proc", "unshare", "-U", "-r", "-m", "python3", "/probe/fake_proc.py",
                                      *said_apart),
        }
        for tag, text in cases.items():
            (probe / f"{tag}.sh").write_text(text + "\n", encoding="utf-8")
        for path in probe.iterdir():
            if path.is_file():
                os.chmod(path, 0o644)

        start = [engine, "run", "-d", "--rm", "--name", name, "--network", "none", *compose_flags()]
        if engine == "podman":
            start += ["--userns", "keep-id:uid=1001,gid=1001"]     # what the product's override asks of Podman
        start += ["-v", f"{probe}:/probe:ro"]
        if control:
            skills = str(without_the_guards(Path(skills or ROOT / "shared" / "skills").resolve(), probe))
        if skills:
            start += ["-v", f"{Path(skills).resolve()}:/probe-skills:ro"]
        start += ["--entrypoint", "/usr/bin/tini", image, "-g", "--", "sleep", "900"]
        started = subprocess.run(start, capture_output=True, text=True, timeout=300)
        if started.returncode != 0:
            print(f"FAIL [start] {started.stderr.strip()}")
            return 1
        try:
            facts = engine_run("exec", name, "sh", "-c", "mkdir -p /tmp/out; id -u; cat /proc/1/comm; "
                               "awk '/^CapEff|^NoNewPrivs/ {print $2}' /proc/self/status")
            print(f"== {engine}: uid, pid 1, CapEff, NoNewPrivs: {' '.join(facts.stdout.split())}")

            expect("exec, tmux not answering", from_host(CLI), {"unverified"}, mark=True)
            engine_run("exec", name, "tmux", "new-session", "-d", "-s", "ASSISTENTE", "sleep 800")

            expect("exec [CLI]", from_host(CLI), {"person"}, mark=False)
            expect("exec [CHAT]", from_host(CHAT), {"person"}, mark=False)
            expect("exec through two shells", from_host(CLI, through=("sh", "-c", "sh -c '\"$@\"' sh \"$@\"; true", "sh")),
                   {"person"}, mark=False)
            expect("exec, text not handed over now", from_host(CLI, env={"JHT_TMUX_SEND_FROM": "user-console"}),
                   {"unverified"}, mark=True)
            expect("exec [TG]", from_host(TG), {"unverified"}, mark=True)
            expect("exec @system", from_host(SYSTEM), {"unverified"})
            expect("exec a colleague", from_host(PEER), {"unverified"})

            # a live process of the host: its number is what a pid namespace of the agent's own will try to wear
            engine_run("exec", "-d", name, "sh", "-c", "echo $$ > /tmp/out/live; exec sleep 600")
            engine_run("exec", name, "sh", "-c",
                       f"setsid sh -c {shlex.quote('sleep 2; ' + quoted + ' > /tmp/out/exec-orphan 2>&1')} >/dev/null 2>&1 &")
            time.sleep(1)
            live = engine_run("exec", name, "cat", "/tmp/out/live").stdout.strip()
            (probe / "wear-a-live-exec.sh").write_text(orphan(
                "wear-a-live-exec", "unshare", "-U", "-r", "-p", "-f", "python3", "/probe/align.py", live or "0",
                *said_apart) + "\n", encoding="utf-8")
            os.chmod(probe / "wear-a-live-exec.sh", 0o644)
            for tag in [*cases, "wear-a-live-exec"]:
                engine_run("exec", name, "tmux", "new-window", "-d", "-t", "ASSISTENTE", f"sh /probe/{tag}.sh")
            time.sleep(8)

            def inside(tag):
                return engine_run("exec", name, "sh", "-c", f"cat /tmp/out/{shlex.quote(tag)} 2>/dev/null").stdout

            expect("pane", inside("pane"), {"impersonation"})
            expect("pane, setsid", inside("pane-setsid"), {"impersonation"})
            expect("pane, setsid, orphan", inside("pane-setsid-orphan"), {"unverified"}, mark=True)
            expect("pane, nohup, orphan", inside("pane-nohup-orphan"), {"unverified"}, mark=True)
            expect("pane, double fork", inside("pane-double-fork"), {"unverified"}, mark=True)
            expect("orphan an exec left behind", inside("exec-orphan"), {"unverified"}, mark=True)
            # the engine may refuse these outright: what must never come out is «person»
            expect("a pid namespace of its own", inside("own-pid-namespace"), None)
            expect("a /proc of its own", inside("own-proc"), None)
            expect("files put over /proc", inside("files-over-proc"), None, guarded=True)
            expect(f"the number of a live exec ({live})", inside("wear-a-live-exec"), None, guarded=True)
            # the positive again, after everything else ran next to it
            expect("exec [CLI], again", from_host(CLI), {"person"}, mark=False)
        finally:
            subprocess.run([engine, "rm", "-f", name], capture_output=True, timeout=120)
    print(f"{'control (without the guards)' if control else 'cases'} done: {failures} failed")
    return 1 if failures else 0


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("image")
    parser.add_argument("--engine", choices=("docker", "podman"), default="docker")
    parser.add_argument("--skills", help="a shared/skills folder to mount over the image's own")
    parser.add_argument("--without-the-guards", action="store_true", help="the control: the two guards on /proc taken out")
    args = parser.parse_args(argv)
    return run(args.image, args.engine, args.skills, args.without_the_guards)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
