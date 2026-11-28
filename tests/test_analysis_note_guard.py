"""Synthetic notes only: the Analyst has a bounded correction path, imports stay free."""
import json
import os
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'shared/skills'))
import _db
import analysis_note_guard as guard
import db_query

CASES = json.loads((ROOT / 'tests/fixtures/analysis-notes.json').read_text())

@pytest.fixture(scope='module')
def seed(tmp_path_factory):
    path = tmp_path_factory.mktemp('note-seed') / 'jobs.db'
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    _db.ensure_schema(conn)
    for i in (1,2):
        conn.execute('INSERT INTO positions (id,title,company,url,status) VALUES (?,?,?,?,?)',
                     (i, 'Synthetic engineer', 'Example', f'https://jobs.example/{i}', 'new'))
    conn.commit(); conn.close()
    return path

@pytest.fixture
def home(tmp_path, seed, monkeypatch):
    shutil.copyfile(seed, tmp_path/'jobs.db')
    monkeypatch.setenv('JHT_HOME', str(tmp_path))
    monkeypatch.setenv('JHT_DB', str(tmp_path/'jobs.db'))
    return tmp_path


def update(home, text, actor='analista-1', status=None):
    env = dict(os.environ, JHT_HOME=str(home), JHT_DB=str(home/'jobs.db'))
    env.pop('JHT_AGENT_DIR', None)
    if actor: env['JHT_AGENT_NAME'] = actor
    else: env.pop('JHT_AGENT_NAME', None)
    args = [sys.executable, str(ROOT/'shared/skills/db_update.py'), 'position', '1', '--notes', text, '--title', 'Changed']
    if status: args += ['--status', status]
    return subprocess.run(args, env=env, text=True, capture_output=True, timeout=60)

@pytest.mark.parametrize('lang', CASES)
def test_two_refusals_then_valid_third_write(home, lang):
    case = CASES[lang]
    for attempt in (1,2):
        done = update(home, case['short'])
        assert done.returncode == 1
        assert f'Attempt {attempt}/3' in done.stderr
        assert 'complete sentences of at least 5 words' in done.stderr
        assert '<What would change the judgement>' in done.stderr
        with sqlite3.connect(home/'jobs.db') as conn:
            assert conn.execute('SELECT status,notes,title FROM positions WHERE id=1').fetchone() == ('new',None,'Synthetic engineer')
    done = update(home, case['valid'], status='excluded')
    assert done.returncode == 0, done.stderr
    assert not guard.held_ids()
    assert guard.load() == {}


def test_third_bad_note_is_held_once_next_queue_advances_and_manual_fix_releases(home, monkeypatch):
    calls = []
    monkeypatch.setattr(guard, 'notify', lambda pid: calls.append(pid))
    # The same guard the CLI calls: notification is code, never a model turn.
    for _ in range(3): result = guard.refuse(None, 1, 0)
    assert 'do not send another message or retry this position' in result
    assert 'Continue with next-for-analista' in result
    assert calls == [1]
    guard.refuse(None, 1, 0)
    assert calls == [1]
    with sqlite3.connect(home/'jobs.db') as conn:
        assert db_query.role_queue_count(conn, 'analista') == 1
        assert conn.execute('SELECT p.id FROM positions p WHERE p.status=? AND '+guard.queue_where(conn), ('new',)).fetchall() == [(2,)]
    # Queue selection after another process starts uses the same file.
    done = subprocess.run([sys.executable, str(ROOT/'shared/skills/db_query.py'), 'next-for-analista', '--json'],
                          env={**os.environ, 'JHT_AGENT_NAME': 'analista-2'}, capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr
    assert '"id": 1' not in done.stdout
    assert '"id": 2' in done.stdout
    assert update(home, 'Manual correction.', actor=None).returncode == 0
    assert not guard.held_ids()

@pytest.mark.parametrize('actor', [None, 'import', 'scorer-1', 'scout-1'])
def test_manual_import_stay_free_and_other_role_permissions_are_preserved(home, actor):
    done = update(home, 'A short factual correction.', actor=actor)
    if actor in (None, 'import'):
        assert done.returncode == 0, done.stderr
    else:
        # This synthetic command also renames the position: the old role policy
        # must still forbid it. It is not the two-sentence Analyst restriction.
        assert done.returncode == 13 and 'ROLE REFUSED' in done.stderr
        assert 'ANALYSIS NOTE REJECTED' not in done.stderr
    assert guard.load() == {}

@pytest.mark.parametrize('raw', ['bad', '[]', 'null', '{"1":{"refusals":"3"}}'])
def test_bad_state_resets_count_without_blocking_queue(home, raw):
    guard.state_path().parent.mkdir()
    guard.state_path().write_text(raw)
    with sqlite3.connect(home/'jobs.db') as conn: assert db_query.role_queue_count(conn, 'analista') == 2
    assert 'Attempt 1/3' in update(home, CASES['en']['short']).stderr


def test_metadata_and_fragments_cannot_pad_the_sentence_count():
    text = 'EXPERIENCE_REQUIRED: This line has five words already.\nDEGREE: Another metadata line contains enough words.\nEXCLUDED: [GEO] No. Never.'
    assert guard.sentence_count(text) == 0
    for case in CASES.values(): assert guard.sentence_count(case['valid']) >= 2

@pytest.mark.parametrize('lang', CASES)
def test_prompt_loaded_in_each_language_has_the_guard_and_honest_dead_link_form(lang):
    p = ROOT/'agents/analista'/('analista.md' if lang=='en' else f'analista.{lang}.md')
    prompt = p.read_text()
    section = prompt.split('[ANALYSIS-NOTE-CONTRACT]')[1]
    assert 'EXCLUDED/NOTE_MISMATCH' in section and 'next-for-analista' in section and 'jd_summary' in section
    assert CASES[lang]['valid'].replace('\n', '\\n') in prompt, 'the command example itself has two truthful sentences'
    assert '--notes "EXCLUDED: [GEO] <' not in prompt, 'no old one-fragment exclusion example'
