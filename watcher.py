"""Watcher: finds overdue complaints and sends waiting Slack alerts."""
import logging
import threading
from datetime import datetime

import config
import db
import rules
import slack_notifier


def check_overdue(con, now=None):
    """Mark each newly overdue complaint once and queue one alert for it."""
    now = now or datetime.now()
    found = []
    rows = con.execute("SELECT * FROM complaints WHERE status!='Resolved'"
                       " AND escalated=0").fetchall()
    for row in rows:
        if rules.is_overdue(datetime.fromisoformat(row["due_at"]), now,
                            row["status"]):
            with con:   # saved before any alert is sent
                con.execute("UPDATE complaints SET escalated=1 WHERE id=?",
                            (row["id"],))
                db.log(con, row["id"], "Deadline missed, escalated", now)
                db.queue_alert(con, row["id"], "overdue", now)
            found.append(row["id"])
    return found


def send_pending(con, send=None, now=None):
    """Send waiting alerts. A failed one stays pending for the next check."""
    send = send or slack_notifier.send
    now = now or datetime.now()
    sent = 0
    for alert in con.execute("SELECT * FROM alerts WHERE state='pending'"
                             " ORDER BY id").fetchall():
        row = db.get(con, alert["complaint_id"])
        ok = send(slack_notifier.build_message(row, alert["kind"]))
        with con:
            con.execute(
                "UPDATE alerts SET attempts=attempts+1, state=?, sent_at=?"
                " WHERE id=?", ("sent" if ok else "pending",
                                db.iso(now) if ok else None, alert["id"]))
        sent += ok
    return sent


_lock = threading.Lock()


def run_once(path=None):
    """One full check. The lock stops two checks sending the same alert."""
    with _lock:
        con = db.connect(path or config.DB_PATH)
        try:
            return len(check_overdue(con)), send_pending(con)
        finally:
            con.close()


def start_background():
    stop = threading.Event()

    def loop():
        while not stop.is_set():
            try:
                run_once()
            except Exception:
                logging.getLogger("campusfix").exception("Check failed")
            stop.wait(config.CHECK_INTERVAL_SECONDS)

    threading.Thread(target=loop, daemon=True).start()
    return stop


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    print("Overdue: %d, alerts sent: %d" % run_once())
