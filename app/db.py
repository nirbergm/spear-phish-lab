"""
Database layer — a thin wrapper around SQLite.

SQLite is a tiny, file-based database built into Python (the sqlite3 module).
The whole database is a single file (data/campaign.db) — there is no server to run.

Tables:
  targets — one row per generated email (who it was for)
  events  — one row per tracked action (email opened / link clicked)
"""
import sqlite3
from contextlib import closing
from datetime import datetime, timezone

from app import config


def get_connection() -> sqlite3.Connection:
    """Opens a connection to the SQLite file.

    row_factory = sqlite3.Row lets us read columns by name (row["token"])
    instead of by numeric index.
    """
    conn = sqlite3.connect(config.DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def _execute(sql: str, params: tuple = ()) -> None:
    """Runs a write query (INSERT/CREATE), commits it, and closes the connection.

    `closing(...)` guarantees the connection is closed; the inner `conn` as a
    context manager commits on success or rolls back on error.
    """
    with closing(get_connection()) as conn, conn:
        conn.execute(sql, params)


def _query(sql: str, params: tuple = ()) -> list:
    """Runs a read query (SELECT) and returns the rows as a list of dicts."""
    with closing(get_connection()) as conn:
        rows = conn.execute(sql, params).fetchall()
        return [dict(r) for r in rows]


def _now() -> str:
    """Current UTC time as an ISO string, e.g. '2026-12-27T14:05:00+00:00'."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def init_db() -> None:
    """Creates the tables if they do not exist yet. Safe to call on every run."""
    _execute(
        """
        CREATE TABLE IF NOT EXISTS targets (
            token      TEXT PRIMARY KEY,
            full_name  TEXT,
            role       TEXT,
            company    TEXT,
            email      TEXT,
            subject    TEXT,
            created_at TEXT
        )
        """
    )
    _execute(
        """
        CREATE TABLE IF NOT EXISTS events (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            token      TEXT,
            event_type TEXT,
            ip         TEXT,
            user_agent TEXT,
            created_at TEXT
        )
        """
    )


def clear_all() -> None:
    """Removes every target and event, leaving the empty tables in place.

    Used to start a demo from a clean dashboard (see app/reset_db.py).
    """
    _execute("DELETE FROM events")
    _execute("DELETE FROM targets")


def add_target(token: str, full_name: str, role: str, company: str,
               email: str, subject: str) -> None:
    """Records who a generated email was created for.

    INSERT OR REPLACE: if we regenerate for the same token, overwrite the row.
    The '?' placeholders are parameterized queries — they prevent SQL injection.
    """
    _execute(
        "INSERT OR REPLACE INTO targets "
        "(token, full_name, role, company, email, subject, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (token, full_name, role, company, email, subject, _now()),
    )


def log_event(token: str, event_type: str, ip: str = None, user_agent: str = None) -> None:
    """Records a tracked action. event_type is 'open' or 'click'."""
    _execute(
        "INSERT INTO events (token, event_type, ip, user_agent, created_at) "
        "VALUES (?, ?, ?, ?, ?)",
        (token, event_type, ip, user_agent, _now()),
    )


def get_events() -> list:
    """Returns all events, newest first."""
    return _query("SELECT * FROM events ORDER BY id DESC")


def get_summary() -> dict:
    """Returns campaign totals: how many targets and how many unique opens/clicks.

    COUNT(DISTINCT token) counts each person at most once, so repeated pixel
    loads or page refreshes can never inflate the numbers.
    Open/click rates are computed in Python so we never divide by zero.
    """
    row = _query(
        """
        SELECT
            (SELECT COUNT(*) FROM targets) AS total_targets,
            (SELECT COUNT(DISTINCT token) FROM events WHERE event_type = 'open')  AS opened,
            (SELECT COUNT(DISTINCT token) FROM events WHERE event_type = 'click') AS clicked
        """
    )[0]

    total = row["total_targets"]
    opened = row["opened"]
    clicked = row["clicked"]
    return {
        "total_targets": total,
        "opened": opened,
        "clicked": clicked,
        "open_rate": round(100 * opened / total) if total else 0,
        "click_rate": round(100 * clicked / total) if total else 0,
    }


def get_targets_with_stats() -> list:
    """Returns every target joined with whether it was opened/clicked and when.

    LEFT JOIN keeps targets that have no events yet (opened/clicked = 0).
    MAX(CASE ...) yields 1 if at least one matching event exists, else 0 -- a
    yes/no flag that ignores duplicate events. MIN(... created_at) is the first
    time that kind of event happened.
    """
    return _query(
        """
        SELECT
            t.token, t.full_name, t.role, t.company, t.email, t.subject, t.created_at,
            MAX(CASE WHEN e.event_type = 'open'  THEN 1 ELSE 0 END) AS opened,
            MAX(CASE WHEN e.event_type = 'click' THEN 1 ELSE 0 END) AS clicked,
            MIN(CASE WHEN e.event_type = 'open'  THEN e.created_at END) AS first_open,
            MIN(CASE WHEN e.event_type = 'click' THEN e.created_at END) AS first_click
        FROM targets t
        LEFT JOIN events e ON e.token = t.token
        GROUP BY t.token
        ORDER BY t.created_at DESC
        """
    )


# ---------- Manual test: python -m app.db ----------
if __name__ == "__main__":
    init_db()
    print("DB initialized at:", config.DB_PATH)

    # insert two demo events so we can see reading works
    log_event("demo-token-123", "open", ip="127.0.0.1", user_agent="test-agent")
    log_event("demo-token-123", "click", ip="127.0.0.1", user_agent="test-agent")

    events = get_events()
    print(f"events in DB: {len(events)}")
    for e in events:
        print(f"  #{e['id']} {e['event_type']} token={e['token']} at {e['created_at']}")
