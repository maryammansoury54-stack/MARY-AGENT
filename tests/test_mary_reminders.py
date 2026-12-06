"""Mary sets, shows and cancels Reminders from the chat (scripted model, no OpenAI)."""
import json

from brain import Mary
from test_mary_tools import ScriptedModel, calls, says, tool_results


def test_mary_sets_a_free_reminder_and_a_follow_up_with_a_time(tmp_path):
    model = ScriptedModel(
        calls(("create_case_file", {"name": "Marco Rossi"}),
              ("set_reminder", {"date": "2026-12-08", "time": "08:00", "text": "pay the internet bill"}),
              ("set_follow_up", {"case_id": 1, "date": "2026-12-10", "action": "call", "time": "10:00"})),
        says("باشه."))
    mary = Mary(client=model, data_dir=tmp_path)

    mary.chat("web", "remind me tomorrow at 8 to pay the bill, and to call Marco on Thursday at 10")

    assert [(r["kind"], r["time"], r["text"]) for r in mary.cases.upcoming_reminders()] == [
        ("free", "08:00", "pay the internet bill"), ("follow_up", "10:00", "Marco Rossi: call")]


def test_mary_shows_the_reminders_and_cancels_the_one_the_owner_names(tmp_path):
    model = ScriptedModel(
        calls(("list_reminders", {})),
        calls(("cancel_reminder", {"reminder_id": 1}), ("cancel_reminder", {"case_id": 1})),
        calls(("cancel_reminder", {"reminder_id": 99})),
        says("لغو شد."))
    mary = Mary(client=model, data_dir=tmp_path)
    mary.cases.add_reminder("2026-12-08", "08:00", "pay the internet bill")
    marco = mary.cases.create("Marco Rossi")
    mary.cases.set_follow_up(marco["id"], "2026-12-10", "call", time="10:00")

    mary.chat("web", "cancel both reminders")

    listed = json.loads([m["content"] for m in model.sent[1] if m["role"] == "tool"][0])
    assert [r["text"] for r in listed] == ["pay the internet bill", "Marco Rossi: call"]
    assert mary.cases.upcoming_reminders() == []
    assert mary.cases.get(marco["id"])["follow_up_date"] == "2026-12-10"
    assert "error" in tool_results(model)[-1].lower()
