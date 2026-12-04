"""Persistent memory for Mary: long-term facts and per-channel chat history.

Everything is stored as plain JSON files in the data/ folder, so it is easy to
back up, read or edit by hand.
"""
import json
import os
import threading
from datetime import datetime
from pathlib import Path


class Memory:
    def __init__(self, data_dir: Path):
        self.dir = Path(data_dir)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.facts_file = self.dir / "memory.json"
        self._lock = threading.Lock()

    # ---------- helpers ----------
    def _read(self, path: Path, default):
        if not path.exists():
            return default
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return default

    def _write(self, path: Path, data):
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, path)

    # ---------- long-term facts ----------
    def _load_facts(self):
        return self._read(self.facts_file, {"next_id": 1, "facts": []})

    def facts(self):
        with self._lock:
            return self._load_facts()["facts"]

    def add_fact(self, text: str) -> dict:
        with self._lock:
            data = self._load_facts()
            fact = {
                "id": data["next_id"],
                "text": text.strip(),
                "added": datetime.now().strftime("%Y-%m-%d"),
            }
            data["facts"].append(fact)
            data["next_id"] += 1
            self._write(self.facts_file, data)
            return fact

    def remove_fact(self, fact_id: int) -> bool:
        with self._lock:
            data = self._load_facts()
            before = len(data["facts"])
            data["facts"] = [f for f in data["facts"] if f["id"] != int(fact_id)]
            if len(data["facts"]) == before:
                return False
            self._write(self.facts_file, data)
            return True

    def facts_text(self) -> str:
        facts = self.facts()
        if not facts:
            return "(هنوز چیزی ذخیره نشده است.)"
        return "\n".join(f"- [{f['id']}] {f['text']}" for f in facts)

    # ---------- chat history ----------
    def _history_file(self, channel: str) -> Path:
        safe = "".join(c for c in channel if c.isalnum() or c in "-_") or "default"
        return self.dir / f"history_{safe}.json"

    def load_history(self, channel: str) -> list:
        with self._lock:
            return self._read(self._history_file(channel), [])

    def save_history(self, channel: str, history: list):
        with self._lock:
            self._write(self._history_file(channel), history)

    def clear_history(self, channel: str):
        with self._lock:
            path = self._history_file(channel)
            if path.exists():
                path.unlink()
