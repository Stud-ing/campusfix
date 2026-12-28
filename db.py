"""Data layer. All SQL is here. Times are stored as local ISO text."""
import sqlite3
from datetime import datetime

import rules

SCHEMA = """
CREATE TABLE IF NOT EXISTS complaints (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    category TEXT NOT NULL,
    location TEXT NOT NULL,
    description TEXT NOT NULL,
    priority TEXT NOT NULL CHECK (priority IN ('Critical','High','Medium','Low')),
    status TEXT NOT NULL DEFAULT 'Open'
        CHECK (status IN ('Open','Assigned','In Progress','Resolved')),
    assignee TEXT,
    report_count INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    due_at TEXT NOT NULL,
    resolved_at TEXT,
    escalated INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    complaint_id INTEGER NOT NULL REFERENCES complaints(id),
    at TEXT NOT NULL,
    note TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS alerts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    complaint_id INTEGER NOT NULL REFERENCES complaints(id),
    kind TEXT NOT NULL CHECK (kind IN ('new','overdue')),
    state TEXT NOT NULL DEFAULT 'pending' CHECK (state IN ('pending','sent')),
    attempts INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    sent_at TEXT,
    UNIQUE (complaint_id, kind)
);
"""


def connect(path):
    con = sqlite3.connect(path, timeout=10)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    con.executescript(SCHEMA)
    return con


def iso(t):
    return t.isoformat(timespec="seconds")


def log(con, cid, note, now):
    con.execute("INSERT INTO events (complaint_id, at, note) VALUES (?,?,?)",
                (cid, iso(now), note))


def queue_alert(con, cid, kind, now):
    """One alert per complaint and kind. The UNIQUE rule stops repeats."""
    con.execute("INSERT OR IGNORE INTO alerts (complaint_id, kind, created_at)"
                " VALUES (?,?,?)", (cid, kind, iso(now)))


def add_complaint(con, data, now=None):
    """Save a complaint. Returns (id, True) if new, (id, False) if a repeat."""
    now = now or datetime.now()
    with con:
        same = con.execute(
            "SELECT id FROM complaints WHERE category=? AND lower(location)=lower(?)"
            " AND status!='Resolved' ORDER BY id LIMIT 1",
            (data["category"], data["location"])).fetchone()
        if same:
            con.execute("UPDATE complaints SET report_count=report_count+1"
                        " WHERE id=?", (same["id"],))
            log(con, same["id"], "Reported again: " + data["description"], now)
            return same["id"], False
        cid = con.execute(
            "INSERT INTO complaints (category, location, description, priority,"
            " created_at, due_at) VALUES (?,?,?,?,?,?)",
            (data["category"], data["location"], data["description"],
             data["priority"], iso(now),
             iso(rules.due_at(now, data["priority"])))).lastrowid
        log(con, cid, "Complaint registered", now)
        queue_alert(con, cid, "new", now)
    return cid, True


def get(con, cid):
    return con.execute("SELECT * FROM complaints WHERE id=?", (cid,)).fetchone()


def events(con, cid):
    return con.execute("SELECT * FROM events WHERE complaint_id=? ORDER BY id",
                       (cid,)).fetchall()


def move(con, cid, new, assignee="", now=None):
    """Change status if the workflow allows it. Returns an error text or None."""
    now = now or datetime.now()
    row = get(con, cid)
    if row is None:
        return "Complaint not found."
    if not rules.can_move(row["status"], new):
        return f"Cannot move from {row['status']} to {new}."
    if new == "Assigned" and not assignee.strip():
        return "Enter the name of the person assigned."
    with con:
        con.execute(
            "UPDATE complaints SET status=?, assignee=COALESCE(?, assignee),"
            " resolved_at=? WHERE id=?",
            (new, assignee.strip()[:60] or None,
             iso(now) if new == "Resolved" else None, cid))
        note = f"Status changed from {row['status']} to {new}"
        if new == "Assigned":
            note += f" ({assignee.strip()[:60]})"
        log(con, cid, note, now)
    return None


def listing(con, status="", category=""):
    sql, args = "SELECT * FROM complaints WHERE 1=1", []
    if status:
        sql, args = sql + " AND status=?", args + [status]
    if category:
        sql, args = sql + " AND category=?", args + [category]
    return con.execute(
        sql + " ORDER BY status='Resolved', due_at", args).fetchall()


def summary(con, now=None):
    now = iso(now or datetime.now())
    one = lambda q, *a: con.execute(q, a).fetchone()[0]
    return {
        "open": one("SELECT COUNT(*) FROM complaints WHERE status!='Resolved'"),
        "overdue": one("SELECT COUNT(*) FROM complaints WHERE status!='Resolved'"
                       " AND due_at<?", now),
        "resolved": one("SELECT COUNT(*) FROM complaints WHERE status='Resolved'"),
        "avg_hours": one("SELECT ROUND(AVG((julianday(resolved_at)-"
                         "julianday(created_at))*24),1) FROM complaints"
                         " WHERE status='Resolved'"),
        "pending_alerts": one("SELECT COUNT(*) FROM alerts WHERE state='pending'"),
        "by_category": con.execute(
            "SELECT category, COUNT(*) n FROM complaints WHERE status!='Resolved'"
            " GROUP BY category ORDER BY n DESC, category").fetchall(),
    }
