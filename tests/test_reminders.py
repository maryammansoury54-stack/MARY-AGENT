"""Reminders in the Case Book: free ones, and Follow-ups with a time (see docs/GLOSSARY.md)."""
import pytest

from casefiles import CaseBook


@pytest.fixture
def book(tmp_path):
    return CaseBook(tmp_path / "cases.db")


def test_a_free_reminder_is_kept_and_listed_after_a_restart(tmp_path):
    CaseBook(tmp_path / "cases.db").add_reminder("2026-12-08", "08:00", "pay the internet bill")

    upcoming = CaseBook(tmp_path / "cases.db").upcoming_reminders()

    assert [(r["kind"], r["day"], r["time"], r["text"]) for r in upcoming] == [
        ("free", "2026-12-08", "08:00", "pay the internet bill")]


@pytest.mark.parametrize("day, time, text, reason", [
    ("2026-13-01", "08:00", "pay the bill", "date"),
    ("2026-12-08", "25:00", "pay the bill", "time"),
    ("2026-12-08", "8am", "pay the bill", "time"),
    ("2026-12-08", "08:00", "  ", "text"),
    ("2026-12-08", "08:00", "bank password is hunter2", "password"),
])
def test_a_reminder_needs_a_real_day_a_real_time_and_no_secrets(book, day, time, text, reason):
    with pytest.raises(ValueError, match=reason):
        book.add_reminder(day, time, text)

    assert book.upcoming_reminders() == []


def test_a_follow_up_with_a_time_is_a_reminder_and_one_without_is_not(book):
    marco = book.create("Marco Rossi")
    anna = book.create("Anna Bianchi")
    book.set_follow_up(marco["id"], "2026-12-10", "email the check-up", time="10:00")
    book.set_follow_up(anna["id"], "2026-12-09", "call")
    book.add_reminder("2026-12-10", "08:00", "pay the internet bill")

    upcoming = book.upcoming_reminders()

    assert [(r["kind"], r["day"], r["time"], r["text"]) for r in upcoming] == [
        ("free", "2026-12-10", "08:00", "pay the internet bill"),
        ("follow_up", "2026-12-10", "10:00", "Marco Rossi: email the check-up")]
    assert upcoming[1]["case_id"] == marco["id"]
    assert book.get(marco["id"])["follow_up_time"] == "10:00"


def test_a_follow_up_time_needs_a_date_and_goes_when_the_follow_up_is_cleared(book):
    marco = book.create("Marco Rossi")
    with pytest.raises(ValueError, match="date"):
        book.edit(marco["id"], {"follow_up_time": "10:00"})
    with pytest.raises(ValueError, match="time"):
        book.set_follow_up(marco["id"], "2026-12-10", "call", time="10")

    book.set_follow_up(marco["id"], "2026-12-10", "call", time="10:00")
    book.clear_follow_up(marco["id"])

    assert book.get(marco["id"])["follow_up_time"] is None
    assert book.upcoming_reminders() == []


def test_a_cancelled_reminder_is_gone_but_a_follow_up_keeps_its_day_without_the_time(book):
    bill = book.add_reminder("2026-12-08", "08:00", "pay the internet bill")
    marco = book.create("Marco Rossi")
    book.set_follow_up(marco["id"], "2026-12-10", "call", time="10:00")

    book.cancel_reminder(bill["id"])
    book.edit(marco["id"], {"follow_up_time": None})

    assert book.upcoming_reminders() == []
    assert book.get(marco["id"])["follow_up_date"] == "2026-12-10"
    with pytest.raises(ValueError, match="no reminder"):
        book.cancel_reminder(bill["id"])
