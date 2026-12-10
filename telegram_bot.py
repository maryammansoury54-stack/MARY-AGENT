"""Telegram bot for Mary, using long polling (no server or public URL needed).

Only the owner's Telegram user id (TELEGRAM_ALLOWED_USER_ID) can talk to Mary.
"""
import time

import requests


def _hide(token, error):
    """Request errors quote the URL, and the URL holds the bot token: never log it."""
    return str(error).replace(token, "<token>")


def telegram_sender(token: str, chat_id: str):
    """send(text): one message to the Owner's private chat (its id is the Owner's user id)."""
    def send(text):
        try:
            r = requests.post(f"https://api.telegram.org/bot{token}/sendMessage",
                              json={"chat_id": chat_id, "text": text[:4000]}, timeout=30)
            r.raise_for_status()
        except requests.RequestException as e:  # not sent: the clock tries again on its next tick
            raise ConnectionError(f"Telegram did not take the message: {_hide(token, e)}") from None
    return send


def run_telegram(mary, token: str, allowed_user_id: str):
    api = f"https://api.telegram.org/bot{token}"

    def send(chat_id, text):
        for i in range(0, max(len(text), 1), 4000):  # Telegram limit is 4096 chars
            requests.post(f"{api}/sendMessage",
                          json={"chat_id": chat_id, "text": text[i:i + 4000] or "…"},
                          timeout=30)

    offset = None
    print("[telegram] bot is running")
    while True:
        try:
            r = requests.get(f"{api}/getUpdates",
                             params={"timeout": 50, "offset": offset}, timeout=60)
            updates = r.json().get("result", [])
        except Exception as e:  # network hiccup: wait and retry
            print(f"[telegram] polling error: {_hide(token, e)}")
            time.sleep(5)
            continue

        for u in updates:
            offset = u["update_id"] + 1
            m = u.get("message")
            if not m or "text" not in m:
                continue
            chat_id = m["chat"]["id"]
            user_id = str(m["from"]["id"])
            text = m["text"].strip()

            try:
                if not allowed_user_id:
                    send(chat_id, f"شناسه‌ی تلگرام شما: {user_id}\n"
                                  "این عدد را در فایل .env جلوی TELEGRAM_ALLOWED_USER_ID بگذارید "
                                  "و Mary را دوباره اجرا کنید.")
                    continue
                if user_id != str(allowed_user_id):
                    send(chat_id, "این یک دستیار خصوصی است.")
                    continue

                if text in ("/start", "/new"):
                    mary.reset("telegram")
                    send(chat_id, "سلام! من Mary هستم. گفت‌وگوی تازه شروع شد. چه کمکی از دستم برمی‌آید؟")
                    continue
                if text == "/memory":
                    send(chat_id, "حافظه‌ی من:\n" + mary.memory.facts_text())
                    continue

                requests.post(f"{api}/sendChatAction",
                              json={"chat_id": chat_id, "action": "typing"}, timeout=10)
                send(chat_id, mary.chat("telegram", text))
            except Exception as e:
                print(f"[telegram] error handling message: {_hide(token, e)}")
