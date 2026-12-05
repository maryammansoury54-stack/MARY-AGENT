"""Case Files: Mary's record of every Property Holder (see GLOSSARY.md)."""
import json
import re
import sqlite3
import threading
from datetime import date
from pathlib import Path

PROFILE_FIELDS = ("name", "city", "country", "language", "email", "whatsapp", "came_from")
FOLLOW_UP_FIELDS = ("follow_up_date", "follow_up_action")
EDITABLE_FIELDS = PROFILE_FIELDS + ("stage",) + FOLLOW_UP_FIELDS
STAGES = ("lead", "client", "former_client", "dropped_lead")
RENTAL_MODES = ("short_term", "long_term", "not_rented", "undecided")
PLATFORMS = ("airbnb", "booking")
# What Mary notes from a Listing's public page (the facts the free check-up needs).
LISTING_FACTS = ("title", "unit_name", "location", "room_layout", "photo_count", "cover_photo",
                 "amenities", "house_rules", "rating", "review_count", "category_scores",
                 "review_themes", "registration_number", "description_summary")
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
                 "facts": json.loads(l["facts"]) if l["facts"] else None, "read_on": l["read_on"]}
                for l in self._db.execute(
                    "SELECT url, platform, facts, read_on FROM listings WHERE property_id = ? ORDER BY id",
                    (p["id"],))]
            props.append(prop)
        return props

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

            day, action = case["follow_up_date"], case["follow_up_action"]
            follow_up_given = any(k in changes for k in FOLLOW_UP_FIELDS)
            if "follow_up_date" in changes and not changes["follow_up_date"]:
                day = action = None
            elif follow_up_given:
                if "follow_up_date" in changes:
                    day = date.fromisoformat(changes["follow_up_date"]).isoformat()
                if day is None:
                    raise ValueError("a follow-up needs a date (YYYY-MM-DD)")
                action = changes.get("follow_up_action", action)
                if not (action or "").strip():
                    raise ValueError("a follow-up needs an action: what should happen then?")
            if stage == "dropped_lead":
                if day and follow_up_given:
                    raise ValueError("a dropped lead gets no follow-ups; keep them a lead "
                                     "(e.g. after 'not now') or change the stage first")
                day = action = None

            with self._db:
                if profile:
                    self._db.execute(
                        f"UPDATE cases SET {', '.join(f'{k} = ?' for k in profile)} WHERE id = ?",
                        (*profile.values(), case_id))
                    self._log(case_id, f"edited: {', '.join(profile)}")
                if stage != case["stage"]:
                    self._db.execute("UPDATE cases SET stage = ? WHERE id = ?", (stage, case_id))
                    self._log(case_id, f"stage -> {stage}")
                if (day, action) != (case["follow_up_date"], case["follow_up_action"]):
                    self._db.execute(
                        "UPDATE cases SET follow_up_date = ?, follow_up_action = ? WHERE id = ?",
                        (day, action, case_id))
                    if follow_up_given:
                        self._log(case_id, f"follow-up -> {day}: {action}" if day else "follow-up cleared")

    def update(self, case_id, **profile):
        unknown = set(profile) - set(PROFILE_FIELDS)
        if unknown:
            raise ValueError(f"cannot store {', '.join(sorted(unknown))}; "
                             f"allowed fields: {', '.join(PROFILE_FIELDS)}")
        self.edit(case_id, profile)

    def set_stage(self, case_id, stage):
        self.edit(case_id, {"stage": stage})

    def set_follow_up(self, case_id, day, action):
        self.edit(case_id, {"follow_up_date": day, "follow_up_action": action})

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
