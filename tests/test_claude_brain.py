"""Mary thinking with Claude (Phase B), driven by a scripted stand-in for the Anthropic client."""
from types import SimpleNamespace as NS

from brain import ClaudeBrain, Mary


class ScriptedClaude:
    """Plays back fixed Claude replies and records each request Mary made."""

    def __init__(self, *replies):
        self.replies = list(replies)
        self.requests = []
        self.messages = NS(create=self._create)

    def _create(self, **request):
        self.requests.append({**request, "messages": list(request["messages"])})  # as it was then
        return self.replies.pop(0)


def uses(*calls):
    return NS(stop_reason="tool_use", content=[
        NS(type="tool_use", id=f"toolu_{i}", name=name, input=args) for i, (name, args) in enumerate(calls)])


def answers(text):
    return NS(stop_reason="end_turn", content=[NS(type="text", text=text)])


def test_mary_uses_her_tools_through_claude_and_answers(tmp_path):
    claude = ScriptedClaude(
        uses(("create_case_file", {"name": "Marco Rossi", "city": "Rome"})),
        answers("پرونده‌ی Marco Rossi ساخته شد."))
    mary = Mary(brain=ClaudeBrain(claude, model="claude-opus-5-5"), data_dir=tmp_path)

    reply = mary.chat("web", "Marco from Rome wrote")

    assert reply == "پرونده‌ی Marco Rossi ساخته شد."
    assert mary.cases.get(1)["city"] == "Rome"
    first, second = claude.requests
    assert first["model"] == "claude-opus-5-5"
    assert "Mary" in first["system"] and first["messages"][-1] == {"role": "user", "content": "Marco from Rome wrote"}
    assert {t["name"] for t in first["tools"]} >= {"create_case_file", "set_reminder"}
    assert all("input_schema" in t for t in first["tools"])
    [result] = second["messages"][-1]["content"]
    assert result["type"] == "tool_result" and result["tool_use_id"] == "toolu_0"
    # only the plain conversation is kept, so either brain can read it later
    assert mary.memory.load_history("web")[-1] == {"role": "assistant", "content": reply}


def test_the_ai_readiness_question_goes_to_claude_as_one_plain_message():
    claude = ScriptedClaude(answers("Yes: 5 minutes to the metro."))

    assert ClaudeBrain(claude, model="claude-opus-5-5").ask("How far is the metro?") == "Yes: 5 minutes to the metro."
    [request] = claude.requests
    assert request["messages"] == [{"role": "user", "content": "How far is the metro?"}]
    assert "tools" not in request


def test_mary_brain_in_the_settings_picks_claude_or_openai(monkeypatch):
    import pytest
    from brain import OpenAIBrain, make_brain

    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.setenv("MARY_BRAIN", "claude")
    monkeypatch.setenv("CLAUDE_MODEL", "claude-sonnet-5-5")
    brain = make_brain()
    assert isinstance(brain, ClaudeBrain) and brain.model == "claude-sonnet-5-5"

    monkeypatch.setenv("MARY_BRAIN", "openai")
    assert isinstance(make_brain(), OpenAIBrain)

    monkeypatch.setenv("MARY_BRAIN", "gemini")
    with pytest.raises(ValueError, match="MARY_BRAIN"):
        make_brain()
