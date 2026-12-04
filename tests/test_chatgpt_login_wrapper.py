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
URL = ('https://auth.openai.com/oauth/authorize?response_type=code&client_id=app_EMoamEEZ73f0CkXaXp7hrann'
       '&redirect_uri=http%3A%2F%2Flocalhost%3A1455%2Fauth%2Fcallback&scope=openid+profile+email+offline_access'
       '&code_challenge=' + 'a' * 43 + '&code_challenge_method=S256&state=' + 'b' * 32
       + '&id_token_add_organizations=true&codex_cli_simplified_flow=true&originator=pi')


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
    env = {**os.environ, 'PATH': str(tmp_path) + os.pathsep + os.environ['PATH'], 'CALLS': str(calls),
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
        expected = 'device_code' if busy or dead else 'browser'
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
