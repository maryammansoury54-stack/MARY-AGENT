"""Check-up Drafts kept in the Case File, waiting for the Owner's Approval."""
from datetime import date

import pytest

from casefiles import CaseBook

URL = "https://www.airbnb.com/rooms/12345"


def checkup(**changes):
    draft = {
        "language": "Italian",
        "listing_name": "Sunny loft near Trastevere",
        "status": {
            "ai_search": {"level": "partly_ready", "text": "Il titolo è chiaro, mancano le distanze."},
            "rules_and_fees": {"level": "ready", "text": "Il numero di registrazione è visibile."},
            "guest_complaints": {"level": "not_ready", "text": "Il rumore torna spesso nelle recensioni."},
            "overall": {"level": "partly_ready", "text": "Una buona base, tre cose da sistemare."},
        },
        "whats_working": ["Recensioni ottime sulla posizione", "Foto luminose"],
        "quick_wins": ["Aggiungi le distanze", "Nomina il rumore e i tappi", "Completa i servizi"],
        "full_review": "Una revisione completa guarda prezzi base, sconti e calendario.",
        "open_questions": ["Le camere sono separate?"],
        "invitation": "Prenoti la sua chiamata gratuita di 30 minuti.",
    }
    draft.update(changes)
    return draft


@pytest.fixture
def book(tmp_path):
    book = CaseBook(tmp_path / "cases.db", today=lambda: date(2026, 12, 6))
    marco = book.create("Marco")
    prop = book.add_property(marco["id"], city="Rome", kind="apartment", rental_mode="short_term")
    book.add_listing(prop["id"], URL, platform="airbnb")
    return book


def test_a_checkup_draft_waits_in_the_case_file_for_approval(book):
    book.save_checkup_draft(1, URL, checkup(), owner_note="Sources: eur-lex.europa.eu")

    [draft] = book.get(1)["drafts"]
    assert draft["status"] == "waiting"
    assert draft["listing_url"] == URL
    assert draft["day"] == "2026-12-06"
    assert draft["checkup"]["quick_wins"][0] == "Aggiungi le distanze"
    assert draft["owner_note"] == "Sources: eur-lex.europa.eu"
    assert "check-up draft written" in [h["text"] for h in book.get(1)["history"]]


def _status_without(line):
    status = dict(checkup()["status"])
    del status[line]
    return status


@pytest.mark.parametrize("bad", [
    {"quick_wins": ["one", "two"]},
    {"quick_wins": ["one", "two", "three", "four"]},
    {"whats_working": ["only one"]},
    {"whats_working": ["a", "b", "c", "d"]},
    {"status": _status_without("overall")},
    {"status": {**checkup()["status"], "overall": {"level": "great", "text": "x"}}},
    {"invitation": "  "},
    {"language": ""},
    {"price_advice": "raise it"},
    {"full_review": "Send your Airbnb password to us"},
])
def test_a_checkup_draft_must_follow_the_checkup_format(book, bad):
    with pytest.raises(ValueError):
        book.save_checkup_draft(1, URL, checkup(**bad))

    assert book.get(1)["drafts"] == []


def test_a_checkup_draft_belongs_to_a_listing_of_that_property_holder(book):
    anna = book.create("Anna")

    with pytest.raises(ValueError):
        book.save_checkup_draft(anna["id"], URL, checkup())
    with pytest.raises(ValueError):
        book.save_checkup_draft(1, "https://www.airbnb.com/rooms/999", checkup())


def test_a_new_draft_for_the_same_listing_replaces_the_waiting_one(book):
    book.save_checkup_draft(1, URL, checkup(listing_name="First try"))

    book.save_checkup_draft(1, URL, checkup(listing_name="Second try"))

    drafts = book.get(1)["drafts"]
    assert [(d["checkup"]["listing_name"], d["status"]) for d in drafts] == [
        ("First try", "replaced"), ("Second try", "waiting")]


def test_an_approved_draft_marked_sent_records_the_free_checkup(book):
    book.save_checkup_draft(1, URL, checkup())
    [draft] = book.get(1)["drafts"]

    book.approve_draft(draft["id"])
    assert book.get(1)["drafts"][0]["status"] == "approved"
    assert book.get(1)["services"] == []

    book.mark_draft_sent(draft["id"])
    case = book.get(1)
    assert case["drafts"][0]["status"] == "sent"
    assert [s["service"] for s in case["services"]] == ["free_checkup"]
    assert {"check-up approved", "check-up sent"} <= {h["text"] for h in case["history"]}


def test_a_draft_cannot_be_sent_before_approval_or_discarded_after_sending(book):
    book.save_checkup_draft(1, URL, checkup())
    draft_id = book.get(1)["drafts"][0]["id"]

    with pytest.raises(ValueError, match="approved"):
        book.mark_draft_sent(draft_id)
    book.approve_draft(draft_id)
    book.mark_draft_sent(draft_id)
    with pytest.raises(ValueError, match="sent"):
        book.discard_draft(draft_id)
    with pytest.raises(ValueError, match="no draft"):
        book.approve_draft(999)


@pytest.mark.parametrize("approve_first", [False, True])
def test_a_waiting_or_approved_draft_can_be_discarded(book, approve_first):
    book.save_checkup_draft(1, URL, checkup())
    draft_id = book.get(1)["drafts"][0]["id"]
    if approve_first:
        book.approve_draft(draft_id)

    book.discard_draft(draft_id)

    case = book.get(1)
    assert case["drafts"][0]["status"] == "discarded"
    assert case["services"] == []
    assert "check-up discarded" in [h["text"] for h in case["history"]]


def test_a_draft_may_carry_its_headings_in_the_hosts_language(book):
    headings = {k: f"H {k}" for k in ("title", "ai_search", "rules_and_fees", "guest_complaints",
                                     "overall", "ready", "partly_ready", "not_ready", "whats_working",
                                     "quick_wins", "full_review", "open_questions")}
    book.save_checkup_draft(1, URL, checkup(headings=headings))
    assert book.get(1)["drafts"][0]["checkup"]["headings"]["title"] == "H title"

    del headings["title"]
    with pytest.raises(ValueError, match="headings"):
        book.save_checkup_draft(1, URL, checkup(headings=headings))
