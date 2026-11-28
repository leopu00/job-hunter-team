"""Regression coverage for routine notification consent, liveness and exclusion."""
import concurrent.futures
import json
import os
import subprocess
import sys
import threading
from pathlib import Path

import pytest

from test_auto_report import report, configure, ROOT


@pytest.mark.parametrize('raw', ['bad', '[]', 'null', '{"team":[]}',
    '{"team":{"auto_report":{"enabled":false,"interval_min":0}}}',
    '{"team":{"auto_report":{"extra":true}}}'])
def test_invalid_config_never_sends(report, raw, capsys):
    module, sent = report
    (module.JHT_HOME / 'jht.config.json').write_text(raw)
    assert module.send(force=True) == 0
    assert not sent
    assert 'configuration' in capsys.readouterr().out
    assert module.settings()['enabled'] is False


@pytest.mark.parametrize('kind', ['standby', 'pause'])
@pytest.mark.parametrize('contents', ['invalid', 'fifo', 'link', 'large'])
def test_uncertain_marker_never_sends_or_waits(report, kind, contents):
    module, sent = report
    import standby, agent_pause
    path = standby.flag_path(home=module.JHT_HOME) if kind == 'standby' else agent_pause.marker_path('ANALISTA-1', home=module.JHT_HOME)
    path.parent.mkdir(exist_ok=True, parents=True)
    if contents == 'fifo':
        os.mkfifo(path)
    elif contents == 'link':
        path.symlink_to(path.parent / 'absent')
    else:
        path.write_text('x' * (70000 if contents == 'large' else 1))
    # Legacy fixture stubs the helpers; these are real marker bytes and must win.
    assert module.send(force=True) == 0
    assert not sent


def test_concurrent_send_has_one_delivery(report, monkeypatch):
    module, sent = report
    entered, release = threading.Event(), threading.Event()
    def deliver(*args, **kwargs):
        sent.append(args)
        entered.set()
        assert release.wait(5)
        return True
    monkeypatch.setattr(module, 'send_to_telegram', deliver)
    with concurrent.futures.ThreadPoolExecutor(2) as pool:
        first = pool.submit(module.send, True)
        try:
            assert entered.wait(5)
            second = pool.submit(module.send, True)
            assert second.result(timeout=2) == 0
            assert len(sent) == 1
        finally:
            release.set()
        assert first.result(timeout=2) == 0
    assert module.send(force=True) == 0
    assert len(sent) == 1


def test_loop_records_pipeline_failure_and_bounds_python(tmp_path):
    script = (ROOT / '.launcher/auto-report-loop.sh').read_text()
    skill = tmp_path / 'fake.py'
    skill.write_text("print('skip: pipeline unreadable')\n")
    script = script.replace('SKILL="/app/shared/skills/auto_report.py"', f'SKILL="{skill}"')
    # Stop after exactly one attempt without waiting for another cycle.
    script = script.replace('sleep "$LOOP_INTERVAL_SEC"', 'break')
    env = {**os.environ, 'JHT_HOME': str(tmp_path)}
    subprocess.run(['bash', '-c', script], env=env, check=True, timeout=5, capture_output=True)
    assert 'pipeline unreadable' in (tmp_path / 'logs/auto-report-loop.log').read_text()
    skill.write_text('import time\ntime.sleep(20)\n')
    result = subprocess.run(['bash', '-c', script], env={**env, 'AUTO_REPORT_TIMEOUT_SEC': '1'}, capture_output=True, timeout=5)
    assert result.returncode == 0
    assert 'rc=124' in (tmp_path / 'logs/auto-report-loop.log').read_text()


@pytest.mark.parametrize('kind', ['standby', 'pause'])
def test_expired_markers_allow_delivery(report, kind):
    module, sent = report
    import standby, agent_pause
    path = standby.flag_path(home=module.JHT_HOME) if kind == 'standby' else agent_pause.marker_path('ANALISTA-1', home=module.JHT_HOME)
    path.parent.mkdir(exist_ok=True, parents=True)
    path.write_text(json.dumps({'until': '2020-01-01T00:00:00+00:00'}))
    assert module.send() == 0
    assert len(sent) == 1


@pytest.mark.parametrize('kind', ['config', 'standby', 'pause'])
def test_unreadable_input_is_diagnostic_and_silent(report, monkeypatch, capsys, kind):
    module, sent = report
    import standby, agent_pause
    paths = {'config': module.JHT_HOME / 'jht.config.json',
             'standby': standby.flag_path(home=module.JHT_HOME),
             'pause': agent_pause.marker_path('ANALISTA-1', home=module.JHT_HOME)}
    original = module.read_json
    def denied(path, **kwargs):
        if path == paths[kind]:
            raise PermissionError('fixture')
        return original(path, **kwargs)
    monkeypatch.setattr(module, 'read_json', denied)
    assert module.send() == 0
    assert not sent
    assert 'unreadable' in capsys.readouterr().out


@pytest.mark.parametrize('kind', ['fifo', 'link', 'hardlink'])
def test_unsafe_or_live_lock_suppresses_delivery(report, kind):
    module, sent = report
    module.STATE_PATH.parent.mkdir()
    path = module.STATE_PATH.with_suffix('.lock')
    if kind == 'fifo':
        os.mkfifo(path)
    elif kind == 'link':
        path.symlink_to(path.parent / 'absent')
    elif kind == 'hardlink':
        other = path.parent / 'other'
        other.write_text('{}')
        os.link(other, path)
    assert module.send() == 0
    assert not sent


def test_expired_crash_lease_recovers(report):
    module, sent = report
    module.STATE_PATH.parent.mkdir()
    module.STATE_PATH.with_suffix('.lock').write_text('{"expires":1}')
    assert module.send() == 0
    assert len(sent) == 1


def test_lock_excludes_another_process_and_releases_after_exception(report):
    module, _ = report
    program = '''
import importlib.util, sys
spec = importlib.util.spec_from_file_location('report_lock', sys.argv[1])
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
with m._send_lock() as acquired:
    print('acquired=' + str(acquired))
'''
    with pytest.raises(RuntimeError):
        with module._send_lock() as acquired:
            assert acquired
            r = subprocess.run([sys.executable, '-c', program, str(ROOT / 'shared/skills/auto_report.py')],
                               capture_output=True, text=True, timeout=5)
            assert r.returncode == 0, r.stderr
            assert 'acquired=False' in r.stdout
            raise RuntimeError('fixture')
    with module._send_lock() as acquired:
        assert acquired


def test_missing_configuration_keeps_defaults(report):
    module, sent = report
    assert module.settings() == {'enabled': True, 'interval_min': 120}
    assert module.send() == 0
    assert len(sent) == 1


@pytest.mark.parametrize('kind', ['standby', 'pause'])
def test_real_fifo_marker_reader_returns_without_helper_stubs(report, kind):
    module, _ = report
    import standby, agent_pause
    path = standby.flag_path(home=module.JHT_HOME) if kind == 'standby' else agent_pause.marker_path('ANALISTA-1', home=module.JHT_HOME)
    path.parent.mkdir(exist_ok=True, parents=True)
    os.mkfifo(path)
    program = '''
import importlib.util, sys
spec = importlib.util.spec_from_file_location('report_fifo', sys.argv[1])
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
assert m.team_blocked(['ANALISTA-1'])
print('blocked')
'''
    result = subprocess.run([sys.executable, '-c', program, str(ROOT / 'shared/skills/auto_report.py')],
                            capture_output=True, text=True, timeout=3)
    assert result.returncode == 0, result.stderr
    assert 'blocked' in result.stdout


@pytest.mark.parametrize('order', ['first', 'last'])
@pytest.mark.parametrize('kind', ['invalid', 'fifo'])
def test_bad_pause_excludes_only_that_worker(report, monkeypatch, order, kind):
    module, sent = report
    import agent_pause
    bad, healthy = 'ANALISTA-1', 'SCOUT-1'
    sessions = [bad, healthy] if order == 'first' else [healthy, bad]
    monkeypatch.setattr(module, '_count_tmux_sessions', lambda: (2, sessions))
    path = agent_pause.marker_path(bad, home=module.JHT_HOME)
    path.parent.mkdir(parents=True)
    if kind == 'fifo':
        os.mkfifo(path)
    else:
        path.write_text('bad')
    assert module.send() == 0
    assert len(sent) == 1


@pytest.mark.parametrize('raw', ['bad', '{"expires":', '{}', '{"expires":999999999999}', 'x' * 5000])
def test_free_flock_recovers_any_lease_contents(report, raw):
    module, sent = report
    module.STATE_PATH.parent.mkdir()
    module.STATE_PATH.with_suffix('.lock').write_text(raw)
    assert module.send() == 0
    assert len(sent) == 1
    assert module._load_last()['status'] == 'sent'


def test_reservation_is_durable_before_sender(report, monkeypatch):
    module, _ = report
    def deliver(*args, **kwargs):
        saved = module._load_last()
        assert saved['status'] == 'in_flight'
        assert saved['snapshot']['positions'] == {'new': 1}
        return True
    monkeypatch.setattr(module, 'send_to_telegram', deliver)
    assert module.send() == 0
    assert module._load_last()['status'] == 'sent'


def test_reservation_failure_prevents_external_delivery(report, monkeypatch):
    module, sent = report
    def fail(_):
        raise OSError('fixture')
    monkeypatch.setattr(module, '_save_last', fail)
    with pytest.raises(OSError):
        module.send()
    assert not sent


def test_timeout_after_delivery_does_not_repeat_unconfirmed_snapshot(report, capsys):
    module, sent = report
    program = '''
import importlib.util, sys, time
from pathlib import Path
spec = importlib.util.spec_from_file_location('report_interrupted', sys.argv[1])
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
m._count_tmux_sessions = lambda: (1, ['ANALISTA-1'])
m._read_bridge_state = lambda: {}
m.build_png = lambda *_: False
def delivered(*args, **kwargs):
    assert m._load_last()['status'] == 'in_flight'
    Path(sys.argv[2]).write_text('one delivery')
    time.sleep(30)
    return True
m.send_to_telegram = delivered
m.send()
'''
    delivery = module.JHT_HOME / 'delivery.txt'
    with pytest.raises(subprocess.TimeoutExpired):
        subprocess.run([sys.executable, '-c', program, str(ROOT / 'shared/skills/auto_report.py'), str(delivery)],
                       capture_output=True, text=True, timeout=2)
    assert delivery.read_text() == 'one delivery'
    assert module._load_last()['status'] == 'in_flight'
    assert module.send(force=True) == 0
    assert not sent
    assert 'outcome unavailable' in capsys.readouterr().out


@pytest.mark.parametrize('kind', ['fifo', 'invalid', 'shape', 'contained'])
def test_roster_is_read_by_bounded_report_reader(report, kind):
    module, sent = report
    path = module.JHT_HOME / 'logs/team-roster.json'
    path.parent.mkdir()
    if kind == 'fifo':
        os.mkfifo(path)
    else:
        path.write_text('bad' if kind == 'invalid' else json.dumps(
            {'agents': []} if kind == 'shape' else {'agents': {'ANALISTA-1': {'status': 'contained'}}}))
    assert module.send() == 0
    assert not sent


@pytest.mark.parametrize('hours', [None, [], {'windows': False}, {'timezone': 'Invalid/Zone'},
    {'windows': [{'days': ['mon'], 'start': 'bad', 'end': '18:00'}]},
    {'windows': [{'days': ['unknown'], 'start': '09:00', 'end': '18:00'}]}])
def test_invalid_schedule_is_not_24_7(report, hours):
    module, sent = report
    (module.JHT_HOME / 'jht.config.json').write_text(json.dumps({'team': {'working_hours': hours}}))
    assert module.send() == 0
    assert not sent
