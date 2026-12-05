from datetime import date

import pytest

from casefiles import CaseBook


@pytest.fixture
def book(tmp_path):
    return CaseBook(tmp_path / "cases.db")


def test_a_new_case_file_is_a_lead_and_survives_a_restart(tmp_path):
    book = CaseBook(tmp_path / "cases.db")
    case = book.create("Marco Rossi", city="Rome", country="Italy", language="Italian",
                       email="marco@example.com")

    reopened = CaseBook(tmp_path / "cases.db").get(case["id"])

    assert reopened["name"] == "Marco Rossi"
    assert reopened["city"] == "Rome"
    assert reopened["language"] == "Italian"
    assert reopened["email"] == "marco@example.com"
    assert reopened["stage"] == "lead"
    assert reopened["history"][0]["text"] == "opened"


def test_a_lead_who_signs_up_becomes_a_client_and_the_history_says_so(book):
    case = book.create("Marco Rossi")

    book.set_stage(case["id"], "client")

    marco = book.get(case["id"])
    assert marco["stage"] == "client"
    assert any("client" in h["text"] for h in marco["history"])


def test_an_unknown_stage_is_refused(book):
    case = book.create("Marco Rossi")

    with pytest.raises(ValueError):
        book.set_stage(case["id"], "vip")
    assert book.get(case["id"])["stage"] == "lead"


def test_case_files_are_listed_by_nearest_follow_up_with_undated_ones_last(book):
    anna = book.create("Anna")
    marco = book.create("Marco")
    sofia = book.create("Sofia")
    book.set_follow_up(marco["id"], "2026-12-10", "send check-up report")
    book.set_follow_up(sofia["id"], "2026-12-05", "call about long-term rent")

    names = [c["name"] for c in book.list()]

    assert names == ["Sofia", "Marco", "Anna"]
    assert book.get(marco["id"])["follow_up_action"] == "send check-up report"


def test_a_property_holder_without_listings_still_has_properties(book):
    anna = book.create("Anna")

    book.add_property(anna["id"], city="Milan", kind="apartment", rental_mode="long_term")

    [flat] = book.get(anna["id"])["properties"]
    assert flat["city"] == "Milan"
    assert flat["rental_mode"] == "long_term"
    assert flat["listings"] == []


def test_a_hosts_property_carries_its_listings(book):
    marco = book.create("Marco")
    prop = book.add_property(marco["id"], city="Rome", kind="apartment", rental_mode="short_term")

    book.add_listing(prop["id"], "https://www.airbnb.com/rooms/123", platform="airbnb")

    [flat] = book.get(marco["id"])["properties"]
    assert flat["listings"] == [{"url": "https://www.airbnb.com/rooms/123", "platform": "airbnb",
                                 "facts": None, "read_on": None, "ai_tests": []}]


def test_unknown_rental_modes_and_platforms_are_refused(book):
    marco = book.create("Marco")
    with pytest.raises(ValueError):
        book.add_property(marco["id"], city="Rome", kind="villa", rental_mode="sometimes")
    prop = book.add_property(marco["id"], city="Rome", kind="villa", rental_mode="undecided")
    with pytest.raises(ValueError):
        book.add_listing(prop["id"], "https://example.com/x", platform="craigslist")


def test_services_are_recorded_and_other_needs_a_note(book):
    anna = book.create("Anna")

    book.add_service(anna["id"], "rental_consulting")
    book.add_service(anna["id"], "other", note="tax questions for a second home")
    with pytest.raises(ValueError):
        book.add_service(anna["id"], "other")
    with pytest.raises(ValueError):
        book.add_service(anna["id"], "seo_package")

    services = book.get(anna["id"])["services"]
    assert [s["service"] for s in services] == ["rental_consulting", "other"]
    assert services[1]["note"] == "tax questions for a second home"


def test_search_finds_case_files_by_name_city_or_email(book):
    book.create("Marco Rossi", city="Rome", email="marco@example.com")
    book.create("Anna Bianchi", city="Milan")

    assert [c["name"] for c in book.search("rossi")] == ["Marco Rossi"]
    assert [c["name"] for c in book.search("milan")] == ["Anna Bianchi"]
    assert [c["name"] for c in book.search("MARCO@")] == ["Marco Rossi"]
    assert book.search("paris") == []


def test_profile_edits_and_notes_are_kept(tmp_path):
    book = CaseBook(tmp_path / "cases.db", today=lambda: date(2026, 12, 3))
    marco = book.create("Marco")

    book.update(marco["id"], whatsapp="+39 333 000 0000", language="Italian")
    book.note(marco["id"], "check-up sent")
    with pytest.raises(ValueError):
        book.update(marco["id"], password="secret")

    case = book.get(marco["id"])
    assert case["whatsapp"] == "+39 333 000 0000"
    assert case["language"] == "Italian"
    assert {"day": "2026-12-03", "text": "check-up sent"} in case["history"]


@pytest.mark.parametrize("secret", [
    "card 4111 1111 1111 1111 for the deposit",
    "Airbnb password: hunter2",
    "رمز حسابش 12345 است",
    "IBAN IT60 X054 2811 1010 0000 0123 456",
    "pay to IT60X0542811101000000123456 please",
])
def test_secrets_never_get_into_a_case_file(book, secret):
    marco = book.create("Marco")

    with pytest.raises(ValueError):
        book.note(marco["id"], secret)
    with pytest.raises(ValueError):
        book.set_follow_up(marco["id"], "2026-12-10", secret)

    assert all(secret not in h["text"] for h in book.get(marco["id"])["history"])


def test_a_follow_up_needs_an_action_and_can_be_cleared(book):
    marco = book.create("Marco")
    with pytest.raises(ValueError):
        book.set_follow_up(marco["id"], "2026-12-10", "  ")

    book.set_follow_up(marco["id"], "2026-12-10", "send check-up")
    book.clear_follow_up(marco["id"])

    case = book.get(marco["id"])
    assert case["follow_up_date"] is None and case["follow_up_action"] is None
    texts = [h["text"] for h in case["history"]]
    assert "follow-up -> 2026-12-10: send check-up" in texts
    assert "follow-up cleared" in texts


def test_profile_edits_are_in_the_history(book):
    marco = book.create("Marco")

    book.update(marco["id"], name="Marco Rossi", email="marco@example.com")

    assert "edited: name, email" in [h["text"] for h in book.get(marco["id"])["history"]]
    with pytest.raises(ValueError):
        book.update(marco["id"], name="  ")


def test_search_finds_a_property_holder_by_whatsapp_number(book):
    book.create("Marco", whatsapp="+39 333 123 4567")
    book.create("Anna", whatsapp="+39 347 000 1111")

    assert [c["name"] for c in book.search("3331234567")] == ["Marco"]
    assert [c["name"] for c in book.search("333 123")] == ["Marco"]


def test_an_edit_is_all_or_nothing(book):
    marco = book.create("Marco")

    with pytest.raises(ValueError):
        book.edit(marco["id"], {"email": "m@example.com", "stage": "dropped_lead",
                                "follow_up_date": "2026-12-10", "follow_up_action": "call"})

    case = book.get(marco["id"])
    assert case["email"] is None and case["stage"] == "lead" and case["follow_up_date"] is None


def test_an_edit_can_change_profile_stage_and_follow_up_together(book):
    marco = book.create("Marco")
    book.set_follow_up(marco["id"], "2026-12-10", "send check-up")

    book.edit(marco["id"], {"name": "Marco Rossi", "stage": "client", "follow_up_action": "first call"})
    case = book.get(marco["id"])
    assert (case["name"], case["stage"]) == ("Marco Rossi", "client")
    assert (case["follow_up_date"], case["follow_up_action"]) == ("2026-12-10", "first call")

    book.edit(marco["id"], {"follow_up_date": None})
    assert book.get(marco["id"])["follow_up_date"] is None
    with pytest.raises(ValueError):
        book.edit(marco["id"], {"follow_up_action": "call"})  # no date to attach it to


def _marco_with_listing(book, url="https://www.airbnb.com/rooms/12345"):
    marco = book.create("Marco")
    prop = book.add_property(marco["id"], city="Rome", kind="apartment", rental_mode="short_term")
    book.add_listing(prop["id"], url, platform="airbnb")
    return marco


def test_what_mary_read_on_a_listing_is_kept_with_the_date(tmp_path):
    book = CaseBook(tmp_path / "cases.db", today=lambda: date(2026, 12, 6))
    marco = _marco_with_listing(book)

    book.save_listing_facts("https://www.airbnb.com/rooms/12345", {
        "title": "Sunny loft near Trastevere", "photo_count": 14, "rating": 4.71,
        "review_count": 38, "amenities": ["wifi", "kitchen"], "registration_number": None})

    [listing] = book.get(marco["id"])["properties"][0]["listings"]
    assert listing["facts"]["title"] == "Sunny loft near Trastevere"
    assert listing["facts"]["photo_count"] == 14
    assert listing["read_on"] == "2026-12-06"


def test_reading_a_listing_again_replaces_the_old_facts(book):
    marco = _marco_with_listing(book)
    book.save_listing_facts("https://www.airbnb.com/rooms/12345", {"title": "Old", "photo_count": 9})

    book.save_listing_facts("https://www.airbnb.com/rooms/12345", {"title": "New"})

    facts = book.get(marco["id"])["properties"][0]["listings"][0]["facts"]
    assert facts == {"title": "New"}


def test_listing_facts_need_a_known_listing_known_fields_and_no_secrets(book):
    _marco_with_listing(book)
    url = "https://www.airbnb.com/rooms/12345"

    with pytest.raises(ValueError):
        book.save_listing_facts("https://www.airbnb.com/rooms/999", {"title": "x"})
    with pytest.raises(ValueError):
        book.save_listing_facts(url, {"host_password": "x"})
    with pytest.raises(ValueError):
        book.save_listing_facts(url, {"title": "Loft, door code password 1234"})


@pytest.mark.parametrize("registration", ["IT058091C2AEJBZRF9", "IT058091C2ABCDEF12", "ES-HUTB-012345"])
def test_a_listing_registration_number_is_not_mistaken_for_a_bank_account(book, registration):
    _marco_with_listing(book)

    book.save_listing_facts("https://www.airbnb.com/rooms/12345", {"registration_number": registration})


def test_a_dropped_lead_loses_its_follow_up_and_cannot_get_a_new_one(book):
    case = book.create("Marco")
    book.set_follow_up(case["id"], "2026-12-10", "send check-up report")

    book.set_stage(case["id"], "dropped_lead")

    assert book.get(case["id"])["follow_up_date"] is None
    with pytest.raises(ValueError):
        book.set_follow_up(case["id"], "2026-12-20", "try again")


def test_every_ai_test_of_a_listing_is_kept_so_before_and_after_show(tmp_path):
    clock = [date(2026, 12, 6)]
    book = CaseBook(tmp_path / "cases.db", today=lambda: clock[0])
    marco = _marco_with_listing(book)
    url = "https://www.airbnb.com/rooms/12345"

    book.save_ai_test(url, {"score": 4, "total": 10, "answered": [], "missing": ["parking"]})
    clock[0] = date(2026, 12, 20)
    book.save_ai_test(url, {"score": 9, "total": 10, "answered": [], "missing": []})

    [listing] = book.get(marco["id"])["properties"][0]["listings"]
    assert [(t["day"], t["score"]) for t in listing["ai_tests"]] == [("2026-12-06", 4), ("2026-12-20", 9)]
    assert listing["ai_tests"][0]["missing"] == ["parking"]
    with pytest.raises(ValueError):
        book.save_ai_test("https://www.airbnb.com/rooms/999", {"score": 1, "total": 10})
