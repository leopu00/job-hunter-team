"""A LinkedIn vacancy is never applied to by JHT: the material is prepared, and the person sends it by hand.

LinkedIn's terms forbid bots and automated activity, and the account at stake is the person's. So for a vacancy whose address
is on LinkedIn the CLOSER opens no browser, signs in to nothing and presses no button, whatever was authorised. It writes one
text file next to the approved CV: the link, the CV, the cover letter, the answers almost every form asks for, and the steps
to apply by hand. The person applies on LinkedIn and then says so («I applied myself» on the page of the position): nobody
else writes «applied» for such a vacancy.

The stop is in the code of the flow (`apply_flow_preflight`, `apply_flow_browser`, `apply_flow_submit`), not in a prompt.
"""
from __future__ import annotations

import contextlib
import os
import sqlite3
import tempfile
from pathlib import Path
from typing import Any, Mapping

try:
    import application_answers
    import closer_notices
except ImportError:  # pragma: no cover - package import
    from shared.skills import application_answers, closer_notices

REASON = "linkedin_manual_apply"
DETAIL = "JHT never applies on LinkedIn: the material is ready and the person applies by hand"


def _one_line(value: Any) -> str:
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if isinstance(value, (list, tuple)):
        value = ", ".join(str(item) for item in value)
    return closer_notices.flatten_to_one_line(value)


def _facts(conn: sqlite3.Connection, profile: Mapping[str, Any], position_id: int) -> list[tuple[str, str]]:
    """The saved answers almost every form asks for, in the order of ESSENTIAL_FACTS; a fact nobody knows is left out."""
    answers = application_answers.read_answers(conn, profile, position_id)
    found = []
    for fact in application_answers.ESSENTIAL_FACTS:
        values = [answers.get(fact.key)] + [application_answers._profile_value(profile, path) for path in fact.profile_paths]
        value = next((item for item in values if application_answers._present(item)), None)
        if value is not None:
            label = closer_notices.localized("closer.by_hand.fact." + fact.key.replace(" ", "_"), fact.label)
            found.append((label, _one_line(value)))
    return found


def write_sheet(*, position_id: int, url: str, profile: Mapping[str, Any], cv_path: Path, db_path: Path) -> Path:
    """Write `linkedin-<id>.txt` next to the CV (0600, atomically) and return its path."""
    say = closer_notices.text
    with contextlib.closing(sqlite3.connect(f"{Path(db_path).resolve().as_uri()}?mode=ro", uri=True, timeout=10)) as conn:
        facts = _facts(conn, profile, position_id)
        row = conn.execute(
            "SELECT COALESCE(NULLIF(cl_pdf_path, ''), cl_path) FROM applications WHERE position_id = ?", (position_id,)
        ).fetchone()
    letter = Path(str(row[0])).name if row and row[0] else ""
    position = closer_notices._position_label(position_id, closer_notices._position(position_id))
    lines = [say("closer.by_hand.sheet.title", position=position), "",
             say("closer.by_hand.sheet.link", url=url), say("closer.by_hand.sheet.cv", file=Path(cv_path).name)]
    if letter:
        lines.append(say("closer.by_hand.sheet.letter", file=letter))
    if facts:
        lines += ["", say("closer.by_hand.sheet.answers")] + [f"- {label}: {value}" for label, value in facts]
    lines += ["", say("closer.by_hand.sheet.steps"), ""]
    target = Path(cv_path).parent / f"linkedin-{int(position_id)}.txt"
    handle = tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=target.parent, prefix=f".{target.name}.", delete=False)
    try:
        with handle:
            handle.write("\n".join(lines))
        os.replace(handle.name, target)
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(handle.name)
        raise
    return target
