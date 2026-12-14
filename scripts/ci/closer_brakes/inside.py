#!/usr/bin/env python3
"""Runs in the jht container, next to the product's own code: makes a made-up person and reads what the person would read.

  setup URL...            config, profile, CV (a real PDF) and one ready position per URL, numbered from 1
  web-yes ID INSTANT      the row as the cloud pull leaves it when the yes was given on the website
  move ID URL             the vacancy gets another address, through the product's own writer
  state ID                flag, status, checkpoint and every message to the person, as JSON
"""
import json
import os
import sqlite3
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, "/app/shared/skills")
HOME = Path(os.environ["JHT_HOME"])
PROFILE = """name: Jane Example
first_name: Jane
last_name: Example
location: Springfield
availability: Immediately
notice_period: None
work_authorization: Example country
sponsorship: 'No'
salary_expectations: 50000 EUR
relocation: 'No'
contacts:
  email: jane@example.com
  phone: '+1 202 555 0100'
"""
PAGE = ("<h1>Jane Example</h1><p>jane@example.com</p>" + "".join(
    f"<h2>Made-up role {n}</h2><p>" + "Work described only to fill a page of a test. " * 8 + "</p>" for n in range(1, 6)))


def setup(urls):
    from _db import ensure_schema, get_db
    from playwright.sync_api import sync_playwright

    (HOME / "profile").mkdir(parents=True, exist_ok=True)
    (HOME / "profile" / "candidate_profile.yml").write_text(PROFILE)
    (HOME / "jht.config.json").write_text(json.dumps({
        "active_provider": "glm", "harness": "pi",
        "providers": {"glm": {"auth_method": "api_key", "api_key_ref": {"type": "ref", "source": "env", "id": "MADE_UP_API_KEY"}}},
        "applications": {"auto_apply": {"enabled": True, "mode": "authorised"}}}))
    cv = HOME / "cv.pdf"
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--no-sandbox"])
        page = browser.new_page()
        page.set_content(PAGE)
        page.pdf(path=str(cv), format="A4")
        browser.close()
    conn = get_db()
    ensure_schema(conn)
    for n, url in enumerate(urls, 1):
        conn.execute("INSERT INTO positions (id, title, company, url, status) VALUES (?, 'Backend Engineer', ?, ?, 'ready')",
                     (n, f"Example {n}", url))
        conn.execute("INSERT INTO applications (position_id, cv_pdf_path) VALUES (?, ?)", (n, str(cv)))
    conn.commit()


def web_yes(pid, instant):
    from _db import get_db
    from apply_request import write_authorisation

    conn = get_db()
    write_authorisation(conn, int(pid), True, "user_web", instant=instant)
    conn.commit()


def move(pid, url):
    done = subprocess.run([sys.executable, "/app/shared/skills/db_update.py", "position", pid, "--url", url],
                          capture_output=True, text=True)
    if done.returncode:
        sys.exit(done.stdout + done.stderr)


def state(pid):
    conn = sqlite3.connect(HOME / "jobs.db")
    conn.row_factory = sqlite3.Row
    row = dict(conn.execute("SELECT status, url, apply_requested, apply_requested_at, apply_requested_by FROM positions WHERE id = ?",
                            (pid,)).fetchone())
    saved = HOME / ".cache" / "apply-flow" / f"{pid}.json"
    row["checkpoint"] = {k: v for k, v in json.loads(saved.read_text()).items()
                         if k in ("state", "blocked_reason", "submit_started", "completed_steps")} if saved.exists() else None
    columns = [c[1] for c in conn.execute("PRAGMA table_info(pending_user_messages)")]
    body = next(c for c in ("message", "body", "text", "content") if c in columns)
    row["messages"] = [m[0] for m in conn.execute(f"SELECT {body} FROM pending_user_messages ORDER BY id")]
    print(json.dumps(row))


{"setup": lambda a: setup(a), "web-yes": lambda a: web_yes(*a), "move": lambda a: move(*a), "state": lambda a: state(*a)}[
    sys.argv[1]](sys.argv[2:])
