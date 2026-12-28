"""Settings. Values come from environment variables or a local .env file."""
import os
import secrets
from pathlib import Path

BASE = Path(__file__).parent


def load_env(path=BASE / ".env"):
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


load_env()
DB_PATH = os.environ.get("CAMPUSFIX_DB", str(BASE / "campusfix.db"))
SLACK_WEBHOOK_URL = os.environ.get("SLACK_WEBHOOK_URL", "")
STAFF_PASSWORD = os.environ.get("STAFF_PASSWORD", "")
SECRET_KEY = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
CHECK_INTERVAL_SECONDS = int(os.environ.get("CHECK_INTERVAL_SECONDS", "300"))
