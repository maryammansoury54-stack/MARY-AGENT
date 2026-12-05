"""The Case Files panel of the web chat talks to these endpoints."""
import pytest

from brain import Mary
from web import create_app


@pytest.fixture
def mary(tmp_path):
    return Mary(client=object(), data_dir=tmp_path)  # these tests never call the model


@pytest.fixture
def web(mary):
    return create_app(mary).test_client()


def test_the_panel_lists_and_searches_case_files(mary, web):
    mary.cases.create("Marco Rossi", city="Rome")
    anna = mary.cases.create("Anna Bianchi", city="Milan")
    mary.cases.set_follow_up(anna["id"], "2026-12-05", "call")

    assert [c["name"] for c in web.get("/api/cases").json] == ["Anna Bianchi", "Marco Rossi"]
    assert [c["name"] for c in web.get("/api/cases?q=rome").json] == ["Marco Rossi"]


def test_the_owner_can_correct_a_case_file_by_hand(mary, web):
    marco = mary.cases.create("Marco")

    r = web.patch(f"/api/cases/{marco['id']}", json={
        "email": "marco@example.com", "stage": "client",
        "follow_up_date": "2026-12-12", "follow_up_action": "first call"})

    assert r.status_code == 200
    case = web.get(f"/api/cases/{marco['id']}").json
    assert case["email"] == "marco@example.com"
    assert case["stage"] == "client"
    assert case["follow_up_date"] == "2026-12-12"


def test_a_bad_correction_is_refused_with_a_reason(mary, web):
    marco = mary.cases.create("Marco")

    r = web.patch(f"/api/cases/{marco['id']}", json={"stage": "vip"})

    assert r.status_code == 400
    assert "stage" in r.json["error"]
    assert web.get("/api/cases/999").status_code == 404


def test_a_refused_edit_from_the_panel_changes_nothing(mary, web):
    marco = mary.cases.create("Marco")

    r = web.patch(f"/api/cases/{marco['id']}", json={
        "email": "m@example.com", "stage": "dropped_lead", "follow_up_date": "2026-12-10",
        "follow_up_action": "call"})

    assert r.status_code == 400
    case = web.get(f"/api/cases/{marco['id']}").json
    assert case["email"] is None and case["stage"] == "lead"


def test_the_panel_can_clear_a_follow_up(mary, web):
    marco = mary.cases.create("Marco")
    mary.cases.set_follow_up(marco["id"], "2026-12-10", "send check-up")

    r = web.patch(f"/api/cases/{marco['id']}", json={"follow_up_date": ""})

    assert r.status_code == 200
    assert web.get(f"/api/cases/{marco['id']}").json["follow_up_date"] is None


def test_a_waiting_checkup_draft_shows_in_the_case_file(mary, web):
    from test_checkup_drafts import URL, checkup

    marco = mary.cases.create("Marco")
    prop = mary.cases.add_property(marco["id"], city="Rome", kind="apartment", rental_mode="short_term")
    mary.cases.add_listing(prop["id"], URL, platform="airbnb")
    mary.cases.save_checkup_draft(marco["id"], URL, checkup(), owner_note="Sources: eur-lex")

    [draft] = web.get(f"/api/cases/{marco['id']}").json["drafts"]
    assert draft["status"] == "waiting"
    assert draft["checkup"]["listing_name"] == "Sunny loft near Trastevere"
    assert draft["owner_note"] == "Sources: eur-lex"


def test_the_ai_test_scores_show_under_the_listing(mary, web):
    from test_checkup_drafts import URL

    marco = mary.cases.create("Marco")
    prop = mary.cases.add_property(marco["id"], city="Rome", kind="apartment", rental_mode="short_term")
    mary.cases.add_listing(prop["id"], URL, platform="airbnb")
    mary.cases.save_ai_test(URL, {"score": 4, "total": 10, "answered": [], "missing": []})
    mary.cases.save_ai_test(URL, {"score": 9, "total": 10, "answered": [], "missing": []})

    listing = web.get(f"/api/cases/{marco['id']}").json["properties"][0]["listings"][0]
    assert [t["score"] for t in listing["ai_tests"]] == [4, 9]
