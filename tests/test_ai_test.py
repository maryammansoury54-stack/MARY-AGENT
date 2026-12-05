"""The AI readiness test: can an AI answer common guest questions from the listing alone?"""
import json

import pytest

from ai_test import QUESTIONS, AiReadinessTest

LISTING = """Sunny loft near Trastevere.
Ideal for couples and remote workers. Fast Wi-Fi (100 Mbps) and a desk by the window.
Self check-in with a keypad from 15:00. Third floor, no lift.
One queen bed in the bedroom and a sofa bed in the living room."""


def answering(replies):
    """A stand-in AI that answers the given question keys with the given quotes."""
    asked = []

    def ask(prompt):
        asked.append(prompt)
        return json.dumps({"answers": [
            {"key": k, "answer": "yes", "quote": q} for k, q in replies.items()]})

    ask.asked = asked
    return ask


def test_the_ten_fixed_guest_questions_are_all_asked():
    ask = answering({})
    AiReadinessTest(ask).run(LISTING)

    assert len(QUESTIONS) == 10
    assert all(question in ask.asked[0] for _, question in QUESTIONS)
    assert LISTING in ask.asked[0]


def test_answers_backed_by_the_listing_count_and_the_rest_are_missing():
    result = AiReadinessTest(answering({
        "ideal_for": "Ideal for couples and remote workers",
        "wifi_workspace": "Fast Wi-Fi (100 Mbps) and a desk by the window",
        "check_in": "Self check-in with a keypad from 15:00",
        "access": "Third floor, no lift",
    })).run(LISTING)

    assert (result["score"], result["total"]) == (4, 10)
    assert [a["key"] for a in result["answered"]] == ["ideal_for", "wifi_workspace", "check_in", "access"]
    assert "parking" in result["missing"] and "transport" in result["missing"]
    assert len(result["missing"]) == 6


def test_an_answer_whose_quote_is_not_in_the_listing_does_not_count():
    result = AiReadinessTest(answering({
        "parking": "Free private parking in the courtyard",     # invented
        "beds": "one queen bed in the bedroom",                  # real, different case
        "kids": "",                                              # no quote at all
    })).run(LISTING)

    assert result["score"] == 1
    assert [a["key"] for a in result["answered"]] == ["beds"]
    assert {"parking", "kids"} <= set(result["missing"])


def test_a_reply_wrapped_in_a_code_fence_is_still_read():
    def ask(prompt):
        return '```json\n{"answers": [{"key": "access", "answer": "no lift", "quote": "no lift"}]}\n```'

    assert AiReadinessTest(ask).run(LISTING)["score"] == 1


def test_an_unreadable_reply_gives_a_clear_error():
    with pytest.raises(ValueError, match="AI test"):
        AiReadinessTest(lambda prompt: "Sorry, I can't help with that.").run(LISTING)


def test_each_counted_answer_says_where_it_came_from_and_which_the_host_should_write():
    def ask(prompt):
        return json.dumps({"answers": [
            {"key": "check_in", "answer": "keypad", "quote": "Self check-in with a keypad", "source": "host"},
            {"key": "quiet", "answer": "lively", "quote": "Sunny loft near Trastevere", "source": "guests"},
            {"key": "sights", "answer": "5 min", "quote": "near Trastevere", "source": "platform"},
            {"key": "beds", "answer": "queen", "quote": "One queen bed", "source": "someone"},
        ]})

    result = AiReadinessTest(ask).run(LISTING)

    assert result["score"] == 4
    assert [a["source"] for a in result["answered"]] == ["unknown", "platform", "host", "guests"]  # question order
    assert result["host_should_write"] == ["beds", "sights", "quiet"]
