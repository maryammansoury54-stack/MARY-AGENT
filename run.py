"""Start Mary: local web chat + (optionally) the Telegram bot."""
import os
import sys
import threading
import time
import webbrowser
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).parent / ".env")

brain = os.getenv("MARY_BRAIN", "openai").strip().lower()
if brain == "openai" and not os.getenv("OPENAI_API_KEY"):
    sys.exit("OPENAI_API_KEY is missing. Copy .env.example to .env and fill it in.")
print(f"[brain] Mary thinks with {brain}")

from brain import Mary  # noqa: E402  (needs the env loaded first)
from reminders import ReminderClock  # noqa: E402
from telegram_bot import run_telegram, telegram_sender  # noqa: E402
from web import create_app  # noqa: E402

mary = Mary()

token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
if token:
    threading.Thread(
        target=run_telegram,
        args=(mary, token, os.getenv("TELEGRAM_ALLOWED_USER_ID", "").strip()),
        daemon=True,
    ).start()
else:
    print("[telegram] TELEGRAM_BOT_TOKEN not set; Telegram bot is off")

owner_id = os.getenv("TELEGRAM_ALLOWED_USER_ID", "").strip()
if token and owner_id:
    clock = ReminderClock(mary.cases, telegram_sender(token, owner_id))

    def keep_time():
        while True:
            try:
                clock.tick(datetime.now())
            except Exception as e:  # e.g. no network: try again on the next tick
                print(f"[reminders] {e}")
            time.sleep(30)

    threading.Thread(target=keep_time, daemon=True).start()
    print("[reminders] on: reminders and the 09:00 summary go to Telegram")
else:
    print("[reminders] off: needs TELEGRAM_BOT_TOKEN and TELEGRAM_ALLOWED_USER_ID")

port = int(os.getenv("WEB_PORT", "5000"))
url = f"http://127.0.0.1:{port}"
print(f"[web] Mary is at {url}")
threading.Timer(1.5, lambda: webbrowser.open(url)).start()
create_app(mary).run(host="127.0.0.1", port=port)
