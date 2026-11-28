"""Regression coverage for routine notification consent, liveness and exclusion."""
import concurrent.futures
import json
import os
import subprocess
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
