"""create_ticket: follow-up tickets in SQLite (no approval needed: internal bookkeeping, not production or customer-facing)."""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone

from app import config
from app.tools.registry import ToolError, register

SCHEMA = """CREATE TABLE IF NOT EXISTS tickets (
    id INTEGER PRIMARY KEY AUTOINCREMENT, incident_id TEXT NOT NULL, title TEXT NOT NULL, description TEXT DEFAULT '',
    owner TEXT DEFAULT 'TBD', priority TEXT DEFAULT 'P3', status TEXT DEFAULT 'open', source TEXT DEFAULT 'postmortem',
    created_at TEXT NOT NULL, UNIQUE (incident_id, title))"""


def _conn() -> sqlite3.Connection:
    path = config.tickets_db()
    path.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(path, timeout=5)
    c.row_factory = sqlite3.Row
    c.execute(SCHEMA)
    return c


def list_tickets(incident_id: str | None = None) -> list[dict]:
    with _conn() as c:
        rows = c.execute("SELECT * FROM tickets" + (" WHERE incident_id=?" if incident_id else "") + " ORDER BY id",
                         (incident_id,) if incident_id else ()).fetchall()
    return [dict(r, ref=f"TKT-{r['id']}") for r in rows]


@register("create_ticket", "Create a follow-up ticket (idempotent per incident+title).", timeout_s=4, retries=1)
def create_ticket(incident_id: str, title: str, description: str = "", owner: str = "TBD", priority: str = "P3",
                  source: str = "postmortem") -> dict:
    if not title.strip():
        raise ToolError("bad_request", "title is required")
    if priority not in ("P1", "P2", "P3", "P4"):
        raise ToolError("bad_request", f"priority must be P1-P4, got {priority!r}")
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with _conn() as c:
        c.execute("INSERT OR IGNORE INTO tickets (incident_id,title,description,owner,priority,source,created_at) "
                  "VALUES (?,?,?,?,?,?,?)", (incident_id, title.strip(), description, owner, priority, source, now))
        row = c.execute("SELECT * FROM tickets WHERE incident_id=? AND title=?", (incident_id, title.strip())).fetchone()
    return {**dict(row), "ref": f"TKT-{row['id']}"}
