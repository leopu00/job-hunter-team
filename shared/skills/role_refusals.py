#!/usr/bin/env python3
"""Private, bounded start refusals; current facts for both user-facing roles.

record ROLE REASON [--until EPOCH] replaces that role, clear ROLE closes it.
Writes are best effort, nonblocking and contain codes only, never stderr/user text.
Reading never starts anything: a fresh inventory and a gate recheck separate an
old refusal from a role that is still held. No inventory means unknown, not stopped.
"""
from __future__ import annotations

import argparse
import hashlib
import signal
import subprocess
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
          'snapshot-stale': 'verification', 'snapshot-unavailable': 'verification', 'model_not_ready': 'verification',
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
        raw = handle.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise ValueError('oversized state')
        data = json.loads(raw)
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
            raise OSError('unsafe state directory')
        lock = os.open(directory / 'role-refusals.lock', os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
        with os.fdopen(lock, 'w') as guard:
            if not stat.S_ISREG(os.fstat(guard.fileno()).st_mode):
                raise OSError('unsafe state lock')
            deadline = time.monotonic() + .6
            while True:
                try:
                    fcntl.flock(guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except BlockingIOError:
                    if time.monotonic() >= deadline:
                        raise
                    time.sleep(.01)
            rows = _load(base)
            if reason is None:
                rows.pop(role, None)
            else:
                code = reason if reason in UNLOCK else 'unknown'
                moment = time.time() if now is None else now
                for stamp in (moment, until):
                    if stamp is not None and (type(stamp) not in (int, float) or not math.isfinite(stamp) or stamp < 0):
                        raise ValueError('invalid time')
                rows[role] = {'reason': code, 'at': moment,
                              'until': until, 'expected_unlock': UNLOCK[code]}
            fd, temp = tempfile.mkstemp(prefix='.role-refusals-', dir=directory)
            with os.fdopen(fd, 'w', encoding='utf-8') as handle:
                json.dump({'schema': 1, 'roles': rows}, handle, allow_nan=False, separators=(',', ':'))
                handle.write('\n')
            os.replace(temp, directory / 'role-refusals.json')
            temp = None
        failure_marker(base, role, failed=False)
        return True
    except Exception:
        failure_marker(base, role, failed=True)
        return False
    finally:
        if temp is not None:
            try:
                os.unlink(temp)
            except OSError:
                pass


def _recheck(role: str, reason: str) -> str | bool | None:
    """Current reason (or True), False = gate open, None = cannot verify."""
    try:
        if role == 'scorer' and reason == 'profile_open':
            import captain_gate
            answer = captain_gate.scorer_check()
            if answer.get('reason') == 'unknown':
                return None
            if answer['scorer_due']:
                return False
            profile = home() / 'profile' / 'candidate_profile.yml'
            if profile.exists():
                if profile.is_symlink() or not profile.is_file():
                    return None
                # The operational gate fails closed on validator errors. Reporting
                # a cause needs evidence that it actually returned INVALID_PROFILE.
                result = subprocess.run([sys.executable, '-I', str(Path(__file__).with_name('validate_profile.py')),
                                         str(profile), '--json'], capture_output=True, text=True)
                parsed = json.loads(result.stdout)
                if result.returncode not in (0, 1) or type(parsed.get('ok')) is not bool:
                    return None
                if parsed['ok']:
                    return None
            return True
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


def failure_marker(base: Path, role: str, *, failed: bool) -> None:
    """Independent from the state lock. Launcher also writes it if Python cannot run."""
    if role not in ROLES:
        return
    directory = base / 'logs' / 'role-refusals-unavailable'
    path = directory / (role + '.flag')
    try:
        if not failed:
            path.unlink(missing_ok=True)
            return
        directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        if directory.is_symlink():
            return
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
        with os.fdopen(fd, 'w') as handle:
            if stat.S_ISREG(os.fstat(handle.fileno()).st_mode):
                handle.write('unavailable\n')
    except Exception:
        pass


def regular_text(path: Path, limit: int) -> str:
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'r', encoding='utf-8') as handle:
        if not stat.S_ISREG(os.fstat(handle.fileno()).st_mode):
            raise ValueError('not regular')
        text = handle.read(limit + 1)
        if len(text) > limit:
            raise ValueError('oversized')
        return text


def failure_roles(base: Path) -> set[str]:
    try:
        return {role for role in ROLES if (base / 'logs' / 'role-refusals-unavailable' / (role + '.flag')).exists()}
    except Exception:
        return set()


def _text(key: str) -> str:
    # Bounded even in the parent fallback after the worker deadline expired.
    langs = ('en', 'it', 'hu', 'es', 'de', 'fr', 'pt')
    locale = None
    try:
        locale = json.loads(regular_text(home() / 'i18n-prefs.json', 4096)).get('locale')
    except Exception:
        pass
    if locale not in langs:
        locale = os.environ.get('JHT_LANG')
    if locale not in langs:
        try:
            for line in regular_text(home() / 'host.env', 8192).splitlines():
                if line.startswith('JHT_LANG='):
                    locale = line.partition('=')[2].strip().strip("\"'")
        except Exception:
            pass
    locale = locale if locale in langs else 'en'
    catalog = Path(__file__).resolve().parent.parent / 'locales' / (locale + '.json')
    text = json.loads(regular_text(catalog, 1024*1024))['role_refusal.' + key]
    try:    # the names of the roles in the language of the person, where the text leaves them to the catalog
        import role_names
        return role_names.fill(text, locale)
    except Exception:
        return text


def model_ready(info: dict) -> bool:
    return bool(isinstance(info.get('identity'), dict) and info['identity'].get('model')
                and info.get('state') in ('lavora', 'idle', 'aspetta_umano'))


def _snapshot(*, base: Path | None = None, sessions: dict | None = None,
             sessions_known: bool | None = None, now: float | None = None,
             verify=None) -> dict:
    base, now = base or home(), time.time() if now is None else now
    verify = verify or _recheck
    try:
        records = _load(base)
    except Exception:
        return _unknown(base)
    failed = failure_roles(base)
    if not records:
        return _unknown(base) if failed else {'at': now, 'available': True, 'roles': []}
    if sessions_known is None:
        from agent_observer import Observer
        observed = Observer(home=base).sample(refusals=False)
        sessions = {row['id']: row for row in observed['agents'] if row['running']}
        sessions_known = observed['ok']
    rows = []
    for role, row in sorted(records.items()):
        # A live role supersedes a failed attempt; another instance can already do its work.
        if sessions_known and any((uid == role or uid.startswith(role + '-')) and model_ready(info)
                                  for uid, info in (sessions or {}).items()):
            # Close only on model evidence, including starts whose kickoff arrived later.
            update(role, None, base=base)
            continue
        age = now - row['at']
        # Launched, start not confirmed: its session is there, so it is neither stopped nor held by a gate.
        if sessions_known and row['reason'] == 'model_not_ready' and any(
                uid == role or uid.startswith(role + '-') for uid in (sessions or {})):
            rows.append({'role': role, 'status': 'unknown', 'refused_at': row['at'], 'checked_at': now,
                         'reason': 'model_not_ready', 'expected_unlock': UNLOCK['model_not_ready'], 'action': 'verify',
                         'stale': age > MAX_AGE or age < 0, 'message': _text('model_not_ready')})
            continue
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
    failed = failure_roles(base)
    for role in sorted(failed - {row['role'] for row in rows}):
        rows.append({'role': role, 'status': 'unknown', 'reason': 'unknown', 'action': 'verify', 'message': _text('unavailable')})
    return {'at': now, 'available': bool(sessions_known) and not failed, 'roles': rows,
            **({'message': _text('unavailable')} if failed else {})}


def _unknown(base=None) -> dict:
    try:
        message = _text('unavailable')
    except Exception:
        message = 'I cannot verify the current state of this role yet.'
    try:
        records = _load(base or home())
    except Exception:
        records = {}
    return {'available': False, 'roles': [
        {'role': role, 'status': 'unknown', 'reason': 'unknown', 'action': 'verify', 'message': message}
        for role in sorted(set(records) | failure_roles(base or home()))], 'message': message}


def isolated(payload: dict) -> dict:
    """One deadline for inventory, identities, every gate and localization together.

    A process group also owns validator grandchildren. Never leave one blocked
    on a FIFO after this reader returned. No command output or exception is data.
    """
    child = None
    try:
        child = subprocess.Popen([sys.executable, str(Path(__file__).resolve()), '_worker'],
                                 stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                 text=True, start_new_session=True,
                                 env={**os.environ, 'JHT_HOME': str(payload.get('base') or home())})
        out, _ = child.communicate(json.dumps(payload), timeout=1.65)
        if child.returncode or len(out) > 65536:
            return _unknown(Path(payload.get('base') or home()))
        value = json.loads(out)
        return value if isinstance(value, dict) else _unknown()
    except Exception:
        return _unknown(Path(payload.get('base') or home()))
    finally:
        if child is not None and child.poll() is None:
            try:
                os.killpg(child.pid, signal.SIGTERM)
                child.communicate(timeout=.1)
            except Exception:
                try:
                    os.killpg(child.pid, signal.SIGKILL)
                    child.communicate(timeout=.1)
                except Exception:
                    pass


def snapshot(*, base=None, sessions=None, sessions_known=None, now=None, verify=None) -> dict:
    payload = {'base': str(base or home()), 'sessions': sessions, 'sessions_known': sessions_known, 'now': now}
    # Pure verdict injection for unit tests, never a callback in the production worker.
    if verify is not None:
        try:
            payload['verdicts'] = {role: verify(role, row['reason']) for role, row in _load(base or home()).items()}
        except Exception:
            return _unknown()
    return isolated(payload)


def recheck(role: str, reason: str):
    return isolated({'probe': [role, reason]}).get('answer')


def _changed_snapshot(*, consumer='captain', **kwargs):
    """A stable semantic fingerprint, independent of reading and refusal timestamps."""
    value = snapshot(**kwargs)
    base = Path(kwargs.get('base') or home())
    def semantic(item):
        if isinstance(item, dict):
            return {k: semantic(v) for k, v in item.items() if k not in ('at', 'checked_at', 'refused_at')}
        return [semantic(v) for v in item] if isinstance(item, list) else item
    if consumer not in ('captain', 'assistant'):
        raise ValueError('unknown consumer')
    cache = base / 'state' / ('role-refusals-delivered-' + consumer + '.json')
    try:
        previous = regular_text(cache, 128)
    except Exception:
        previous = None
    if value.get('available') and not value.get('roles'):
        if previous is None:
            return None
        # One resolution of the previous refusal; absence on later reads costs nothing.
        value['resolved'] = True
    digest = hashlib.sha256(json.dumps(semantic(value), sort_keys=True).encode()).hexdigest()
    if previous == digest:
        return None
    temp = None
    try:
        cache.parent.mkdir(parents=True, exist_ok=True)
        fd, temp = tempfile.mkstemp(dir=cache.parent, prefix='.role-refusals-delivery-')
        with os.fdopen(fd, 'w') as handle:
            handle.write(digest)
        os.replace(temp, cache)
        temp = None
    except OSError:
        pass
    finally:
        if temp is not None:
            try:
                Path(temp).unlink(missing_ok=True)
            except OSError:
                pass
    # Longer operational guidance is delivered only on a refusal change, never in the fixed prompt.
    if not value.get('resolved'):
        try:
            value['guidance'] = _text('guidance.' + ('assistente' if consumer == 'assistant' else 'capitano'))
        except Exception:
            pass
    return value


def changed_snapshot(*, consumer='captain', **kwargs):
    """Serialize delivery per reader; a concurrent reader must not print it twice."""
    if consumer not in ('captain', 'assistant'):
        raise ValueError('unknown consumer')
    base = Path(kwargs.get('base') or home())
    try:
        import fcntl
        directory = base / 'state'
        directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        if directory.is_symlink():
            return _unknown(base)
        fd = os.open(directory / ('role-refusals-delivery-' + consumer + '.lock'),
                     os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
        with os.fdopen(fd, 'w') as handle:
            if not stat.S_ISREG(os.fstat(handle.fileno()).st_mode):
                return _unknown(base)
            try:
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                return None
            return _changed_snapshot(consumer=consumer, **kwargs)
    except Exception:
        return _unknown(base)


def facts(**kwargs) -> str:
    value = changed_snapshot(**kwargs)
    return '' if value is None else '[ROLE-REFUSALS] ' + json.dumps(value, ensure_ascii=False, separators=(',', ':'))


def worker():
    def expired(*_):
        # This group contains only this reader and its validation subprocesses.
        # Keep the deadline even if the supervising caller was interrupted.
        if os.getpgrp() == os.getpid():
            os.killpg(os.getpid(), signal.SIGKILL)
        raise TimeoutError('reader deadline')
    try:
        signal.signal(signal.SIGALRM, expired)
        signal.setitimer(signal.ITIMER_REAL, 1.45)
        payload = json.load(sys.stdin)
        if 'probe' in payload:
            value = {'answer': _recheck(*payload['probe'])}
        else:
            payload['base'] = Path(payload['base'])
            verdicts = payload.pop('verdicts', None)
            if verdicts is not None:
                payload['verify'] = lambda role, _: verdicts.get(role)
            if payload.pop('ready', False):
                from agent_observer import Observer
                obs = Observer(home=payload['base']).sample(refusals=False)
                session = payload.pop('session')
                value = {'ready': any(row['session'] == session and model_ready(row) for row in obs['agents'])}
            else:
                value = _snapshot(**payload)
    except Exception:
        value = _unknown()
    finally:
        if hasattr(signal, 'setitimer'):
            signal.setitimer(signal.ITIMER_REAL, 0)
    print(json.dumps(value, ensure_ascii=False))


def main() -> int:
    if sys.argv[1:] == ['_worker']:
        worker()
        return 0
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('record', 'clear', 'status', 'ready'))
    parser.add_argument('role', nargs='?', choices=sorted(ROLES))
    parser.add_argument('reason', nargs='?')
    parser.add_argument('--until', type=float)
    parser.add_argument('--session')
    args = parser.parse_args()
    if args.command == 'status':
        print(json.dumps(snapshot(), ensure_ascii=False))
    elif args.command == 'ready':
        return 0 if isolated({'base': str(home()), 'ready': True, 'session': args.session}).get('ready') else 1
    elif args.role:
        return 0 if update(args.role, (args.reason or 'unknown') if args.command == 'record' else None, until=args.until) else 1
    else:
        parser.error('role required')
    return 0


if __name__ == '__main__':
    sys.exit(main())
