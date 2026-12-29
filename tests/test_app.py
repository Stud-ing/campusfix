"""Supporting tests: rules, workflow, Slack request and web pages."""
import json
import os
import tempfile
import threading
import unittest
from datetime import datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest import mock

import app as web
import config
import db
import rules
import slack_notifier
import watcher

GOOD = {"category": "Plumbing", "location": "Block A washroom",
        "description": "Tap is leaking all day", "priority": "Medium"}


class TestRules(unittest.TestCase):
    def test_deadline_for_each_priority(self):
        t = datetime(2026, 12, 21, 10, 0)
        hours = {p: (rules.due_at(t, p) - t).total_seconds() / 3600
                 for p in rules.SLA_HOURS}
        self.assertEqual(hours, {"Critical": 4, "High": 24, "Medium": 72, "Low": 168})

    def test_resolved_complaint_is_never_overdue(self):
        due = datetime(2026, 12, 21, 10, 0)
        now = datetime(2026, 12, 25, 10, 0)
        self.assertTrue(rules.is_overdue(due, now, "In Progress"))
        self.assertFalse(rules.is_overdue(due, now, "Resolved"))

    def test_bad_form_names_each_field(self):
        _, errors = rules.validate({"category": "x", "priority": "x",
                                    "location": "", "description": "short"})
        self.assertEqual([e.split(":")[0] for e in errors],
                         ["Category", "Priority", "Location", "Description"])


class TestWorkflow(unittest.TestCase):
    def setUp(self):
        self.con = db.connect(":memory:")
        self.addCleanup(self.con.close)

    def test_steps_cannot_be_skipped(self):
        cid, _ = db.add_complaint(self.con, GOOD)
        self.assertIn("Cannot move", db.move(self.con, cid, "Resolved"))
        self.assertIsNone(db.move(self.con, cid, "Assigned", "Ravi"))
        self.assertIsNone(db.move(self.con, cid, "In Progress"))
        self.assertIsNone(db.move(self.con, cid, "Resolved"))
        self.assertEqual(db.get(self.con, cid)["assignee"], "Ravi")
        self.assertEqual(len(db.events(self.con, cid)), 4)

    def test_repeat_report_joins_open_complaint(self):
        first, _ = db.add_complaint(self.con, GOOD)
        again, new = db.add_complaint(
            self.con, dict(GOOD, location="block a WASHROOM"))
        self.assertEqual((again, new), (first, False))
        self.assertEqual(db.get(self.con, first)["report_count"], 2)


class TestSlack(unittest.TestCase):
    def test_real_http_post_to_a_local_stand_in(self):
        got = []

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                size = int(self.headers["Content-Length"])
                got.append(json.loads(self.rfile.read(size)))
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b"ok")

            def log_message(self, *args):
                pass

        server = HTTPServer(("127.0.0.1", 0), Handler)
        self.addCleanup(server.server_close)
        threading.Thread(target=server.handle_request, daemon=True).start()
        self.assertTrue(slack_notifier.send(
            "hello", f"http://127.0.0.1:{server.server_port}/hook"))
        self.assertEqual(got, [{"text": "hello"}])

    def test_failure_is_logged_without_the_secret_address(self):
        with self.assertLogs("campusfix.slack", "ERROR") as logs:
            self.assertFalse(slack_notifier.send("x", "http://127.0.0.1:1/SECRET"))
        self.assertNotIn("SECRET", " ".join(logs.output))

    def test_user_text_cannot_ping_the_channel(self):
        self.assertEqual(slack_notifier.escape("<!channel>"), "&lt;!channel&gt;")


class TestPages(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = os.path.join(folder.name, "t.db")
        for patch in (mock.patch.dict(web.app.config, DB_PATH=path, TESTING=True),
                      mock.patch.object(config, "STAFF_PASSWORD", "pw"),
                      mock.patch.object(slack_notifier, "send", return_value=True)):
            patch.start()
            self.addCleanup(patch.stop)
        self.client = web.app.test_client()

    def test_report_sends_new_alert_and_shows_page(self):
        reply = self.client.post("/report", data=GOOD, follow_redirects=True)
        self.assertIn(b"Complaint #1 registered", reply.data)
        self.assertEqual(slack_notifier.send.call_count, 1)
        self.assertIn(b"Block A washroom", self.client.get("/").data)

    def test_only_staff_can_change_status(self):
        self.client.post("/report", data=GOOD)
        step = {"status": "Assigned", "assignee": "Ravi"}
        self.client.post("/complaint/1/move", data=step)
        self.assertIn(b"Open", self.client.get("/complaint/1").data)
        self.client.post("/login", data={"password": "pw"})
        reply = self.client.post("/complaint/1/move", data=step, follow_redirects=True)
        self.assertIn(b"Ravi", reply.data)

    def test_invalid_form_and_missing_page(self):
        self.assertEqual(self.client.post("/report", data={}).status_code, 400)
        self.assertEqual(self.client.get("/complaint/99").status_code, 404)


if __name__ == "__main__":
    unittest.main()
