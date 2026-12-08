"""Long-term memory: short facts about the user, saved between sessions."""
import datetime
import json
import threading

from .config import app_dir


class Memory:
    def __init__(self):
        self.path = app_dir() / "memory.json"
        self._lock = threading.Lock()
        self.items = []
        if self.path.exists():
            try:
                self.items = json.loads(self.path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                self.items = []

    def _save(self):
        try:
            self.path.write_text(json.dumps(self.items, indent=2, ensure_ascii=False),
                                 encoding="utf-8")
        except OSError:
            pass

    def add(self, text: str) -> int:
        with self._lock:
            new_id = max((m["id"] for m in self.items), default=0) + 1
            self.items.append({"id": new_id, "text": text.strip(),
                               "created": datetime.datetime.now().isoformat(timespec="minutes")})
            self._save()
            return new_id

    def remove(self, memory_id: int) -> bool:
        with self._lock:
            before = len(self.items)
            self.items = [m for m in self.items if m["id"] != int(memory_id)]
            self._save()
            return len(self.items) < before

    def get(self, memory_id: int):
        return next((m for m in self.items if m["id"] == int(memory_id)), None)

    def all(self):
        with self._lock:
            return list(self.items)

    def as_prompt(self) -> str:
        items = self.all()
        if not items:
            return "(nothing saved yet)"
        return "\n".join(f"- [{m['id']}] {m['text']}" for m in items)
