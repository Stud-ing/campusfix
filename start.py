"""One-step start: sets up .env, adds demo data, sends alerts, opens the app."""
import secrets
import subprocess
import sys
import threading
import webbrowser
from pathlib import Path

HERE = Path(__file__).parent
ENV = HERE / ".env"


def ask_link():
    while True:
        link = input("\nPaste your Slack Webhook URL and press Enter:\n> ").strip()
        if link.startswith("https://hooks.slack.com/"):
            return link
        print("That does not look right. It should start with https://hooks.slack.com/")


def main():
    print("Installing Flask (needs internet)...")
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-r",
                    str(HERE / "requirements.txt")], check=True)

    if not ENV.exists():
        password = secrets.token_hex(4)
        ENV.write_text(f"SLACK_WEBHOOK_URL={ask_link()}\nSTAFF_PASSWORD={password}\n"
                       f"SECRET_KEY={secrets.token_hex(32)}\n"
                       "CHECK_INTERVAL_SECONDS=300\n", encoding="utf-8")
        print("\nYour staff password is", password, "(saved in the .env file)")

    print("\n--- Test case TC-01 ---", flush=True)
    subprocess.run([sys.executable, "-m", "unittest",
                    "tests.test_overdue_alert", "-v"], cwd=HERE)

    import config
    import db
    import watcher
    if not Path(config.DB_PATH).exists():
        subprocess.run([sys.executable, "seed_demo.py"], cwd=HERE, check=True)

    print("\n--- Slack ---")
    _, sent = watcher.run_once()
    con = db.connect(config.DB_PATH)
    waiting = db.summary(con)["pending_alerts"]
    con.close()
    if waiting:
        print("Slack did NOT accept the alert. Delete the .env file, run this"
              " again and paste the link once more.")
    elif sent:
        print(f"{sent} alert(s) sent. Look at #campus-alerts in Slack.")
    else:
        print("No new alerts. They were already sent earlier.")

    print("\nThe app is at http://127.0.0.1:5000  (close this window to stop it)")
    threading.Timer(2, webbrowser.open, ["http://127.0.0.1:5000"]).start()
    from app import app
    watcher.start_background()
    app.run(host="127.0.0.1", port=5000, debug=False)


if __name__ == "__main__":
    main()
