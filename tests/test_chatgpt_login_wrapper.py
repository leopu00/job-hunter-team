"""Lazy POSIX callback bridge: core image, busy/dead relay, no-login setup and SIGINT cleanup."""
import os
import signal
import subprocess
import time
from pathlib import Path

import pytest
from wrapper_texts import say_functions

ROOT = Path(__file__).resolve().parent.parent
SOURCE = (ROOT / "scripts/jht-wrapper.sh").read_text()
FUNCTIONS = SOURCE[SOURCE.index("CHATGPT_LOGIN_HELPER="):SOURCE.index("# The setup in the container:")]
URL = ('https://auth.openai.com/api/accounts/authorize?client_id=dynamic_agent_client&agent_name_hint=Pi&ext_agent_host_id=urn%3Auuid%3A00000000-0000-4000-8000-000000000001'
       '&response_type=code&redirect_uri=http%3A%2F%2F127.0.0.1%3A1455%2Fauth%2Fcallback&resource=https%3A%2F%2Fapi.openai.com%2Fv1'
       '&scope=openid+profile+email+offline_access+resource.invoke+chatgpt.tokens.use.direct&state=' + 'b' * 43
       + '&code_challenge=' + 'a' * 43 + '&code_challenge_method=S256&nonce=' + 'n' * 43)


@pytest.mark.parametrize("busy,dead,probe,interrupt,cleanup", [
    (False, False, True, False, "stopped"), (True, False, True, False, "stopped"), (False, True, True, False, "stopped"),
    (False, False, False, False, "stopped"), (False, False, True, True, "stopped"),
    (False, False, True, False, "running"), (False, False, True, False, "unknown"),
    (False, False, True, False, "gone"), (False, False, True, False, "listed"),
])
def test_lazy_core_relay_and_cleanup(tmp_path, busy, dead, probe, interrupt, cleanup):
    if os.name == 'nt':
        pytest.skip('POSIX host bridge')
    calls = tmp_path / 'calls'
    fake = tmp_path / 'docker'
    fake.write_text('''#!/bin/sh
printf '%s\\n' "$*" >> "$CALLS"
case "$1" in
 inspect) case "$*" in *State.Running*) case "$CLEANUP" in running) printf true ;; unknown|gone|listed) printf '%s\\n' "$2" > "$RELAY_REF"; exit 1 ;; *) printf false ;; esac ;; *) printf 'sha256:synthetic-core-image\\n' ;; esac ;;
 ps) [ "$CLEANUP" != unknown ] || exit 1
     if [ "$CLEANUP" = listed ]; then cat "$RELAY_REF"; n=0; while [ "$n" -lt 8000 ]; do printf 'other-container-%s\\n' "$n"; n=$((n+1)); done; fi ;;
 stop) [ "$CLEANUP" = stopped ] ;;
 run) [ "$BUSY" != 1 ] || exit 125; printf 'synthetic-relay-id\\n' ;;
 exec) case "$*" in
  *--request*) [ "$PROBE" = 1 ] || exit 1; if [ -f "$MODE_SENT" ]; then printf '%s' "$AUTH_URL"; else printf probe; fi ;;
  *--health*) [ "$DEAD" != 1 ] ;;
  *--mode*) printf '%s' "$*" > "$MODE_SENT" ;;
  *--arm*|*--cancel*) exit 0 ;;
  *) exit 1 ;;
 esac ;;
esac
''')
    fake.chmod(0o755)
    opener = tmp_path / 'open'
    opener.write_text('#!/bin/sh\nprintf "%s\\n" "$1" >> "$OPENED"\n')
    opener.chmod(0o755)
    harness = tmp_path / 'case.sh'
    harness.write_text(say_functions('it') + FUNCTIONS + '''
warn() { printf '%s\\n' "$*" >&2; }
ATTESTED_CONTAINER_ID=attested-team
uname() { printf Darwin; }
chatgpt_login_url_allowed "$AUTH_URL" || exit 7
if chatgpt_login_url_allowed "${AUTH_URL}&extra=other"; then exit 8; fi
chatgpt_bridge_start
trap 'chatgpt_bridge_cleanup; printf "%s" "${CHATGPT_RELAY:-}" > "$RETAINED"' EXIT
if [ "$PROBE" = 1 ]; then
  for attempt in 1 2 3 4 5 6 7 8 9 10; do [ ! -f "$MODE_SENT" ] || break; sleep 0.5; done
  [ -f "$MODE_SENT" ] || exit 6
fi
sleep 2.2
if [ "$INTERRUPT" = 1 ]; then
  printf ready > "$READY"
  while :; do sleep 0.1; done
fi
exit 9
''')
    env = {**{k: v for k, v in os.environ.items() if k != 'SSH_CONNECTION'}, 'PATH': str(tmp_path) + os.pathsep + os.environ['PATH'], 'CALLS': str(calls),
           'MODE_SENT': str(tmp_path / 'mode'), 'READY': str(tmp_path / 'ready'), 'BUSY': str(int(busy)),
           'INTERRUPT': str(int(interrupt)), 'PROBE': str(int(probe)), 'DEAD': str(int(dead)),
           'AUTH_URL': URL, 'OPENED': str(tmp_path / 'opened'), 'CLEANUP': cleanup, 'RELAY_REF': str(tmp_path / 'relay-ref'), 'RETAINED': str(tmp_path / 'retained'),
           'CONTAINER_RUNTIME': 'podman' if cleanup == 'unknown' else 'docker', 'CONTAINER_CONNECTION': 'test-machine'}
    proc = subprocess.Popen(['bash', str(harness)], env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        if interrupt:
            deadline = time.monotonic() + 15
            while not (tmp_path / 'ready').exists() and time.monotonic() < deadline:
                time.sleep(0.05)
            assert (tmp_path / 'ready').exists()
            proc.send_signal(signal.SIGINT)
        out, err = proc.communicate(timeout=20)
        assert proc.returncode == (130 if interrupt else 9), (out, err)
    finally:
        if proc.poll() is None:
            proc.terminate(); proc.wait(timeout=20)
    lines = calls.read_text().splitlines()
    launches = [line for line in lines if line.startswith('run ')]
    if not probe:
        assert launches == [], 'an API-key or other setup publishes no callback port'
    else:
        assert len(launches) == 1
        launch = launches[0]
        assert '--pull=never' in launch and '--publish 127.0.0.1:1455:1455' in launch
        assert '--entrypoint node sha256:synthetic-core-image' in launch
        assert '--volume' not in launch and '--mount' not in launch
        # the fake engine is named podman in the «unknown» case: only Podman knows the option, and needs it
        assert ('size=1m,notmpcopyup ' in launch) == (cleanup == 'unknown') and '--tmpfs /tmp:rw,noexec,nosuid,size=1m' in launch
        expected = 'paste' if busy or dead else 'browser'
        assert (tmp_path / 'mode').read_text().endswith(' ' + expected)
        assert (tmp_path / 'opened').read_text().splitlines() == [URL], 'each URL type opens at most once'
    assert any(line.startswith('stop --time 10 jht-chatgpt-') for line in lines)
    assert any(' --cancel ' in line for line in lines)

    retained = (tmp_path / 'retained').read_text()
    if cleanup in ['stopped', 'gone']:
        assert retained == ''
    else:
        assert retained.startswith('jht-chatgpt-')
        assert 'Il relay del login ChatGPT potrebbe essere ancora acceso.' in err.decode()
        command = 'podman --connection test-machine stop --time 10' if cleanup == 'unknown' else 'docker stop --time 10'
        assert command + ' ' + retained in err.decode()


def test_a_second_sign_in_of_the_same_setup_gets_its_own_relay_and_opens_its_own_link(tmp_path):
    """The setup tries again after a sign-in that did not finish (JHT-T365). The relay of the first waits for the state of the first
    link: the return of the second was refused by it, and the browser was not opened. The container asks again («probe»)."""
    if os.name == 'nt':
        pytest.skip('POSIX host bridge')
    second = URL.replace('b' * 43, 'c' * 43)
    calls = tmp_path / 'calls'
    fake = tmp_path / 'docker'
    # the container: probe, mode, link 1 (armed, then given up: no request), probe, mode, link 2, its callback
    fake.write_text('''#!/bin/sh
printf '%s\\n' "$*" >> "$CALLS"
count() { grep -c -e "$1" "$CALLS"; }
case "$1" in
 inspect) case "$*" in *State.Running*) exit 1 ;; *) printf 'sha256:synthetic-core-image\\n' ;; esac ;;
 ps) exit 0 ;;
 run) printf 'synthetic-relay-id\\n' ;;
 exec) case "$*" in
  *--request*)
    if [ "$(count ' --mode ')" = 0 ]; then printf probe
    elif [ ! -f "$OPENED" ]; then printf '%s' "$FIRST"
    elif [ ! -f "$GAVE_UP" ]; then : > "$GAVE_UP"; exit 1
    elif [ "$(count ' --mode ')" = 1 ]; then printf probe
    else printf '%s' "$SECOND"; fi ;;
  *--relay-read*) [ "$(count ' --arm ')" = 2 ] && printf 'synthetic-callback_2' ;;
  *--accept*) cat > "$ACCEPTED" ;;
  *) exit 0 ;;
 esac ;;
esac
''')
    fake.chmod(0o755)
    opener = tmp_path / 'open'
    opener.write_text('#!/bin/sh\nprintf "%s\\n" "$1" >> "$OPENED"\n')
    opener.chmod(0o755)
    harness = tmp_path / 'case.sh'
    harness.write_text(say_functions('en') + FUNCTIONS + '''
warn() { printf '%s\\n' "$*" >&2; }
ATTESTED_CONTAINER_ID=attested-team
uname() { printf Darwin; }
chatgpt_bridge_start
trap 'chatgpt_bridge_cleanup' EXIT
for attempt in $(seq 1 200); do [ ! -s "$ACCEPTED" ] || exit 9; sleep 0.1; done
exit 6
''')
    env = {**{k: v for k, v in os.environ.items() if k != 'SSH_CONNECTION'}, 'PATH': str(tmp_path) + os.pathsep + os.environ['PATH'],
           'CALLS': str(calls), 'FIRST': URL, 'SECOND': second, 'OPENED': str(tmp_path / 'opened'), 'GAVE_UP': str(tmp_path / 'gave-up'),
           'ACCEPTED': str(tmp_path / 'accepted'), 'CONTAINER_RUNTIME': 'docker'}
    done = subprocess.run(['bash', str(harness)], env=env, capture_output=True, text=True, timeout=60)
    lines = calls.read_text().splitlines()
    assert done.returncode == 9, ('the callback of the second sign-in never arrived', done.stderr, lines[-20:])
    assert (tmp_path / 'opened').read_text().splitlines() == [URL, second]
    runs = [i for i, line in enumerate(lines) if line.startswith('run ')]
    stops = [i for i, line in enumerate(lines) if line.startswith('stop ')]
    assert len(runs) == 2 and any(runs[0] < i < runs[1] for i in stops), 'the old relay leaves the port before the new one takes it'
    name = lines[runs[0]].split(' --name ')[1].split()[0]
    assert f' --name {name} ' in lines[runs[1]] and lines[stops[-1]].endswith(name), 'the cleanup of the wrapper stops the second one too'
    assert [line.rsplit(' ', 1)[1] for line in lines if ' --arm ' in line] == ['b' * 43, 'c' * 43]
    assert [line.rsplit(' ', 1)[1] for line in lines if ' --mode ' in line] == ['browser', 'browser']


@pytest.mark.parametrize("opener_kind", ["stays", "fails", "no-screen", "ssh"])
def test_linux_bridge_hands_the_callback_over_while_the_browser_opener_stays_in_the_foreground(tmp_path, opener_kind):
    """Linux with a screen: an xdg-open that never returns (or fails) must not hold the loop that delivers the callback.
    With no screen, or in a terminal that came over ssh, nothing is opened and the relay is there for a forwarded port."""
    if os.name == 'nt':
        pytest.skip('POSIX host bridge')
    calls = tmp_path / 'calls'
    fake = tmp_path / 'docker'
    fake.write_text('''#!/bin/sh
case "$*" in *--accept*) cat >> "$ACCEPTED"; printf '\\n' >> "$ACCEPTED" ;; esac
printf '%s\\n' "$*" >> "$CALLS"
case "$1" in
 inspect) case "$*" in *State.Running*) printf false ;; *) printf 'sha256:synthetic-core-image\\n' ;; esac ;;
 run) printf 'synthetic-relay-id\\n' ;;
 exec) case "$*" in
  *--request*) if [ -f "$MODE_SENT" ]; then printf '%s' "$AUTH_URL"; else printf probe; fi ;;
  *--mode*) printf '%s' "$*" > "$MODE_SENT" ;;
  *--relay-read*) { [ -f "$OPENED" ] || { [ "$NOTHING_TO_OPEN" = 1 ] && grep -q -e --arm "$CALLS"; }; } && printf 'synthetic-callback_1' ;;
  *) exit 0 ;;
 esac ;;
esac
''')
    fake.chmod(0o755)
    opener = tmp_path / 'xdg-open'
    # the stand-in comes first in PATH: the opener of the machine that runs the test is never reached
    tail = 'exec sleep 300' if opener_kind == 'stays' else 'exit 3'
    opener.write_text('#!/bin/sh\nprintf "%s\\n" "$$" > "$OPENER_PID"\nprintf "%s\\n" "$1" >> "$OPENED"\n' + tail + '\n')
    opener.chmod(0o755)
    harness = tmp_path / 'case.sh'
    harness.write_text(say_functions('en') + FUNCTIONS + '''
warn() { printf '%s\\n' "$*" >&2; }
ATTESTED_CONTAINER_ID=attested-team
uname() { printf Linux; }
chatgpt_login_clipboard > "$CLIPBOARD"
CHATGPT_LOGIN_LANG=hu
chatgpt_bridge_start
case " ${CHATGPT_LOGIN_ENV[*]} " in *" -e JHT_COMMAND_LANG=hu "*) ;; *) exit 5 ;; esac
trap 'chatgpt_bridge_cleanup' EXIT
for attempt in $(seq 1 80); do [ ! -s "$ACCEPTED" ] || exit 9; sleep 0.1; done
exit 6
''')
    path = str(tmp_path) + os.pathsep + '/usr/bin:/bin'
    env = {**os.environ, 'PATH': path, 'CALLS': str(calls), 'MODE_SENT': str(tmp_path / 'mode'), 'AUTH_URL': URL,
           'OPENED': str(tmp_path / 'opened'), 'ACCEPTED': str(tmp_path / 'accepted'), 'OPENER_PID': str(tmp_path / 'opener.pid'),
           'CLIPBOARD': str(tmp_path / 'clipboard'), 'DISPLAY': ':0', 'CONTAINER_RUNTIME': 'docker'}
    env.pop('WAYLAND_DISPLAY', None)
    env.pop('SSH_CONNECTION', None)
    remote = opener_kind in ('no-screen', 'ssh')
    env['NOTHING_TO_OPEN'] = str(int(remote))
    if opener_kind == 'ssh':
        env['SSH_CONNECTION'] = '192.0.2.1 50000 192.0.2.2 22'
    elif remote:
        env['DISPLAY'] = ''
    proc = subprocess.Popen(['bash', str(harness)], env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        out, err = proc.communicate(timeout=30)
        lines = calls.read_text().splitlines()
        assert proc.returncode == 9, ('the callback never reached the sign-in', out, err)
        assert (tmp_path / 'mode').read_text().endswith(' tunnel' if remote else ' browser')
        if remote:
            assert not (tmp_path / 'opened').exists()
        else:
            assert (tmp_path / 'opened').read_text().splitlines() == [URL], 'the address is opened once'
        assert any('--publish 127.0.0.1:1455:1455' in line for line in lines)
        assert any(line.startswith('run ') and ' -e JHT_LANG=hu ' in line for line in lines), 'the page of the return speaks it too'
        assert any(line.endswith('--arm ' + 'b' * 43) for line in lines)
        assert (tmp_path / 'accepted').read_text().split()[0] == 'synthetic-callback_1'
        assert any(line.startswith('stop --time 10 jht-chatgpt-') for line in lines)
    finally:
        if proc.poll() is None:
            proc.kill(); proc.wait(timeout=20)
        pid_file = tmp_path / 'opener.pid'
        if opener_kind == 'stays' and pid_file.exists():   # only the stand-in this test started
            try:
                os.kill(int(pid_file.read_text()), signal.SIGTERM)
            except (ProcessLookupError, ValueError):
                pass


@pytest.mark.parametrize("system,display,wayland,tools,expected", [
    ("Darwin", "", "", ["xclip"], "pbcopy"),
    ("Linux", ":0", "wayland-0", ["wl-copy", "xclip", "xsel"], "wl-copy"),
    ("Linux", ":0", "", ["wl-copy", "xclip", "xsel"], "xclip"),
    ("Linux", ":0", "", ["xsel"], "xsel"),
    ("Linux", ":0", "wayland-0", [], "none"),
    ("Linux", "", "", ["wl-copy", "xclip", "xsel"], "none"),
])
def test_the_copy_tool_named_to_the_sign_in_is_one_this_computer_has(tmp_path, system, display, wayland, tools, expected):
    if os.name == 'nt':
        pytest.skip('POSIX host bridge')
    for tool in tools:
        (tmp_path / tool).write_text('#!/bin/sh\nexit 0\n')
        (tmp_path / tool).chmod(0o755)
    harness = tmp_path / 'case.sh'
    harness.write_text(FUNCTIONS + f'\nuname() {{ printf {system}; }}\nPATH="$TOOLS"\nchatgpt_login_clipboard\n')
    env = {'PATH': os.environ['PATH'], 'TOOLS': str(tmp_path), 'DISPLAY': display, 'WAYLAND_DISPLAY': wayland}
    result = subprocess.run(['bash', str(harness)], env=env, capture_output=True, text=True, timeout=20)
    assert result.returncode == 0 and result.stdout == expected, result
    assert '-e "JHT_LOGIN_CLIPBOARD=$(chatgpt_login_clipboard)"' in SOURCE


@pytest.mark.parametrize("caller,wrapper,expected", [("de", "it", "de"), ("", "it", "it"), ("klingon", "fr", "fr")])
def test_the_sign_in_speaks_the_language_of_who_launches_it(tmp_path, caller, wrapper, expected):
    if os.name == 'nt':
        pytest.skip('POSIX host bridge')
    branch = SOURCE[SOURCE.index('    CHATGPT_LOGIN_LANG="$JHT_SAY_LANG"'):]
    branch = branch[:branch.index('    chatgpt_bridge_start')]
    valid = SOURCE[SOURCE.index('jht_host_env_value_valid() {'):]
    valid = valid[:valid.index('\n}\n') + 3]
    harness = tmp_path / 'case.sh'
    harness.write_text(f'set -eu\n{valid}JHT_SAY_LANG={wrapper}\nJHT_CALLER_LANG={caller}\n{branch}printf %s "$CHATGPT_LOGIN_LANG"\n')
    result = subprocess.run(['bash', str(harness)], capture_output=True, text=True, timeout=20)
    assert (result.returncode, result.stdout) == (0, expected), result


@pytest.mark.parametrize("runtime", ["docker", "podman"])
def test_the_inventory_of_the_old_telegram_tokens_does_not_take_the_tmp_of_the_image_on_podman(tmp_path, runtime):
    """scripts/ci/chatgpt_relay_real_engines.py proves it on the real engines; here, that only Podman gets the option only it knows."""
    if os.name == 'nt':
        pytest.skip('POSIX wrapper')
    legacy = SOURCE[SOURCE.index('telegram_legacy() {'):SOURCE.index('read_hidden_tty() {')]
    harness = tmp_path / 'case.sh'
    harness.write_text('set -euo pipefail\ntelegram_image() { printf image; }\nhost_data_dirs_supported() { return 0; }\n'
                       'docker() { printf "%s\\n" "$*"; }\n' + legacy + 'telegram_legacy inventory assistente\n')
    env = {**os.environ, 'CONTAINER_RUNTIME': runtime, 'JHT_HOME_HOST': str(tmp_path)}
    result = subprocess.run(['bash', str(harness)], env=env, capture_output=True, text=True, timeout=20)
    assert result.returncode == 0, result.stderr
    expected = '/tmp:size=4m,mode=1777' + (',notmpcopyup' if runtime == 'podman' else '')
    assert f'--tmpfs {expected} --network none' in result.stdout
