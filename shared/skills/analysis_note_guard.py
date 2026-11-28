"""Analyst note contract and a bounded retry ledger in local state.

Refusals never change a position. Three refusals hold it out of the automatic
Analyst queue until a valid note or an explicit manual correction is written.
The ledger is local operational state, not a database column or user ticket.
"""
from __future__ import annotations
import re
import json
import os
import tempfile
import time
from pathlib import Path
from plain_file import read_json

LIMIT = 3
META = re.compile(r'^\s*(?:EXPERIENCE_REQUIRED|ESPERIENZA_RICHIESTA|EXPERIENCE_TYPE|ESPERIENZA_TIPO|DEGREE|LAUREA|LANGUAGE_REQUIRED|LINGUA|SENIORITY_JD)\s*:.*$', re.M)
TAG = re.compile(r'(?:EXCLUDED|NOTE_MISMATCH)\s*:\s*(?:\[[^\]]+\]\s*)?')
WORD = re.compile(r"[^\W\d_]+(?:['’\-][^\W\d_]+)*", re.UNICODE)


def is_analyst(actor):
    return bool(re.fullmatch(r'analista(?:-\d+)?', str(actor or '').strip().lower()))


def sentence_count(notes):
    text = TAG.sub('', META.sub('', str(notes or '')))
    # Only completed sentences with five real words; metadata labels, numbers
    # and short fragments cannot pad the minimum. The prompt carries semantics.
    return sum(len(WORD.findall(part)) >= 5 for part in re.findall(r'[^.!?]+[.!?]+', text))


def state_path():
    return Path(os.environ.get('JHT_HOME', '/jht_home')) / 'state' / 'analysis-note-refusals.json'


def load():
    try:
        data = read_json(state_path(), max_size=65536)
        if not isinstance(data, dict):
            return {}
        return {k: v for k, v in data.items() if re.fullmatch(r'[1-9][0-9]*', k)
                and int(k) <= 9007199254740991 and isinstance(v, dict) and type(v.get('refusals')) is int and 0 <= v['refusals'] <= LIMIT}
    except Exception:
        return {}  # missing/unreadable state never blocks the queue


def held_ids():
    return sorted(int(k) for k, v in load().items() if v['refusals'] >= LIMIT)


def queue_where(conn=None):
    ids = held_ids()
    return 'p.id NOT IN (' + ','.join(str(n) for n in ids) + ')' if ids else '1=1'


def change(position_id, remove=False):
    path = state_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    lock = path.with_suffix('.lock')
    for attempt in range(50):
        try:
            lock.mkdir(mode=0o700)
            break
        except FileExistsError:
            # The lock protects only a bounded local file write, never a notification.
            # An abandoned empty lock expires; it cannot hold the readers or loop.
            try:
                if time.time() - lock.stat().st_mtime > 60:
                    lock.rmdir()
            except OSError:
                pass
            time.sleep(.02)
    else:
        raise OSError('note retry state busy')
    tmp = None
    try:
        data = load()
        previous = data.get(str(position_id), {}).get('refusals', 0)
        count = min(previous + 1, LIMIT)
        if remove:
            data.pop(str(position_id), None)
        else:
            data[str(position_id)] = {'refusals': count}
        fd, name = tempfile.mkstemp(prefix='.note-refusals-', dir=path.parent)
        tmp = Path(name)
        with os.fdopen(fd, 'w', encoding='utf-8') as out:
            json.dump(data, out)
            out.flush()
            os.fsync(out.fileno())
        tmp.replace(path)
        return count, previous < LIMIT and count == LIMIT
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)
        lock.rmdir()


def notify(position_id):
    """A deterministic notice from the Captain, idempotent in the existing outbox."""
    try:
        import subprocess
        import sys
        import web_action_notice as notice
        tool = notice.notify_tool()
        if tool is None:
            return
        text = notice._catalog(notice.user_language())['analysis_note.held'].replace('{id}', str(position_id))
        subprocess.run([sys.executable, str(tool), '--agent', 'capitano', '--kind', 'alert',
                        '--position-id', str(position_id), '--source-id', 'analysis-note-held:' + str(position_id),
                        '--source-action', 'analysis_note_hold', '--source-payload', json.dumps({'position_id': position_id}), text], capture_output=True, text=True, timeout=30)
    except Exception:
        pass  # the hold is still visible in team status


def refuse(conn, position_id, count):
    try:
        attempts, first_hold = change(position_id)
        if first_hold:
            notify(position_id)
    except OSError:
        attempts = 0
    return refusal_message(position_id, count, attempts)


def clear(conn, position_id):
    if str(position_id) in load():
        try:
            change(position_id, remove=True)
        except OSError:
            pass


def refusal_message(position_id, count, attempts):
    return (f'ANALYSIS NOTE REJECTED: position {position_id} has {count}/2 complete sentences of at least 5 words '
            '(metadata does not count). Write two truthful sentences in the user language: why yes/no, then what '
            'evidence would change the judgement. Form: EXCLUDED: [CATEGORY] <specific factual reason>. '
            '\n\n<What would change the judgement>. Do not invent facts, dates or salary estimates. '
            f'Attempt {attempts}/3. ' +
            ('HELD: this position is out of the automatic Analyst queue. The system handles the one Captain notice; '
             'do not send another message or retry this position. Continue with next-for-analista. '
             'A valid note or an explicit manual note correction releases it.' if attempts >= LIMIT else
             'Correct the note before retrying; after three refusals it is held for review, not retried in a loop.'))
