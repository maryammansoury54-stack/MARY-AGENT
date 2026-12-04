"""Mary's brain: talks to the model, keeps context and uses her tools."""
import json
import os
import threading
from datetime import datetime
from pathlib import Path

from casefiles import PLATFORMS, PROFILE_FIELDS, RENTAL_MODES, SERVICES, STAGES, CaseBook
from memory import Memory

BASE = Path(__file__).parent
PERSONA_FILE = BASE / "persona.md"

# How many recent messages are sent to the model, and how many are kept on disk.
CONTEXT_MESSAGES = 30
STORED_MESSAGES = 200
AGENDA_SIZE = 15


def _fn(name, description, properties, required=()):
    return {"type": "function", "function": {
        "name": name, "description": description,
        "parameters": {"type": "object", "properties": properties, "required": list(required)}}}


_S = {"type": "string"}
_I = {"type": "integer"}
_PROFILE = {f: _S for f in PROFILE_FIELDS}

TOOLS = [
    _fn("remember", "Save a lasting fact about the Owner or how they like to work (not about a "
        "Property Holder: that goes in their Case File). One short self-contained sentence.",
        {"fact": _S}, ["fact"]),
    _fn("forget", "Delete a saved fact by its id, when it is wrong or outdated.", {"fact_id": _I}, ["fact_id"]),
    _fn("find_case_files", "Search Case Files by name, city or email. Always search before creating, "
        "so the same Property Holder never gets two Case Files.", {"query": _S}, ["query"]),
    _fn("get_case_file", "Read one full Case File: profile, properties, listings, services, "
        "follow-up and history.", {"case_id": _I}, ["case_id"]),
    _fn("create_case_file", "Open a Case File for a new Property Holder. Starts as a Lead.",
        _PROFILE, ["name"]),
    _fn("update_case_file", "Change profile fields of a Case File.", {"case_id": _I, **_PROFILE}, ["case_id"]),
    _fn("set_stage", "Move a Property Holder to another Stage.",
        {"case_id": _I, "stage": {"type": "string", "enum": list(STAGES)}}, ["case_id", "stage"]),
    _fn("add_property", "Add a Property to a Case File.",
        {"case_id": _I, "city": _S, "kind": {"type": "string", "description": "apartment, villa, room..."},
         "rental_mode": {"type": "string", "enum": list(RENTAL_MODES)}},
        ["case_id", "rental_mode"]),
    _fn("add_listing", "Attach an Airbnb or Booking.com Listing to a Property.",
        {"property_id": _I, "url": _S, "platform": {"type": "string", "enum": list(PLATFORMS)}},
        ["property_id", "url", "platform"]),
    _fn("add_service", "Record a Service for a Property Holder. 'other' needs a note.",
        {"case_id": _I, "service": {"type": "string", "enum": list(SERVICES)}, "note": _S},
        ["case_id", "service"]),
    _fn("set_follow_up", "Set the next Follow-up of a Case File (replaces the previous one).",
        {"case_id": _I, "date": {"type": "string", "description": "YYYY-MM-DD"}, "action": _S},
        ["case_id", "date", "action"]),
    _fn("add_note", "Add a short line to a Case File's history, e.g. 'check-up sent'.",
        {"case_id": _I, "text": _S}, ["case_id", "text"]),
]


class Mary:
    def __init__(self, client=None, data_dir=None):
        if client is None:
            from openai import OpenAI
            # An empty OPENAI_BASE_URL would break the client; fall back to OpenAI.
            if not os.getenv("OPENAI_BASE_URL", "").strip():
                os.environ.pop("OPENAI_BASE_URL", None)
            client = OpenAI()  # reads OPENAI_API_KEY (and OPENAI_BASE_URL) from the environment
        self.client = client
        self.model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
        data_dir = Path(data_dir or BASE / "data")
        self.memory = Memory(data_dir)
        self.cases = CaseBook(data_dir / "cases.db")
        self._lock = threading.Lock()

    def _agenda(self) -> str:
        rows = [c for c in self.cases.list() if c["follow_up_date"]][:AGENDA_SIZE]
        if not rows:
            return "(هیچ پیگیری‌ای تنظیم نشده.)"
        return "\n".join(f"- {c['follow_up_date']}: #{c['id']} {c['name']} ({c['stage']}) — "
                         f"{c['follow_up_action']}" for c in rows)

    def _system_prompt(self) -> str:
        persona = PERSONA_FILE.read_text(encoding="utf-8")
        now = datetime.now().strftime("%Y-%m-%d %H:%M (%A)")
        return (
            f"{persona}\n\n"
            f"## حافظه‌ی دائمی درباره‌ی صاحبت\n{self.memory.facts_text()}\n\n"
            f"## نزدیک‌ترین پیگیری‌ها\n{self._agenda()}\n\n"
            f"## زمان فعلی\n{now}"
        )

    def _run_tool(self, name: str, args: dict) -> str:
        c = self.cases
        try:
            if name == "remember":
                return f"saved as #{self.memory.add_fact(args.get('fact', ''))['id']}"
            if name == "forget":
                return "deleted" if self.memory.remove_fact(args.get("fact_id", -1)) else "no fact with that id"
            if name == "find_case_files":
                found = c.search(args.get("query", ""))
                return json.dumps([{k: r[k] for k in ("id", "name", "city", "stage", "email")}
                                   for r in found], ensure_ascii=False) if found else "no match"
            if name == "get_case_file":
                case = c.get(args["case_id"])
                return json.dumps(case, ensure_ascii=False) if case else "error: no such case file"
            if name == "create_case_file":
                profile = {k: v for k, v in args.items() if k in PROFILE_FIELDS and k != "name"}
                return f"created case file #{c.create(args['name'], **profile)['id']}"
            if name == "update_case_file":
                c.update(args["case_id"], **{k: v for k, v in args.items() if k != "case_id"})
                return "updated"
            if name == "set_stage":
                c.set_stage(args["case_id"], args["stage"])
                return "stage set"
            if name == "add_property":
                p = c.add_property(args["case_id"], args.get("city"), args.get("kind"), args["rental_mode"])
                return f"added property #{p['id']}"
            if name == "add_listing":
                c.add_listing(args["property_id"], args["url"], args["platform"])
                return "listing added"
            if name == "add_service":
                c.add_service(args["case_id"], args["service"], args.get("note"))
                return "service recorded"
            if name == "set_follow_up":
                c.set_follow_up(args["case_id"], args["date"], args["action"])
                return "follow-up set"
            if name == "add_note":
                c.note(args["case_id"], args["text"])
                return "noted"
            return f"error: unknown tool {name}"
        except (ValueError, KeyError, TypeError) as e:
            return f"error: {e}"

    def chat(self, channel: str, user_text: str) -> str:
        with self._lock:
            history = self.memory.load_history(channel)
            history.append({"role": "user", "content": user_text})
            messages = [{"role": "system", "content": self._system_prompt()}]
            messages += history[-CONTEXT_MESSAGES:]

            try:
                reply = self._complete(messages)
            except Exception as e:  # network or API problem: tell the Owner, keep history clean
                return f"خطا در ارتباط با مدل: {e}"

            history.append({"role": "assistant", "content": reply})
            self.memory.save_history(channel, history[-STORED_MESSAGES:])
            return reply

    def _complete(self, messages: list) -> str:
        for _ in range(10):  # allow several rounds of tool use
            resp = self.client.chat.completions.create(
                model=self.model, messages=messages, tools=TOOLS
            )
            msg = resp.choices[0].message
            if not msg.tool_calls:
                return msg.content or ""

            messages.append({
                "role": "assistant",
                "content": msg.content or "",
                "tool_calls": [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {"name": tc.function.name, "arguments": tc.function.arguments},
                    }
                    for tc in msg.tool_calls
                ],
            })
            for tc in msg.tool_calls:
                try:
                    args = json.loads(tc.function.arguments or "{}")
                except json.JSONDecodeError:
                    args = {}
                messages.append({
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": self._run_tool(tc.function.name, args),
                })
        return "متأسفم، نتوانستم جواب را کامل کنم. دوباره امتحان کن."

    def reset(self, channel: str):
        with self._lock:
            self.memory.clear_history(channel)
