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
