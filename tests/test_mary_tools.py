"""Mary's tools, driven by a scripted stand-in for the OpenAI client."""
import json
from types import SimpleNamespace as NS

from brain import Mary


class ScriptedModel:
    """Plays back a fixed list of replies and records what Mary sent it."""

    def __init__(self, *replies):
        self.replies = list(replies)
        self.sent = []
        self.chat = NS(completions=NS(create=self._create))

    def _create(self, model, messages, tools):
        self.sent.append([dict(m) for m in messages])
        return NS(choices=[NS(message=self.replies.pop(0))])


def calls(*pairs):
    return NS(content="", tool_calls=[
        NS(id=f"call{i}", function=NS(name=name, arguments=json.dumps(args)))
        for i, (name, args) in enumerate(pairs)])


def says(text):
    return NS(content=text, tool_calls=None)


def tool_results(model):
    return [m["content"] for m in model.sent[-1] if m["role"] == "tool"]


def test_mary_opens_a_case_file_from_what_the_owner_tells_her(tmp_path):
    model = ScriptedModel(
        calls(("create_case_file", {"name": "Marco Rossi", "city": "Rome", "language": "Italian"})),
        calls(("add_property", {"case_id": 1, "city": "Rome", "kind": "apartment",
                                "rental_mode": "short_term"})),
        says("پرونده‌ی Marco Rossi ساخته شد."))
    mary = Mary(client=model, data_dir=tmp_path)

    reply = mary.chat("web", "Marco from Rome wrote, he has an apartment on Airbnb")

    marco = mary.cases.get(1)
    assert marco["name"] == "Marco Rossi"
    assert marco["properties"][0]["rental_mode"] == "short_term"
    assert reply == "پرونده‌ی Marco Rossi ساخته شد."


def test_a_refused_change_is_reported_back_to_the_model_not_crashed(tmp_path):
    model = ScriptedModel(
        calls(("create_case_file", {"name": "Anna"})),
        calls(("set_stage", {"case_id": 1, "stage": "vip"})),
        says("ok"))
    mary = Mary(client=model, data_dir=tmp_path)

    mary.chat("web", "Anna is a VIP now")

    assert "error" in tool_results(model)[-1].lower()
    assert mary.cases.get(1)["stage"] == "lead"


LISTING = "https://www.airbnb.com/rooms/12345"
PAGE = "# Sunny loft near Trastevere\n" + "Entire rental unit in Rome, 2 guests, 1 bedroom. " * 20


def page_fetch(url):
    return PAGE


def blocked_fetch(url):
    raise RuntimeError("403")


def test_mary_reads_a_listing_and_files_what_she_learned(tmp_path):
    model = ScriptedModel(
        calls(("read_listing", {"url": LISTING})),
        calls(("save_listing_facts", {"url": LISTING, "title": "Sunny loft near Trastevere",
                                      "room_layout": "1 bedroom, 2 guests"})),
        says("ok"))
    mary = Mary(client=model, data_dir=tmp_path, fetch=page_fetch)
    marco = mary.cases.create("Marco")
    prop = mary.cases.add_property(marco["id"], city="Rome", kind="apartment", rental_mode="short_term")
    mary.cases.add_listing(prop["id"], LISTING, platform="airbnb")

    mary.chat("web", f"read Marco's listing {LISTING}")

    page_given_to_model = model.sent[1][-1]["content"]
    assert "Sunny loft near Trastevere" in page_given_to_model
    facts = mary.cases.get(marco["id"])["properties"][0]["listings"][0]["facts"]
    assert facts == {"title": "Sunny loft near Trastevere", "room_layout": "1 bedroom, 2 guests"}


def test_a_blocked_listing_makes_mary_ask_for_the_text(tmp_path):
    model = ScriptedModel(calls(("read_listing", {"url": LISTING})), says("please paste it"))
    mary = Mary(client=model, data_dir=tmp_path, fetch=blocked_fetch)

    mary.chat("web", f"read {LISTING}")

    result = tool_results(model)[-1].lower()
    assert "blocked" in result and "paste" in result


def test_every_tool_mary_offers_the_model_can_actually_run(tmp_path):
    from brain import TOOLS

    mary = Mary(client=object(), data_dir=tmp_path, fetch=page_fetch)
    missing = [t["function"]["name"] for t in TOOLS
               if not callable(getattr(mary, f"tool_{t['function']['name']}", None))]
    assert missing == []


def test_upcoming_follow_ups_are_in_marys_view(tmp_path):
    model = ScriptedModel(says("ok"))
    mary = Mary(client=model, data_dir=tmp_path)
    marco = mary.cases.create("Marco Rossi")
    mary.cases.set_follow_up(marco["id"], "2026-12-10", "send check-up report")

    mary.chat("web", "what's next?")

    system = model.sent[0][0]["content"]
    assert "Marco Rossi" in system and "2026-12-10" in system


def test_mary_searches_the_web_and_sees_the_sources(tmp_path):
    def search(query, limit):
        return [{"title": "EU rules", "url": "https://eur-lex.europa.eu/eli/reg/2024/1028/oj",
                 "description": "Applies from 20 May 2026."}]

    model = ScriptedModel(calls(("search_web", {"query": "EU short-term rental rules 2026"})), says("ok"))
    mary = Mary(client=model, data_dir=tmp_path, fetch=page_fetch, search=search)

    mary.chat("web", "what are the 2026 rules?")

    assert "https://eur-lex.europa.eu/eli/reg/2024/1028/oj" in tool_results(model)[-1]


def test_a_failed_search_tells_mary_not_to_write_rules_from_memory(tmp_path):
    def search(query, limit):
        raise RuntimeError("rate limited")

    model = ScriptedModel(calls(("search_web", {"query": "rules"})), says("ok"))
    mary = Mary(client=model, data_dir=tmp_path, fetch=page_fetch, search=search)

    mary.chat("web", "rules?")

    result = tool_results(model)[-1].lower()
    assert "failed" in result and "memory" in result


def test_mary_measures_a_walk_herself(tmp_path):
    def map_get(url, params):
        if "nominatim" in url:
            return [{"lat": "41.889", "lon": "12.470"}]
        return {"code": "Ok", "routes": [{"distance": 900.0, "duration": 700.0}]}

    model = ScriptedModel(calls(("measure_walk", {"from_place": "Trastevere, Rome",
                                                  "to_place": "Colosseum, Rome",
                                                  "platform": "airbnb"})), says("ok"))
    mary = Mary(client=model, data_dir=tmp_path, fetch=page_fetch, map_get=map_get)

    mary.chat("web", "how far is the Colosseum?")

    result = tool_results(model)[-1]
    assert "about 15 min" in result and "approximate" in result


def _mary_with_marcos_listing(tmp_path, model, site_url):
    mary = Mary(client=model, data_dir=tmp_path, fetch=page_fetch, site_url=site_url)
    marco = mary.cases.create("Marco")
    prop = mary.cases.add_property(marco["id"], city="Rome", kind="apartment", rental_mode="short_term")
    mary.cases.add_listing(prop["id"], LISTING, platform="airbnb")
    return mary


def _checkup(invitation):
    line = {"level": "partly_ready", "text": "x"}
    return {"language": "English", "listing_name": "Sunny loft",
            "status": {k: line for k in ("ai_search", "rules_and_fees", "guest_complaints", "overall")},
            "whats_working": ["a", "b"], "quick_wins": ["1", "2", "3"],
            "full_review": "A full review also looks at prices.", "open_questions": [],
            "invitation": invitation}


def test_the_invitation_must_carry_the_consultation_link_when_it_is_set(tmp_path):
    no_link = calls(("save_checkup_draft", {"case_id": 1, "listing_url": LISTING,
                                            "checkup": _checkup("Book a free call.")}))
    with_link = calls(("save_checkup_draft", {"case_id": 1, "listing_url": LISTING, "checkup": _checkup(
        "Your first 30-minute call is free: https://xenia.example/consultation")}))
    model = ScriptedModel(no_link, with_link, says("ok"))
    mary = _mary_with_marcos_listing(tmp_path, model, site_url="https://xenia.example/")

    mary.chat("web", "write Marco's check-up")

    first, second = tool_results(model)
    assert "error" in first and "https://xenia.example/consultation" in first
    assert "error" not in second
    assert [d["status"] for d in mary.cases.get(1)["drafts"]] == ["waiting"]
    assert "https://xenia.example/consultation" in model.sent[0][0]["content"]


def test_without_a_site_address_the_owner_note_says_so(tmp_path):
    model = ScriptedModel(calls(("save_checkup_draft", {
        "case_id": 1, "listing_url": LISTING, "checkup": _checkup("Just reply to this email."),
        "owner_note": "Sources: eur-lex"})), says("ok"))
    mary = _mary_with_marcos_listing(tmp_path, model, site_url="")

    mary.chat("web", "write Marco's check-up")

    [draft] = mary.cases.get(1)["drafts"]
    assert draft["owner_note"].startswith("Sources: eur-lex")
    assert "XENIA_SITE_URL" in draft["owner_note"]


def ai_answers(**quotes):
    def ask(prompt):
        return json.dumps({"answers": [{"key": k, "answer": "yes", "quote": q} for k, q in quotes.items()]})
    return ask


def test_mary_tests_a_listing_for_ai_and_files_the_score(tmp_path):
    model = ScriptedModel(calls(("test_listing_for_ai", {"url": LISTING})),
                          calls(("test_listing_for_ai", {"url": LISTING})), says("ok"))
    mary = _mary_with_marcos_listing(tmp_path, model, site_url="")
    mary.ai_test.ask = ai_answers(beds="Entire rental unit in Rome, 2 guests, 1 bedroom")

    mary.chat("web", "test Marco's listing for AI, twice")

    first, second = map(json.loads, tool_results(model))
    assert (first["score"], first["total"], first["previous_score"]) == (1, 10, None)
    assert second["previous_score"] == 1
    assert any("parking" in q for q in first["unanswered_questions"])
    tests = mary.cases.get(1)["properties"][0]["listings"][0]["ai_tests"]
    assert [t["score"] for t in tests] == [1, 1]


def test_a_blocked_listing_can_be_tested_from_pasted_text(tmp_path):
    pasted = "Cosy flat. " * 30 + "Free parking in the street in front of the house."
    model = ScriptedModel(calls(("test_listing_for_ai", {"url": LISTING})),
                          calls(("test_listing_for_ai", {"url": LISTING, "pasted_text": pasted})), says("ok"))
    mary = Mary(client=model, data_dir=tmp_path, fetch=blocked_fetch, site_url="",
                ai_ask=ai_answers(parking="Free parking in the street in front of the house."))
    marco = mary.cases.create("Marco")
    prop = mary.cases.add_property(marco["id"], city="Rome", kind="apartment", rental_mode="short_term")
    mary.cases.add_listing(prop["id"], LISTING, platform="airbnb")

    mary.chat("web", "test it")

    blocked, from_paste = tool_results(model)
    assert "paste" in blocked.lower()
    assert json.loads(from_paste)["score"] == 1


def test_the_ai_test_tells_mary_which_answers_the_host_did_not_write(tmp_path):
    pasted = "Cosy flat. Self check-in with a lockbox. Guests say: the street is loud at night."
    model = ScriptedModel(calls(("test_listing_for_ai", {"url": LISTING, "pasted_text": pasted})), says("ok"))

    def ask(prompt):
        return json.dumps({"answers": [
            {"key": "check_in", "answer": "lockbox", "quote": "Self check-in with a lockbox", "source": "host"},
            {"key": "quiet", "answer": "loud", "quote": "the street is loud at night", "source": "guests"}]})

    mary = _mary_with_marcos_listing(tmp_path, model, site_url="")
    mary.ai_test.ask = ask

    mary.chat("web", "test it")

    [result] = map(json.loads, tool_results(model))
    assert "(source: host)" in result["answered"][0] and "(source: guests)" in result["answered"][1]
    assert result["host_should_write_it"] == ["Is the area quiet or lively at night?"]
