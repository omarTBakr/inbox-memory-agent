"""The app with a stand-in mailbox and calendar, for the demo recording and for trying the UI.

    DATABASE_URL=postgresql://... python demo/record/serve.py      # then open http://localhost:8010

The model, the memory and the whole pipeline are the real ones. Only Google is replaced
(tests/fakes.py), and Telegram is off, so nothing can be sent. Use an empty database:
the demo profile is saved into it, and every start is a new user with an empty memory.
"""

import os
import sys
import time
from datetime import timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tests"))
if not os.environ.get("DATABASE_URL"):
    sys.exit("Set DATABASE_URL to an empty demo database (never the one with your own memories).")
PORT = int(os.environ.get("DEMO_PORT", 8010))
START = f"demo_{int(time.time())}"
os.environ |= {"APP_ENV": "demo", "APP_USER_ID": START, "MEMORY_NAMESPACE": START, "NOTIFY_DRY_RUN": "true",
               "TELEGRAM_BOT_TOKEN": "", "TELEGRAM_LISTENER_ENABLED": "false", "MLFLOW_ENABLED": "false",
               "GMAIL_WATCHER_ENABLED": "false", "UI_BASE_URL": ""}

import uvicorn  # noqa: E402
import yaml  # noqa: E402
from fastapi import HTTPException  # noqa: E402
from fakes import FakeCalendar, FakeGmail  # noqa: E402

from email_assistant import config_store, gcal  # noqa: E402
from email_assistant.api import main  # noqa: E402
from email_assistant.memory.store import setup_database  # noqa: E402
from email_assistant.gmail import client, replies, watcher  # noqa: E402
from email_assistant.profile import load_profile  # noqa: E402

EMAILS = yaml.safe_load((HERE / "emails.yml").read_text())
gmail = FakeGmail()


def prepare() -> None:
    setup_database()
    profile = config_store.yaml_section("profile")
    profile["user"].update(EMAILS["owner"])
    config_store.save("profile", profile)
    config_store.save("calendar", config_store.section("calendar").model_dump() | {"enabled": True})
    config_store.save("notifications", config_store.section("notifications").model_dump() | {"dry_run": True})
    client.get_service = replies.get_service = lambda: gmail
    # busy on the meeting day from 09:00 to 11:00
    day = meeting_day()
    offset = gcal.now(load_profile()).strftime("%z")
    offset = f"{offset[:3]}:{offset[3:]}"
    calendar = FakeCalendar([(f"{day}T09:00:00{offset}", f"{day}T11:00:00{offset}")])
    gcal._service = lambda: calendar
    watcher.check_once()  # remembers where the mailbox is; only later emails are handled


def meeting_day():
    """The Tuesday after next Monday: always a working day in the future."""
    today = gcal.now(load_profile()).date()
    return today + timedelta(days=(7 - today.weekday()) + 1)


@main.app.post("/api/demo/{name}", include_in_schema=False)
def receive(name: str) -> dict:
    """One of the emails in emails.yml arrives and is handled."""
    if name not in EMAILS["emails"]:
        raise HTTPException(404, name)
    email = EMAILS["emails"][name]
    gmail.receive(email["from"], email["subject"], email["body"].format(day=f"{meeting_day():%A %-d %B}"),
                  **email.get("headers", {}))
    return watcher.check_once()


# the app's catch-all route for the UI must stay last
routes = main.app.router.routes
routes.insert(0, routes.pop())

if __name__ == "__main__":
    prepare()
    uvicorn.run(main.app, host="127.0.0.1", port=PORT, log_level="warning")
