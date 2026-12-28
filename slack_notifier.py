"""Slack integration through an Incoming Webhook."""
import json
import logging
import urllib.request

import config

log = logging.getLogger("campusfix.slack")


def escape(text):
    """Slack needs & < > escaped. This also stops a user typing <!channel>."""
    return (str(text).replace("&", "&amp;")
            .replace("<", "&lt;").replace(">", "&gt;"))


def build_message(row, kind):
    head = (":rotating_light: *OVERDUE*" if kind == "overdue"
            else ":memo: *New complaint*")
    late = "was due" if kind == "overdue" else "due"
    return (f"{head} #{row['id']} [{row['priority']}] {escape(row['category'])}"
            f" at {escape(row['location'])}\n"
            f"{escape(row['description'])}\n"
            f"Status: {row['status']} | Assigned to: "
            f"{escape(row['assignee'] or 'nobody')} | {late} "
            f"{row['due_at'].replace('T', ' ')[:16]}")


def send(text, url=None):
    """Post one message. Returns True if Slack accepted it. Never raises."""
    url = url or config.SLACK_WEBHOOK_URL
    if not url:
        log.warning("Slack webhook is not set, alert kept as pending")
        return False
    try:
        request = urllib.request.Request(
            url, data=json.dumps({"text": text}).encode("utf-8"),
            headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=10) as reply:
            return reply.status == 200
    except Exception as error:
        # Only the error type is logged: the message could contain the secret URL.
        log.error("Slack alert failed (%s)", type(error).__name__)
        return False
