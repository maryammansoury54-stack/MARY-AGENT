"""The reminder clock: Mary's Telegram messages to the Owner at set times (see docs/GLOSSARY.md).

run.py calls tick() every half minute. Each Reminder is sent once; one that came due while
Mary was off is sent when she is back, marked late.
"""
from datetime import datetime, time, timedelta

SUMMARY_AT = time(9, 0)

LATE_AFTER = timedelta(minutes=5)  # ticks are half a minute apart; more than this means Mary was off


class ReminderClock:
    def __init__(self, cases, send):
        self.cases = cases
        self.send = send  # send(text): one message to the Owner

    def tick(self, now):
        for reminder in self.cases.upcoming_reminders():
            due = _due(reminder)
            if due > now:
                break  # the rest are later still
            late = (f" (دیر رسید؛ موعدش {reminder['day']} ساعت {reminder['time']} بود)"
                    if now - due > LATE_AFTER else "")
            self.send(f"⏰ یادآوری: {reminder['text']}{late}")
            self.cases.mark_reminder_sent(reminder)
        today = now.date().isoformat()
        if now.time() >= SUMMARY_AT and self.cases.summary_sent_on() != today:
            self.send(daily_summary(self.cases, today))
            self.cases.record_summary(today)


def daily_summary(cases, today):
    """The Owner's morning message, built from the Case Files without the model (so it costs nothing)."""
    follow_ups = [
        (f"• عقب‌افتاده از {c['follow_up_date']}" if c["follow_up_date"] < today
         else "• امروز" + (f" ساعت {c['follow_up_time']}" if c["follow_up_time"] else ""))
        + f" — {c['name']}: {c['follow_up_action']}"
        for c in cases.list() if c["follow_up_date"] and c["follow_up_date"] <= today]
    reminders = [f"• ساعت {r['time']} — {r['text']}" for r in cases.upcoming_reminders()
                 if r["kind"] == "free" and r["day"] == today]
    checkups = ([f"• منتظر تأیید تو: چک‌آپ {d['name']} (پیش‌نویس {d['id']})"
                 for d in cases.drafts_with_status("waiting")]
                + [f"• تأیید شده ولی هنوز فرستاده نشده: چک‌آپ {d['name']} (پیش‌نویس {d['id']})"
                   for d in cases.drafts_with_status("approved")])
    parts = [(title, lines) for title, lines in (("پیگیری‌ها:", follow_ups),
                                                  ("یادآوری‌های امروز:", reminders),
                                                  ("چک‌آپ‌ها:", checkups)) if lines]
    if not parts:
        return f"خلاصهٔ امروز ({today}): امروز کاری در صف نیست."
    return f"خلاصهٔ امروز ({today}):\n\n" + "\n\n".join(
        "\n".join([title, *lines]) for title, lines in parts)


def _due(reminder):
    return datetime.fromisoformat(f"{reminder['day']} {reminder['time']}")
