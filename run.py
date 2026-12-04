"""Start Mary: local web chat + (optionally) the Telegram bot."""
import os
import sys
import threading
import webbrowser
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).parent / ".env")

if not os.getenv("OPENAI_API_KEY"):
    sys.exit("OPENAI_API_KEY is missing. Copy .env.example to .env and fill it in.")

from brain import Mary  # noqa: E402  (needs the env loaded first)
from telegram_bot import run_telegram  # noqa: E402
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

port = int(os.getenv("WEB_PORT", "5000"))
url = f"http://127.0.0.1:{port}"
print(f"[web] Mary is at {url}")
threading.Timer(1.5, lambda: webbrowser.open(url)).start()
create_app(mary).run(host="127.0.0.1", port=port)
