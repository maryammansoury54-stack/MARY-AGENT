"""The reminder clock: each tick sends what is due to the Owner, once (see docs/GLOSSARY.md)."""
from datetime import date, datetime

import pytest

from casefiles import CaseBook
from reminders import ReminderClock


class Inbox:
    """Stands in for Telegram: keeps what Mary sent the Owner."""

    def __init__(self):
        self.messages = []

    def __call__(self, text):
        self.messages.append(text)


@pytest.fixture
def book(tmp_path):
    return CaseBook(tmp_path / "cases.db", today=lambda: date(2026, 12, 8))


@pytest.fixture
def inbox():
    return Inbox()


def at(hh_mm, day="2026-12-08"):
    return datetime.fromisoformat(f"{day} {hh_mm}")


def test_a_reminder_goes_out_at_its_time_and_only_once(book, inbox):
    book.add_reminder("2026-12-08", "08:00", "pay the internet bill")
    clock = ReminderClock(book, inbox)

    clock.tick(at("07:59"))
    assert inbox.messages == []

    clock.tick(at("08:00"))
    clock.tick(at("08:01"))

    assert len(inbox.messages) == 1
    assert "pay the internet bill" in inbox.messages[0]
    assert "دیر" not in inbox.messages[0]
    assert book.upcoming_reminders() == []


def test_a_reminder_missed_while_mary_was_off_comes_late_and_says_so(book, inbox):
    book.add_reminder("2026-12-08", "08:00", "pay the internet bill")

    ReminderClock(book, inbox).tick(at("08:47"))

    assert len(inbox.messages) == 1
    assert "دیر رسید" in inbox.messages[0] and "08:00" in inbox.messages[0]


def test_a_follow_up_is_reminded_once_and_again_only_after_it_is_moved(book, inbox):
    marco = book.create("Marco Rossi")
    book.set_follow_up(marco["id"], "2026-12-08", "email the check-up", time="08:30")
    clock = ReminderClock(book, inbox)

    clock.tick(at("08:30"))
    clock.tick(at("08:31"))
    book.set_follow_up(marco["id"], "2026-12-08", "email the check-up", time="08:45")
    clock.tick(at("08:45"))

    assert len(inbox.messages) == 2
    assert all("Marco Rossi: email the check-up" in m for m in inbox.messages)
    assert book.get(marco["id"])["follow_up_date"] == "2026-12-08"  # the Follow-up itself stays


def test_a_reminder_that_could_not_be_sent_is_tried_again(book, inbox):
    book.add_reminder("2026-12-08", "08:00", "pay the internet bill")

    def no_network(text):
        raise ConnectionError("telegram is unreachable")

    with pytest.raises(ConnectionError):
        ReminderClock(book, no_network).tick(at("08:00"))
    ReminderClock(book, inbox).tick(at("08:00"))

    assert len(inbox.messages) == 1


def test_the_daily_summary_comes_once_a_day_from_nine_even_across_a_restart(tmp_path, inbox):
    path = tmp_path / "cases.db"

    ReminderClock(CaseBook(path), inbox).tick(at("08:59"))
    assert inbox.messages == []

    ReminderClock(CaseBook(path), inbox).tick(at("09:00"))
    ReminderClock(CaseBook(path), inbox).tick(at("13:10"))  # Mary was restarted at noon
    assert inbox.messages == ["خلاصهٔ امروز (2026-12-08): امروز کاری در صف نیست."]

    ReminderClock(CaseBook(path), inbox).tick(at("10:30", day="2026-12-09"))
    assert len(inbox.messages) == 2 and "2026-12-09" in inbox.messages[1]


def test_the_daily_summary_lists_what_needs_the_owner_today(book, inbox):
    from test_checkup_drafts import checkup

    marco, anna, luca = (book.create(n) for n in ("Marco Rossi", "Anna Bianchi", "Luca Verdi"))
    book.set_follow_up(marco["id"], "2026-12-05", "send the check-up")      # overdue
    book.set_follow_up(anna["id"], "2026-12-08", "first call", time="15:00")  # today
    book.set_follow_up(luca["id"], "2026-12-12", "ask about long-term rent")  # later
    book.add_reminder("2026-12-08", "18:00", "pay the internet bill")
    book.add_reminder("2026-12-09", "08:00", "dentist")
    for case, url in ((marco, "https://www.airbnb.com/rooms/1"), (anna, "https://www.airbnb.com/rooms/2")):
        prop = book.add_property(case["id"], city="Rome", kind="apartment", rental_mode="short_term")
        book.add_listing(prop["id"], url, platform="airbnb")
        book.save_checkup_draft(case["id"], url, checkup())
    book.approve_draft(2)  # Anna's check-up: approved, not sent yet

    ReminderClock(book, inbox).tick(at("09:00"))

    [summary] = inbox.messages
    assert "Marco Rossi: send the check-up" in summary and "2026-12-05" in summary
    assert "Anna Bianchi: first call" in summary
    assert "Luca Verdi" not in summary
    assert "18:00" in summary and "pay the internet bill" in summary
    assert "dentist" not in summary
    assert "منتظر تأیید" in summary and "تأیید شده" in summary
    assert "در صف نیست" not in summary
    assert all(line.strip()[0] not in "abcdefghijklmnopqrstuvwxyz0123456789-#"
               for line in summary.lower().splitlines() if line.strip())  # RTL: no line opens in Latin
