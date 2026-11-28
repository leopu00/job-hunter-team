#!/usr/bin/env python3
"""Private, bounded start refusals; current facts for both user-facing roles.

record ROLE REASON [--until EPOCH] replaces that role, clear ROLE closes it.
Writes are best effort, nonblocking and contain codes only, never stderr/user text.
Reading never starts anything: a fresh inventory and a gate recheck separate an
old refusal from a role that is still held. No inventory means unknown, not stopped.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import stat
import sys
import tempfile
import time
from pathlib import Path

ROLES = frozenset('capitano assistente scout analista scorer scrittore critico closer sentinella mentor dottore mantenitore'.split())
UNLOCK = {'profile_open': 'profile_ready', 'onboarding_open': 'onboarding_done',
          'tools_pending': 'tools_ready', 'tools_failed': 'tools_ready',
          'burst-stage': 'downstream_work', 'burst-accounting-unavailable': 'verification',
          'capacity': 'seat_available', 'service_budget': 'budget_reset',
          'budget': 'budget_reset', 'burst-reserve': 'downstream_work',
          'queue_empty': 'queue_ready', 'confirmation': 'user_confirmation', 'unknown': 'verification'}
MAX_AGE = 900  # mark old notices; every report rechecks the current gate regardless
MAX_BYTES = 16384


def home() -> Path:
    return Path(os.environ.get('JHT_HOME', '/jht_home'))


def _load(base: Path) -> dict:
    path = base / 'state' / 'role-refusals.json'
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except FileNotFoundError:
        return {}
    with os.fdopen(fd, 'r', encoding='utf-8') as handle:
        info = os.fstat(handle.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_BYTES:
            raise ValueError('invalid state')
        data = json.load(handle)
    if not isinstance(data, dict) or data.get('schema') != 1 or not isinstance(data.get('roles'), dict):
        raise ValueError('invalid schema')
    rows = data['roles']
    for role, row in rows.items():
        if role not in ROLES or not isinstance(row, dict) or row.get('reason') not in UNLOCK:
            raise ValueError('invalid role')
        for key in ('at', 'until'):
            value = row.get(key)
            if key == 'until' and value is None:
                continue
            if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
                raise ValueError('invalid time')
    return rows


def update(role: str, reason: str | None, *, base: Path | None = None,
           now: float | None = None, until: float | None = None) -> bool:
    """Never raise or wait for another writer; a failed notice cannot fail a spawn."""
    base = base or home()
    if role not in ROLES:
        return False
    temp = None
    try:
        import fcntl
        directory = base / 'state'
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        if directory.is_symlink():
            return False
        lock = os.open(directory / 'role-refusals.lock', os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
        with os.fdopen(lock, 'w') as guard:
            if not stat.S_ISREG(os.fstat(guard.fileno()).st_mode):
                return False
            fcntl.flock(guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
            rows = _load(base)
            if reason is None:
                rows.pop(role, None)
            else:
                code = reason if reason in UNLOCK else 'unknown'
                moment = time.time() if now is None else now
                for stamp in (moment, until):
                    if stamp is not None and (type(stamp) not in (int, float) or not math.isfinite(stamp) or stamp < 0):
                        return False
                rows[role] = {'reason': code, 'at': moment,
                              'until': until, 'expected_unlock': UNLOCK[code]}
            fd, temp = tempfile.mkstemp(prefix='.role-refusals-', dir=directory)
            with os.fdopen(fd, 'w', encoding='utf-8') as handle:
                json.dump({'schema': 1, 'roles': rows}, handle, allow_nan=False, separators=(',', ':'))
                handle.write('\n')
            os.replace(temp, directory / 'role-refusals.json')
            temp = None
        return True
    except (OSError, ValueError, TypeError, ImportError):
        return False
    finally:
        if temp is not None:
            try:
                os.unlink(temp)
            except OSError:
                pass


def recheck(role: str, reason: str) -> str | bool | None:
    """Current reason (or True), False = gate open, None = cannot verify."""
    try:
        if role == 'scorer' and reason == 'profile_open':
            import captain_gate
            answer = captain_gate.scorer_check()
            return None if answer.get('reason') == 'unknown' else not answer['scorer_due']
        if role in ('capitano', 'sentinella') and reason in ('onboarding_open', 'tools_pending', 'tools_failed'):
            import captain_gate
            answer = captain_gate.check()
            return None if answer.get('reason') == 'unknown' else (answer['reason'] if not answer['captain_due'] else False)
        if reason in ('tools_pending', 'tools_failed'):
            import tools_tier
            if tools_tier.image_tier() != 'core' or role not in tools_tier.ROLES_NEEDING_TOOLS:
                return False
            state = tools_tier.read_state()
            return 'tools_failed' if (state or {}).get('state') == 'failed' else 'tools_pending'
        if role == 'closer' and reason == 'confirmation':
            import apply_gate
            answer = apply_gate.consent_verdict()
            if answer.allowed:
                return False
            return True if answer.reason in ('consent_absent', 'consent_disabled') else None
        if reason == 'capacity':
            import spawn_gate
            answer = spawn_gate.decide(role, spawn_gate.live_workers(), spawn_gate.host_cap(), spawn_gate.queues())
            return None if answer.get('reason') == 'unmeasured' else answer['verdict'] != 'go'
    except Exception:
        pass
    return None


def _text(key: str) -> str:
    # Use the same locale resolution as the launcher, including i18n-prefs.
    shared = str(Path(__file__).resolve().parent.parent)
    if shared not in sys.path:
        sys.path.insert(0, shared)
    from i18n import t
    return t('role_refusal.' + key)


def snapshot(*, base: Path | None = None, sessions: dict | None = None,
             sessions_known: bool | None = None, now: float | None = None,
             verify=None) -> dict:
    base, now = base or home(), time.time() if now is None else now
    verify = verify or recheck
    try:
        records = _load(base)
    except (OSError, ValueError, TypeError):
        return {'at': now, 'available': False, 'roles': [], 'message': _text('unavailable')}
    if not records:
        return {'at': now, 'available': True, 'roles': []}
    if sessions_known is None:
        from agent_observer_inputs import read_sessions
        sessions, errors = read_sessions()
        sessions_known = not errors
    rows = []
    for role, row in sorted(records.items()):
        # A live role supersedes a failed attempt; another instance can already do its work.
        if sessions_known and any((uid == role or uid.startswith(role + '-')) and info.get('pids')
                                  for uid, info in (sessions or {}).items()):
            continue
        age = now - row['at']
        current = verify(role, row['reason']) if sessions_known else None
        expired = row.get('until') is not None and row['until'] <= now
        # Freshness of the journal alone never proves that the cause still holds.
        held = (current is True or isinstance(current, str) and current in UNLOCK) and not expired and age >= 0
        status = 'blocked' if held else ('stopped' if sessions_known else 'unknown')
        cause = (current if isinstance(current, str) else row['reason']) if held else 'unknown'
        action = 'resolve' if held else ('start_or_ask' if current is False and sessions_known else 'verify')
        rows.append({'role': role, 'status': status, 'refused_at': row['at'], 'checked_at': now,
                     'reason': cause, 'expected_unlock': UNLOCK[cause if held else row['reason']], 'action': action,
                     **({'last_reason': row['reason'], 'last_message': _text(row['reason'])} if not held else {}),
                     'stale': age > MAX_AGE or expired or age < 0,
                     'message': _text(cause if held else ('stopped' if sessions_known else 'unavailable'))})
    return {'at': now, 'available': bool(sessions_known), 'roles': rows}


def facts(**kwargs) -> str:
    value = snapshot(**kwargs)
    if value['available'] and not value['roles']:
        return ''
    return '[ROLE-REFUSALS] ' + json.dumps(value, ensure_ascii=False, separators=(',', ':'))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('record', 'clear', 'status'))
    parser.add_argument('role', nargs='?', choices=sorted(ROLES))
    parser.add_argument('reason', nargs='?')
    parser.add_argument('--until', type=float)
    args = parser.parse_args()
    if args.command == 'status':
        print(json.dumps(snapshot(), ensure_ascii=False))
    elif args.role:
        update(args.role, (args.reason or 'unknown') if args.command == 'record' else None, until=args.until)
    else:
        parser.error('role required')
    return 0


if __name__ == '__main__':
    sys.exit(main())
