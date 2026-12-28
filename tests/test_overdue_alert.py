"""TC-01: an overdue complaint raises exactly one Slack alert."""
import unittest
from datetime import datetime, timedelta

import db
import watcher

START = datetime(2026, 12, 21, 10, 0)
FAULT = {"category": "Electrical", "location": "Lab 3, Block B",
         "description": "Two power sockets are not working", "priority": "High"}


class TestOverdueAlert(unittest.TestCase):
    def setUp(self):
        self.con = db.connect(":memory:")
        self.cid, _ = db.add_complaint(self.con, FAULT, START)
        self.con.execute("DELETE FROM alerts")   # ignore the "new" alert
        self.sent = []

    def tearDown(self):
        self.con.close()

    def slack_ok(self, text):
        self.sent.append(text)
        return True

    def check(self, hours, slack):
        now = START + timedelta(hours=hours)
        found = watcher.check_overdue(self.con, now)
        watcher.send_pending(self.con, slack, now)
        return found

    def test_a_late_complaint_sends_one_alert(self):
        self.assertEqual(self.check(25, self.slack_ok), [self.cid])
        self.assertEqual(len(self.sent), 1)
        self.assertIn("OVERDUE", self.sent[0])

    def test_b_exactly_on_deadline_sends_nothing(self):
        self.assertEqual(self.check(24, self.slack_ok), [])
        self.assertEqual(self.sent, [])

    def test_c_second_check_does_not_repeat(self):
        self.check(25, self.slack_ok)
        self.assertEqual(self.check(26, self.slack_ok), [])
        self.assertEqual(len(self.sent), 1)

    def test_d_slack_down_keeps_alert_for_retry(self):
        self.check(25, lambda text: False)
        self.assertEqual(db.get(self.con, self.cid)["escalated"], 1)
        self.check(26, self.slack_ok)
        self.assertEqual(len(self.sent), 1)


if __name__ == "__main__":
    unittest.main()
