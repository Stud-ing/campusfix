# CampusFix

Campus maintenance complaints with deadlines and Slack alerts. Students report a fault, staff move it from Open to Resolved, and a watcher checks every five minutes for missed deadlines and posts one Slack alert for each.

## Quick start on Windows

Install Python, download this repository, then double-click `START_HERE.bat`. It installs Flask, asks for your Slack webhook URL, runs test case TC-01, adds demo data, sends the overdue alerts and opens the app. On Mac or Linux, run `python start.py`.

## Run it step by step

Needs Python 3.10 or later.

```
python -m venv venv
venv\Scripts\activate          (Windows)
source venv/bin/activate       (Mac or Linux)
pip install -r requirements.txt
```

Copy `.env.example` to `.env` and set `STAFF_PASSWORD`. Then:

```
python seed_demo.py            (optional demo data)
python app.py
```

Open http://127.0.0.1:5000

## Connect Slack

1. Create a free workspace at slack.com and add a channel called `campus-alerts`.
2. Go to https://api.slack.com/apps, click **Create New App**, name it CampusFix and pick your workspace.
3. Open **Incoming Webhooks** and switch **Activate Incoming Webhooks** on.
4. Click **Add New Webhook to Workspace**, choose `#campus-alerts` and authorise it.
5. Copy the webhook URL into `.env` as `SLACK_WEBHOOK_URL=...` and restart `python app.py`.

With the demo data loaded, two overdue alerts appear in the channel within seconds. Keep the URL secret: `.env` is already in `.gitignore`.

## If Slack alerts do not arrive

- Check that `SLACK_WEBHOOK_URL` in `.env` is the full link, starting with `https://hooks.slack.com/`. Restart the app after changing it.
- Look at **Slack alerts waiting** on the dashboard. A number above 0 means the alert is saved and will be tried again within five minutes.
- Look for `Slack alert failed` in the window running the app. `HTTPError` usually means the link is wrong or was removed. `URLError` usually means there is no internet.
- Each complaint sends one overdue alert only, so a second check does not post it again.

## Tests

```
python -m unittest tests.test_overdue_alert -v     (test case TC-01)
python -m unittest -v                              (all 15 tests)
```

GitHub also runs all the tests on every push. To send the demo alerts from GitHub, save the webhook URL as a repository secret called `SLACK_WEBHOOK_URL`, then open **Actions > Tests and Slack demo > Run workflow**.

## Files

| File | Job |
|---|---|
| `app.py` | Web pages and staff sign-in |
| `rules.py` | Deadlines, allowed status changes, form checks |
| `watcher.py` | Finds overdue complaints, sends waiting alerts |
| `slack_notifier.py` | Builds and posts Slack messages |
| `db.py` | SQLite tables and queries |
| `start.py`, `START_HERE.bat` | One-step set-up and start |
