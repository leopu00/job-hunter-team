"""Six review regressions. Commit these before changing the withdrawn implementation."""
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'shared/skills/role_refusals.py'
sys.path.insert(0, str(SCRIPT.parent))
import role_refusals as r


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv('JHT_HOME', str(tmp_path))
    monkeypatch.setenv('JHT_LANG', 'en')
    monkeypatch.setenv('JHT_DB', str(tmp_path / 'absent.db'))
    return tmp_path


def test_r1_host_hook_uses_bounded_portable_helper_and_dev_fallback():
    source = (ROOT / '.launcher/start-agent.sh').read_text()
    hooks = [line for line in source.splitlines() if 'role_refusals.py' in line or 'ROLE_REFUSALS_HELPER' in line]
    assert any('DEV_TEAM_DIR' in line for line in hooks), hooks
    assert not any('timeout 3 python3 /app/' in line for line in hooks)
    assert 'jht_timeout' in '\n'.join(hooks)


def test_r2_cli_failure_is_visible_and_not_an_empty_success(home):
    (home / 'state').mkdir()
    # A path the writer cannot replace; deterministic even when the test runs as root.
    (home / 'state/role-refusals.json').mkdir()
    result = subprocess.run([sys.executable, str(SCRIPT), 'record', 'scorer', 'profile_open'], capture_output=True, timeout=5)
    assert result.returncode != 0
    assert r.snapshot(base=home, sessions={}, sessions_known=True)['available'] is False


def test_r2_concurrent_different_roles_are_both_preserved(home):
    # The first writer holds the lock for a short, bounded period.
    holder = subprocess.Popen([sys.executable, '-c', '''import fcntl,os,sys,time
from pathlib import Path
p=Path(sys.argv[1]);p.mkdir();f=(p/'role-refusals.lock').open('w');fcntl.flock(f,fcntl.LOCK_EX)
(p/'held').touch();time.sleep(.25)
''', str(home / 'state')])
    try:
        deadline = time.monotonic()+2
        while not (home / 'state/held').exists() and time.monotonic()<deadline:
            time.sleep(.01)
        processes = [subprocess.Popen([sys.executable, str(SCRIPT), 'record', role, 'unknown']) for role in ('scorer','scout')]
        assert [p.wait(timeout=4) for p in processes] == [0, 0]
        assert set(json.loads((home / 'state/role-refusals.json').read_text())['roles']) == {'scorer','scout'}
    finally:
        holder.wait(timeout=4)


def test_r3_shell_or_login_pid_does_not_erase_a_refusal(home):
    assert r.update('scorer', 'profile_open', base=home)
    sessions = {'scorer-1': {'pids': [123], 'created': 1, 'identity': None, 'state': 'sconosciuto'}}
    assert r.snapshot(base=home, sessions=sessions, sessions_known=True, verify=lambda *_: True)['roles']


def test_r3_readiness_is_common_to_wsl_and_python_paths():
    source = (ROOT / '.launcher/start-agent.sh').read_text()
    hook = source.index(' clear "$ROLE"')
    assert 'jht_role_model_ready' in source[:hook]
    assert 'if jht_role_model_ready' in source[:hook]


def test_r4_indirect_fifo_is_bounded_for_all_rechecks_together(home):
    (home / 'state').mkdir()
    (home / 'profile').mkdir()
    (home / 'profile/ready.flag').touch()
    os.mkfifo(home / 'state/first-run.json')
    assert r.update('scorer', 'profile_open', base=home)
    code = "import json,role_refusals as r; print(json.dumps(r.snapshot(sessions={},sessions_known=True)))"
    start = time.monotonic()
    result = subprocess.run([sys.executable, '-c', code], cwd=SCRIPT.parent, capture_output=True, text=True, timeout=3)
    assert time.monotonic()-start < 2.5
    assert json.loads(result.stdout)['roles'][0]['reason'] == 'unknown'


def test_r4_deep_json_does_not_abort_mailbox(home):
    (home / 'state').mkdir()
    (home / 'state/role-refusals.json').write_text('['*1200+'0'+']'*1200)
    (home / 'logs').mkdir()
    (home / 'logs/bridge-mailbox.jsonl').write_text(json.dumps({'msg':'KEEP THIS VERDICT'})+'\n')
    result = subprocess.run([sys.executable, str(ROOT/'shared/skills/bridge_mailbox.py'), 'drain'], capture_output=True, text=True, timeout=3)
    assert result.returncode == 0, result.stderr
    assert 'KEEP THIS VERDICT' in result.stdout


def test_r4_boot_protects_even_a_broken_notice_import(home, monkeypatch):
    import captain_boot
    monkeypatch.setattr(captain_boot, '_json', lambda *_: None)
    monkeypatch.setattr(captain_boot, '_run', lambda *_: None)
    monkeypatch.setattr(r, 'facts', lambda **_: (_ for _ in ()).throw(RecursionError()))
    assert 'Still yours:' in captain_boot.briefing()


@pytest.mark.parametrize('role', ('capitano','assistente'))
@pytest.mark.parametrize('lang', ('en','it','hu','es','de','fr','pt'))
def test_r6_fixed_rule_under_150_conservative_tokens(role, lang):
    p=ROOT/'agents'/role/(role+('' if lang=='en' else '.'+lang)+'.md')
    text='## T362-13/15'+p.read_text().split('## T362-13/15')[1].split('\n---')[0]
    assert math.ceil(len(text)*1.1/3) < 150


def test_r6_unchanged_facts_are_not_reprinted(home):
    assert r.update('scorer', 'profile_open', base=home)
    args = dict(base=home, sessions={}, sessions_known=True, verify=lambda *_: True)
    assert r.facts(**args)
    assert r.facts(**args) == ''


def test_r1_real_host_fallback_without_gnu_timeout(home):
    source = (ROOT / '.launcher/start-agent.sh').read_text()
    prefix = source[source.index('ROLE_REFUSALS_HELPER='):source.index('_spawn_on_exit() {')] if 'ROLE_REFUSALS_HELPER=' in source else ''
    handler = source.split('_spawn_on_exit() {',1)[1].split('\n}\ntrap _spawn_on_exit EXIT',1)[0]
    tools = home / 'bin'
    tools.mkdir()
    # No timeout/gtimeout in PATH. Use the real supervisor's documented host fallback.
    for name, target in [('python3',sys.executable), ('date','/bin/date'), ('mkdir','/bin/mkdir'), ('dirname',shutil.which('dirname'))]:
        (tools/name).symlink_to(target)
    shell = f'''set -eu
source {ROOT}/.launcher/daemon-lib.sh
DEV_TEAM_DIR={ROOT}/.launcher
{prefix}
ROLE=scorer
SESSION=SCORER-1
_spawn_stage=role_validation
_role_refusal_reason=profile_open
_spawn_started_s=0
_spawn_flock_wait_s=0
JHT_SPAWN_SOURCE=test
JHT_SPAWN_TRACE={home}/trace.jsonl
_spawn_json_escape() {{ printf '%s' "$1"; }}
_spawn_on_exit() {{{handler}
}}
trap _spawn_on_exit EXIT
exit 75
'''
    done = subprocess.run(['/bin/bash','-c',shell],env={**os.environ,'PATH':str(tools)},capture_output=True,text=True,timeout=3)
    assert done.returncode == 75,done.stderr
    assert json.loads((home/'state/role-refusals.json').read_text())['roles']['scorer']['reason'] == 'profile_open'


def test_r2_failed_write_has_an_independent_marker(home):
    (home/'state').mkdir()
    (home/'state/role-refusals.json').mkdir()
    assert not r.update('scorer','profile_open',base=home)
    assert (home/'logs/role-refusals-unavailable/scorer.flag').is_file()
    # Even if the unreadable state file disappears, failure is not reported as an empty ledger.
    (home/'state/role-refusals.json').rmdir()
    value=r.snapshot(base=home,sessions={},sessions_known=True)
    assert value['available'] is False
    assert value['roles'][0]['role']=='scorer' and value['roles'][0]['reason']=='unknown'


def test_r3_clear_hook_is_shared_and_gated_for_all_cli_variants(home):
    source=(ROOT/'.launcher/start-agent.sh').read_text()
    begin=source.index('if jht_role_model_ready; then')
    hook=source[begin:source.index('\nfi',begin)+3]
    for mode in ('unix','wsl','python3'):
        assert r.update('scorer','profile_open',base=home)
        script=f'''source {ROOT}/.launcher/daemon-lib.sh
CLI_BIN={mode}
ROLE=scorer
ROLE_REFUSALS_HELPER={SCRIPT}
jht_role_model_ready() {{ return 1; }}
_role_refusal_unavailable() {{ exit 99; }}
{hook}
'''
        done=subprocess.run(['/bin/bash','-c',script],capture_output=True,timeout=3)
        assert done.returncode==0,mode
        assert 'scorer' in json.loads((home/'state/role-refusals.json').read_text())['roles']
        done=subprocess.run(['/bin/bash','-c',script.replace('jht_role_model_ready() { return 1; }','jht_role_model_ready() { return 0; }')],capture_output=True,timeout=3)
        assert done.returncode==0,mode
        assert 'scorer' not in json.loads((home/'state/role-refusals.json').read_text())['roles']


def test_r4_all_twelve_probes_share_one_deadline(home):
    (home/'state').mkdir()
    (home/'profile').mkdir()
    (home/'profile/ready.flag').touch()
    os.mkfifo(home/'state/first-run.json')
    for role in r.ROLES:
        assert r.update(role,'capacity' if role!='scorer' else 'profile_open',base=home)
    started=time.monotonic()
    result=r.snapshot(base=home,sessions={},sessions_known=True)
    assert time.monotonic()-started<2
    assert result['available'] is False


def test_r6_changed_facts_and_separate_consumers_are_delivered(home):
    assert r.update('scorer','profile_open',base=home)
    kwargs=dict(base=home,sessions={},sessions_known=True,verify=lambda *_:True)
    first=r.facts(**kwargs)
    assert first and r.facts(**kwargs)==''
    assert r.facts(consumer='assistant',**kwargs)
    assert r.update('scorer','tools_pending',base=home)
    assert r.facts(**kwargs)


def test_r3_ready_cli_requires_observed_model_events(home, monkeypatch):
    from datetime import datetime, timezone
    import stat
    agent=home/'agents/scorer-1'
    agent.mkdir(parents=True)
    tools=home/'bin'
    tools.mkdir()
    moment=time.time()
    fake=tools/'tmux'
    fake.write_text('#!/bin/sh\nprintf "SCORER-1\\t'+str(int(moment)-5)+'\\t'+str(os.getpid())+'\\t0\\n"\n')
    fake.chmod(stat.S_IRWXU)
    monkeypatch.setenv('PATH',str(tools)+os.pathsep+os.environ.get('PATH',''))
    args=[sys.executable,str(SCRIPT),'ready','--session','SCORER-1']
    # A pane is there; no model has run. This also covers a login dialogue.
    assert subprocess.run(args,capture_output=True,timeout=3).returncode!=0
    folder=home/'.codex/sessions'/datetime.now(timezone.utc).strftime('%Y/%m/%d')
    folder.mkdir(parents=True)
    stamp=datetime.fromtimestamp(moment,timezone.utc).isoformat()
    events=[{'type':'session_meta','timestamp':stamp,'payload':{'cwd':str(agent)}},
            {'type':'turn_context','timestamp':stamp,'payload':{'model':'observed-test-model','effort':'low'}},
            {'type':'event_msg','timestamp':stamp,'payload':{'type':'task_started'}},
            {'type':'event_msg','timestamp':stamp,'payload':{'type':'task_complete'}}]
    (folder/'rollout-synthetic.jsonl').write_text('\n'.join(json.dumps(e) for e in events)+'\n')
    assert subprocess.run(args,capture_output=True,timeout=3).returncode==0


def test_r4_validator_error_is_not_reported_as_an_incomplete_profile(home, monkeypatch):
    import captain_gate
    (home/'profile').mkdir()
    (home/'profile/candidate_profile.yml').write_text('name: synthetic\n')
    monkeypatch.setattr(captain_gate,'scorer_check',lambda: {'scorer_due':False,'reason':'profile_open'})
    monkeypatch.setattr(subprocess,'run',lambda *a,**k: (_ for _ in ()).throw(OSError()))
    assert r._recheck('scorer','profile_open') is None


def test_r6_resolution_is_delivered_once_before_a_later_identical_refusal(home):
    kwargs=dict(base=home,sessions={},sessions_known=True,verify=lambda *_:True)
    assert r.facts(**kwargs)==''
    assert r.update('scorer','profile_open',base=home)
    assert r.facts(**kwargs)
    assert r.update('scorer',None,base=home)
    assert '"resolved":true' in r.facts(**kwargs)
    assert r.facts(**kwargs)==''
    assert r.update('scorer','profile_open',base=home)
    assert r.facts(**kwargs)


def test_r6_concurrent_readers_deliver_a_change_only_once(home):
    assert r.update('scorer','profile_open',base=home)
    code="import role_refusals as r; print(r.facts(sessions={},sessions_known=True,verify=lambda *_:True))"
    readers=[subprocess.Popen([sys.executable,'-c',code],cwd=SCRIPT.parent,stdout=subprocess.PIPE,text=True) for _ in range(2)]
    outputs=[p.communicate(timeout=3)[0] for p in readers]
    assert sum('[ROLE-REFUSALS]' in out for out in outputs)==1


def test_r2_notice_failure_cannot_fail_the_spawn_even_with_stderr_closed(home):
    source=(ROOT/'.launcher/start-agent.sh').read_text()
    prefix=source[source.index('ROLE_REFUSALS_HELPER='):source.index('_spawn_on_exit() {')]
    # No state or log can be written underneath a regular file.
    blocked=home/'blocked'
    blocked.touch()
    script=f'''set -eu
DEV_TEAM_DIR={ROOT}/.launcher
ROLE=scorer
JHT_HOME={blocked}
{prefix}
_role_refusal_unavailable 2>&-
printf 'CONTINUED'
'''
    result=subprocess.run(['/bin/bash','-c',script],capture_output=True,text=True,timeout=2)
    assert result.returncode==0 and result.stdout=='CONTINUED'


def test_r2_a_failed_readiness_clear_is_visible_in_that_same_sample(home, monkeypatch):
    assert r.update('scorer','profile_open',base=home)
    def failed(*args, **kwargs):
        r.failure_marker(home,'scorer',failed=True)
        return False
    monkeypatch.setattr(r,'update',failed)
    value=r._snapshot(base=home,sessions={'scorer-1':{'identity':{'model':'observed'},'state':'idle'}},sessions_known=True)
    assert value['available'] is False


def test_r4_worker_keeps_its_deadline_without_a_supervising_reader(home):
    (home/'state').mkdir()
    (home/'profile').mkdir()
    (home/'profile/ready.flag').touch()
    os.mkfifo(home/'state/first-run.json')
    assert r.update('scorer','profile_open',base=home)
    payload={'base':str(home),'sessions':{},'sessions_known':True}
    started=time.monotonic()
    result=subprocess.run([sys.executable,str(SCRIPT),'_worker'],input=json.dumps(payload),
                          text=True,capture_output=True,start_new_session=True,timeout=2)
    assert result.returncode!=0 and time.monotonic()-started<2


def test_r6_silent_system_boot_cannot_consume_the_captains_refusal(home, monkeypatch, capsys):
    import captain_boot
    import bridge_mailbox
    (home/'profile').mkdir()
    (home/'profile/ready.flag').touch()
    assert r.update('scorer','profile_open',base=home)
    monkeypatch.setattr(captain_boot,'_json',lambda *_:None)
    monkeypatch.setattr(captain_boot,'_run',lambda *_:None)
    monkeypatch.setenv('JHT_CAPTAIN_BOOT_SILENT','1')
    assert '[ROLE-REFUSALS]' not in captain_boot.briefing()
    assert not (home/'state/role-refusals-delivered-captain.json').exists()
    monkeypatch.delenv('JHT_CAPTAIN_BOOT_SILENT')
    monkeypatch.setattr(bridge_mailbox,'read_new',lambda **_:[])
    bridge_mailbox.cmd_drain()
    assert '[ROLE-REFUSALS]' in capsys.readouterr().out
