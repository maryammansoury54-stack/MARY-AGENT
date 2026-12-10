"""Case Files: Mary's record of every Property Holder (see docs/GLOSSARY.md)."""
import json
import re
import sqlite3
import threading
from datetime import date
from pathlib import Path

PROFILE_FIELDS = ("name", "city", "country", "language", "email", "whatsapp", "came_from")
FOLLOW_UP_FIELDS = ("follow_up_date", "follow_up_action", "follow_up_time")
EDITABLE_FIELDS = PROFILE_FIELDS + ("stage",) + FOLLOW_UP_FIELDS
STAGES = ("lead", "client", "former_client", "dropped_lead")
RENTAL_MODES = ("short_term", "long_term", "not_rented", "undecided")
PLATFORMS = ("airbnb", "booking")
# What Mary notes from a Listing's public page (the facts the free check-up needs).
LISTING_FACTS = ("title", "unit_name", "location", "room_layout", "photo_count", "cover_photo",
                 "amenities", "house_rules", "rating", "review_count", "category_scores",
                 "review_themes", "registration_number", "description_summary")
# The free check-up, in the format of the Owner's xenia-2026-checkup skill.
CHECKUP_LEVELS = ("ready", "partly_ready", "not_ready")
CHECKUP_STATUS_LINES = ("ai_search", "rules_and_fees", "guest_complaints", "overall")
CHECKUP_TEXTS = ("language", "listing_name", "full_review", "invitation")
CHECKUP_HEADINGS = (("title",) + CHECKUP_STATUS_LINES + CHECKUP_LEVELS
                    + ("whats_working", "quick_wins", "full_review", "open_questions"))
CHECKUP_PARTS = CHECKUP_TEXTS + ("status", "whats_working", "quick_wins", "open_questions", "headings")
SERVICES = ("free_checkup", "listing_optimization", "new_listing_setup", "rental_consulting", "other")

NEAREST_FOLLOW_UP_FIRST = "ORDER BY follow_up_date IS NULL, follow_up_date, name"

_SECRET_WORDS = re.compile(r"password|passcode|passwd|\bpin\b|\biban\b|رمز|پسورد|کلمه[‌ ]?(?:ی )?عبور",
                           re.IGNORECASE)
_IBAN = re.compile(r"\b[A-Z]{2}\d{2}(?:\s?[A-Z0-9]{4}){2,7}(?:\s?[A-Z0-9]{1,4})?\b")
_CARD = re.compile(r"(?<!\d)(?:\d[ -]?){12,18}\d(?!\d)")


def _check(value, allowed, what):
    if value not in allowed:
        raise ValueError(f"unknown {what} {value!r}; use one of {', '.join(allowed)}")


def _luhn_ok(digits):
    total = 0
    for i, d in enumerate(reversed(digits)):
        n = int(d) * (2 if i % 2 else 1)
        total += n - 9 if n > 9 else n
    return total % 10 == 0


def _iban_ok(candidate):
    """A real IBAN passes its mod-97 check; look-alikes (e.g. listing registration numbers) don't."""
    s = re.sub(r"\s", "", candidate).upper()
    if not 15 <= len(s) <= 34:
        return False
    digits = "".join(str(int(ch, 36)) for ch in s[4:] + s[:4])
    return int(digits) % 97 == 1


def _refuse_secrets(text):
    """Case Files never hold passwords, payment details or similar secrets."""
    if not text:
        return
    cards = (re.sub(r"\D", "", m) for m in _CARD.findall(text))
    ibans = (m.group(0) for m in _IBAN.finditer(text))
    if _SECRET_WORDS.search(text) or any(_iban_ok(i) for i in ibans) or any(_luhn_ok(c) for c in cards):
        raise ValueError("this looks like a password or payment detail; Case Files never store "
                         "those. Leave it out and keep only what Xenia needs.")


def _check_checkup(checkup):
    unknown = set(checkup) - set(CHECKUP_PARTS)
    if unknown:
        raise ValueError(f"a check-up has no part {', '.join(sorted(unknown))}; "
                         f"its parts are {', '.join(CHECKUP_PARTS)}")
    for part in CHECKUP_TEXTS:
        if not str(checkup.get(part) or "").strip():
            raise ValueError(f"the check-up needs its {part}")
    status = checkup.get("status") or {}
    if set(status) != set(CHECKUP_STATUS_LINES):
        raise ValueError(f"the check-up needs exactly these status lines: {', '.join(CHECKUP_STATUS_LINES)}")
    for line, value in status.items():
        _check((value or {}).get("level"), CHECKUP_LEVELS, f"level for {line}")
        if not str(value.get("text") or "").strip():
            raise ValueError(f"the status line {line} needs a short sentence")
    if len(checkup.get("quick_wins") or []) != 3:
        raise ValueError("the check-up has exactly three quick wins")
    if not 2 <= len(checkup.get("whats_working") or []) <= 3:
        raise ValueError("the check-up names two or three things that work")
    headings = checkup.get("headings")
    if headings is not None and (set(headings) != set(CHECKUP_HEADINGS)
                                 or not all(str(v or "").strip() for v in headings.values())):
        raise ValueError(f"the check-up headings, if given, need all of: {', '.join(CHECKUP_HEADINGS)}")
    _refuse_secrets(json.dumps(checkup, ensure_ascii=False))


def _day(text):
    try:
        return date.fromisoformat(text).isoformat()
    except (TypeError, ValueError):
        raise ValueError(f"{text!r} is not a date; use YYYY-MM-DD") from None


def _time(text):
    if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", text or ""):
        raise ValueError(f"{text!r} is not a time; use HH:MM on the 24-hour clock")
    return text


def _digits(text):
    return re.sub(r"\D", "", text or "")


class CaseBook:
    def __init__(self, path, today=date.today):
        self.today = today
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._db = sqlite3.connect(self.path, check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        self._db.executescript("""
            CREATE TABLE IF NOT EXISTS cases (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                city TEXT, country TEXT, language TEXT,
                email TEXT, whatsapp TEXT, came_from TEXT,
                stage TEXT NOT NULL DEFAULT 'lead',
                follow_up_date TEXT, follow_up_action TEXT
            );
            CREATE TABLE IF NOT EXISTS properties (
                id INTEGER PRIMARY KEY,
                case_id INTEGER NOT NULL REFERENCES cases(id),
                city TEXT, kind TEXT, rental_mode TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS listings (
                id INTEGER PRIMARY KEY,
                property_id INTEGER NOT NULL REFERENCES properties(id),
                url TEXT NOT NULL, platform TEXT NOT NULL,
                facts TEXT, read_on TEXT
            );
            CREATE TABLE IF NOT EXISTS services (
                id INTEGER PRIMARY KEY,
                case_id INTEGER NOT NULL REFERENCES cases(id),
                service TEXT NOT NULL, note TEXT, day TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS reminders (
                id INTEGER PRIMARY KEY,
                day TEXT NOT NULL, time TEXT NOT NULL, text TEXT NOT NULL,
                sent INTEGER NOT NULL DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS clock (
                key TEXT PRIMARY KEY, value TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS ai_tests (
                id INTEGER PRIMARY KEY,
                listing_url TEXT NOT NULL, day TEXT NOT NULL, result TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS drafts (
                id INTEGER PRIMARY KEY,
                case_id INTEGER NOT NULL REFERENCES cases(id),
                listing_url TEXT NOT NULL,
                body TEXT NOT NULL, owner_note TEXT,
                status TEXT NOT NULL DEFAULT 'waiting', day TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS history (
                id INTEGER PRIMARY KEY,
                case_id INTEGER NOT NULL REFERENCES cases(id),
                day TEXT NOT NULL,
                text TEXT NOT NULL
            );
        """)
        # Databases made before listing facts existed get the new columns.
        have = {r["name"] for r in self._db.execute("PRAGMA table_info(listings)")}
        for column in ("facts", "read_on"):
            if column not in have:
                self._db.execute(f"ALTER TABLE listings ADD COLUMN {column} TEXT")
        # ... and those made before Reminders get the Follow-up's time.
        have = {r["name"] for r in self._db.execute("PRAGMA table_info(cases)")}
        if "follow_up_time" not in have:
            self._db.execute("ALTER TABLE cases ADD COLUMN follow_up_time TEXT")
        if "follow_up_reminded" not in have:
            self._db.execute("ALTER TABLE cases ADD COLUMN follow_up_reminded INTEGER NOT NULL DEFAULT 0")
        self._db.commit()

    # ---------- reading ----------
    def get(self, case_id):
        row = self._db.execute("SELECT * FROM cases WHERE id = ?", (case_id,)).fetchone()
        if not row:
            return None
        case = dict(row)
        case["properties"] = self._properties(case_id)
        case["services"] = [dict(s) for s in self._db.execute(
            "SELECT service, note, day FROM services WHERE case_id = ? ORDER BY id", (case_id,))]
        case["drafts"] = [
            {"id": d["id"], "listing_url": d["listing_url"], "status": d["status"], "day": d["day"],
             "checkup": json.loads(d["body"]), "owner_note": d["owner_note"]}
            for d in self._db.execute("SELECT * FROM drafts WHERE case_id = ? ORDER BY id", (case_id,))]
        case["history"] = [dict(h) for h in self._db.execute(
            "SELECT day, text FROM history WHERE case_id = ? ORDER BY id", (case_id,))]
        return case

    def list(self):
        return [dict(r) for r in self._db.execute(f"SELECT * FROM cases {NEAREST_FOLLOW_UP_FIRST}")]

    def search(self, text):
        """Match name, city or email; or a WhatsApp number, whatever its spacing."""
        needle, digits = text.strip().lower(), _digits(text)

        def hit(c):
            if any(needle in (c[f] or "").lower() for f in ("name", "city", "email")):
                return True
            return len(digits) >= 6 and digits in _digits(c["whatsapp"])

        return [c for c in self.list() if hit(c)]

    def _properties(self, case_id):
        props = []
        for p in self._db.execute("SELECT * FROM properties WHERE case_id = ? ORDER BY id", (case_id,)):
            prop = dict(p)
            del prop["case_id"]
            prop["listings"] = [
                {"url": l["url"], "platform": l["platform"],
                 "facts": json.loads(l["facts"]) if l["facts"] else None, "read_on": l["read_on"],
                 "ai_tests": self.ai_tests(l["url"])}
                for l in self._db.execute(
                    "SELECT url, platform, facts, read_on FROM listings WHERE property_id = ? ORDER BY id",
                    (p["id"],))]
            props.append(prop)
        return props

    def ai_tests(self, url):
        """Every AI readiness test of a Listing, oldest first."""
        return [{"day": t["day"], **json.loads(t["result"])} for t in self._db.execute(
            "SELECT day, result FROM ai_tests WHERE listing_url = ? ORDER BY id", (url,))]

    def _require_case(self, case_id):
        row = self._db.execute("SELECT * FROM cases WHERE id = ?", (case_id,)).fetchone()
        if not row:
            raise ValueError(f"no case file #{case_id}")
        return dict(row)

    # ---------- writing ----------
    def _log(self, case_id, text):
        self._db.execute("INSERT INTO history (case_id, day, text) VALUES (?, ?, ?)",
                         (case_id, self.today().isoformat(), text))

    def create(self, name, **profile):
        fields = {"name": name, **profile}
        unknown = set(fields) - set(PROFILE_FIELDS)
        if unknown:
            raise ValueError(f"cannot store {', '.join(sorted(unknown))}; "
                             f"allowed fields: {', '.join(PROFILE_FIELDS)}")
        if not (name or "").strip():
            raise ValueError("a case file needs a name")
        for value in fields.values():
            _refuse_secrets(value)
        with self._lock, self._db:
            cur = self._db.execute(
                f"INSERT INTO cases ({', '.join(fields)}) VALUES ({', '.join('?' * len(fields))})",
                tuple(fields.values()))
            self._log(cur.lastrowid, "opened")
        return self.get(cur.lastrowid)

    def edit(self, case_id, changes):
        """Change profile, Stage and Follow-up together: all of it is checked first, then
        saved in one go, so a refused edit changes nothing."""
        changes = dict(changes)
        unknown = set(changes) - set(EDITABLE_FIELDS)
        if unknown:
            raise ValueError(f"cannot store {', '.join(sorted(unknown))}; "
                             f"allowed fields: {', '.join(EDITABLE_FIELDS)}")
        with self._lock:
            case = self._require_case(case_id)
            profile = {k: v for k, v in changes.items() if k in PROFILE_FIELDS}
            if "name" in profile and not (profile["name"] or "").strip():
                raise ValueError("a case file needs a name")
            for value in changes.values():
                _refuse_secrets(value if isinstance(value, str) else None)

            stage = changes.get("stage", case["stage"])
            _check(stage, STAGES, "stage")

            day, action, time = case["follow_up_date"], case["follow_up_action"], case["follow_up_time"]
            follow_up_given = any(k in changes for k in FOLLOW_UP_FIELDS)
            if "follow_up_date" in changes and not changes["follow_up_date"]:
                day = action = time = None
            elif follow_up_given:
                if "follow_up_date" in changes:
                    day = _day(changes["follow_up_date"])
                if "follow_up_time" in changes:
                    time = _time(changes["follow_up_time"]) if changes["follow_up_time"] else None
                if day is None:
                    raise ValueError("a follow-up needs a date (YYYY-MM-DD)")
                action = changes.get("follow_up_action", action)
                if not (action or "").strip():
                    raise ValueError("a follow-up needs an action: what should happen then?")
            if stage == "dropped_lead":
                if day and follow_up_given:
                    raise ValueError("a dropped lead gets no follow-ups; keep them a lead "
                                     "(e.g. after 'not now') or change the stage first")
                day = action = time = None

            with self._db:
                if profile:
                    self._db.execute(
                        f"UPDATE cases SET {', '.join(f'{k} = ?' for k in profile)} WHERE id = ?",
                        (*profile.values(), case_id))
                    self._log(case_id, f"edited: {', '.join(profile)}")
                if stage != case["stage"]:
                    self._db.execute("UPDATE cases SET stage = ? WHERE id = ?", (stage, case_id))
                    self._log(case_id, f"stage -> {stage}")
                if (day, action, time) != (case["follow_up_date"], case["follow_up_action"],
                                           case["follow_up_time"]):
                    self._db.execute(
                        "UPDATE cases SET follow_up_date = ?, follow_up_action = ?, follow_up_time = ?, "
                        "follow_up_reminded = 0 WHERE id = ?",
                        (day, action, time, case_id))
                    if follow_up_given:
                        when = f"{day} {time}" if time else day
                        self._log(case_id, f"follow-up -> {when}: {action}" if day else "follow-up cleared")

    def update(self, case_id, **profile):
        unknown = set(profile) - set(PROFILE_FIELDS)
        if unknown:
            raise ValueError(f"cannot store {', '.join(sorted(unknown))}; "
                             f"allowed fields: {', '.join(PROFILE_FIELDS)}")
        self.edit(case_id, profile)

    def set_stage(self, case_id, stage):
        self.edit(case_id, {"stage": stage})

    def set_follow_up(self, case_id, day, action, time=None):
        """A Follow-up with a time is also a Reminder at that time."""
        self.edit(case_id, {"follow_up_date": day, "follow_up_action": action, "follow_up_time": time})

    def clear_follow_up(self, case_id):
        self.edit(case_id, {"follow_up_date": None})

    def note(self, case_id, text):
        _refuse_secrets(text)
        with self._lock, self._db:
            self._require_case(case_id)
            self._log(case_id, text)

    def add_property(self, case_id, city, kind, rental_mode):
        _check(rental_mode, RENTAL_MODES, "rental mode")
        with self._lock, self._db:
            self._require_case(case_id)
            cur = self._db.execute(
                "INSERT INTO properties (case_id, city, kind, rental_mode) VALUES (?, ?, ?, ?)",
                (case_id, city, kind, rental_mode))
        return {"id": cur.lastrowid, "city": city, "kind": kind, "rental_mode": rental_mode}

    def add_listing(self, property_id, url, platform):
        _check(platform, PLATFORMS, "platform")
        with self._lock, self._db:
            if not self._db.execute("SELECT 1 FROM properties WHERE id = ?", (property_id,)).fetchone():
                raise ValueError(f"no property #{property_id}")
            self._db.execute("INSERT INTO listings (property_id, url, platform) VALUES (?, ?, ?)",
                             (property_id, url, platform))

    def save_listing_facts(self, url, facts):
        """Keep what Mary read on a Listing's public page; a new reading replaces the old one."""
        unknown = set(facts) - set(LISTING_FACTS)
        if unknown:
            raise ValueError(f"unknown listing facts {', '.join(sorted(unknown))}; "
                             f"allowed: {', '.join(LISTING_FACTS)}")
        _refuse_secrets(json.dumps(facts, ensure_ascii=False))
        with self._lock, self._db:
            cur = self._db.execute("UPDATE listings SET facts = ?, read_on = ? WHERE url = ?",
                                   (json.dumps(facts, ensure_ascii=False), self.today().isoformat(), url))
            if cur.rowcount == 0:
                raise ValueError(f"no listing with url {url!r}; add it to a property first")

    def save_ai_test(self, url, result):
        """Keep every AI readiness test of a Listing, so before and after can be compared."""
        with self._lock, self._db:
            if not self._db.execute("SELECT 1 FROM listings WHERE url = ?", (url,)).fetchone():
                raise ValueError(f"no listing with url {url!r}; add it to a property first")
            self._db.execute("INSERT INTO ai_tests (listing_url, day, result) VALUES (?, ?, ?)",
                             (url, self.today().isoformat(), json.dumps(result, ensure_ascii=False)))

    def add_service(self, case_id, service, note=None):
        _check(service, SERVICES, "service")
        if service == "other" and not (note or "").strip():
            raise ValueError("service 'other' needs a short note saying what it is")
        _refuse_secrets(note)
        with self._lock, self._db:
            self._require_case(case_id)
            self._db.execute("INSERT INTO services (case_id, service, note, day) VALUES (?, ?, ?, ?)",
                             (case_id, service, note, self.today().isoformat()))
            self._log(case_id, f"service: {service}" + (f" ({note})" if note else ""))

    def save_checkup_draft(self, case_id, listing_url, checkup, owner_note=None):
        """Keep a free check-up Draft in the Case File until the Owner approves it.
        A new Draft for the same Listing replaces the one still waiting."""
        _check_checkup(checkup)
        _refuse_secrets(owner_note)
        with self._lock, self._db:
            self._require_case(case_id)
            if not self._db.execute(
                    "SELECT 1 FROM listings l JOIN properties p ON p.id = l.property_id "
                    "WHERE l.url = ? AND p.case_id = ?", (listing_url, case_id)).fetchone():
                raise ValueError(f"case file #{case_id} has no listing {listing_url!r}")
            self._db.execute("UPDATE drafts SET status = 'replaced' "
                             "WHERE case_id = ? AND listing_url = ? AND status = 'waiting'",
                             (case_id, listing_url))
            self._db.execute(
                "INSERT INTO drafts (case_id, listing_url, body, owner_note, day) VALUES (?, ?, ?, ?, ?)",
                (case_id, listing_url, json.dumps(checkup, ensure_ascii=False), owner_note,
                 self.today().isoformat()))
            self._log(case_id, "check-up draft written")

    def _move_draft(self, draft_id, allowed_from, to, log):
        row = self._db.execute("SELECT case_id, status FROM drafts WHERE id = ?", (draft_id,)).fetchone()
        if not row:
            raise ValueError(f"no draft #{draft_id}")
        if row["status"] not in allowed_from:
            raise ValueError(f"draft #{draft_id} is {row['status']}; it must be "
                             f"{' or '.join(allowed_from)} to become {to}")
        self._db.execute("UPDATE drafts SET status = ? WHERE id = ?", (to, draft_id))
        self._log(row["case_id"], log)
        return row["case_id"]

    def approve_draft(self, draft_id):
        """The Owner's Approval: only the exact waiting text becomes the check-up to send."""
        with self._lock, self._db:
            self._move_draft(draft_id, ("waiting",), "approved", "check-up approved")

    def mark_draft_sent(self, draft_id):
        """The Owner sent the approved check-up; only now is the free check-up a Service."""
        with self._lock, self._db:
            case_id = self._move_draft(draft_id, ("approved",), "sent", "check-up sent")
            self._db.execute("INSERT INTO services (case_id, service, note, day) VALUES (?, ?, ?, ?)",
                             (case_id, "free_checkup", None, self.today().isoformat()))

    def discard_draft(self, draft_id):
        with self._lock, self._db:
            self._move_draft(draft_id, ("waiting", "approved"), "discarded", "check-up discarded")

    def draft(self, draft_id):
        d = self._db.execute("SELECT * FROM drafts WHERE id = ?", (draft_id,)).fetchone()
        return d and {"id": d["id"], "case_id": d["case_id"], "listing_url": d["listing_url"],
                      "status": d["status"], "day": d["day"], "checkup": json.loads(d["body"])}

    def drafts_with_status(self, status):
        """Drafts in one status, oldest first, with the Property Holder's name."""
        return [dict(r) for r in self._db.execute(
            "SELECT d.id, d.listing_url, c.name FROM drafts d JOIN cases c ON c.id = d.case_id "
            "WHERE d.status = ? ORDER BY d.id", (status,))]

    # ---------- reminders ----------
    def add_reminder(self, day, time, text):
        """A free Reminder: a Telegram message to the Owner, not tied to any Case File."""
        day, time = _day(day), _time(time)
        if not (text or "").strip():
            raise ValueError("a reminder needs a text: what should Mary remind you of?")
        _refuse_secrets(text)
        with self._lock, self._db:
            cur = self._db.execute("INSERT INTO reminders (day, time, text) VALUES (?, ?, ?)",
                                   (day, time, text))
        return {"id": cur.lastrowid, "day": day, "time": time, "text": text}

    def cancel_reminder(self, reminder_id):
        with self._lock, self._db:
            if self._db.execute("DELETE FROM reminders WHERE id = ?", (reminder_id,)).rowcount == 0:
                raise ValueError(f"no reminder #{reminder_id}")

    def mark_reminder_sent(self, reminder):
        """A Reminder is sent once; a Follow-up is reminded again only if its day or time changes."""
        with self._lock, self._db:
            if reminder["kind"] == "free":
                self._db.execute("UPDATE reminders SET sent = 1 WHERE id = ?", (reminder["id"],))
            else:
                self._db.execute("UPDATE cases SET follow_up_reminded = 1 WHERE id = ?", (reminder["case_id"],))

    def summary_sent_on(self):
        """The last day the Daily Summary went out, or None."""
        row = self._db.execute("SELECT value FROM clock WHERE key = 'summary_day'").fetchone()
        return row and row["value"]

    def record_summary(self, day):
        with self._lock, self._db:
            self._db.execute("INSERT OR REPLACE INTO clock (key, value) VALUES ('summary_day', ?)", (day,))

    def upcoming_reminders(self):
        """Every Reminder not yet sent, soonest first: free ones and Follow-ups with a time."""
        free = [{"kind": "free", "id": r["id"], "day": r["day"], "time": r["time"], "text": r["text"]}
                for r in self._db.execute("SELECT * FROM reminders WHERE sent = 0")]
        follow_ups = [{"kind": "follow_up", "case_id": c["id"], "day": c["follow_up_date"],
                       "time": c["follow_up_time"], "text": f"{c['name']}: {c['follow_up_action']}"}
                      for c in self._db.execute("SELECT * FROM cases WHERE follow_up_time IS NOT NULL "
                                                "AND follow_up_reminded = 0")]
        return sorted(free + follow_ups, key=lambda r: (r["day"], r["time"]))
