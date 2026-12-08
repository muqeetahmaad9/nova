"""Reminders and scheduled tasks, saved to disk.

A reminder either just notifies you (message) or, if it has a task_prompt,
asks the agent to do that task at the scheduled time.
"""
import datetime
import json
import threading

from .config import app_dir

REPEATS = ("none", "hourly", "daily", "weekdays", "weekly")


def _next_time(when: datetime.datetime, repeat: str) -> datetime.datetime:
    if repeat == "hourly":
        return when + datetime.timedelta(hours=1)
    if repeat == "daily":
        return when + datetime.timedelta(days=1)
    if repeat == "weekly":
        return when + datetime.timedelta(weeks=1)
    if repeat == "weekdays":
        nxt = when + datetime.timedelta(days=1)
        while nxt.weekday() >= 5:      # skip Saturday/Sunday
            nxt += datetime.timedelta(days=1)
        return nxt
    raise ValueError(repeat)


class Scheduler:
    def __init__(self):
        self.path = app_dir() / "reminders.json"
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

    @staticmethod
    def parse_when(when: str) -> datetime.datetime:
        dt = datetime.datetime.fromisoformat(when.strip().replace("Z", ""))
        return dt.replace(tzinfo=None, second=0, microsecond=0)

    def add(self, message: str, when: str, repeat: str = "none", task_prompt: str = "") -> dict:
        repeat = (repeat or "none").lower()
        if repeat not in REPEATS:
            raise ValueError(f"repeat must be one of {REPEATS}")
        due = self.parse_when(when)
        with self._lock:
            new_id = max((r["id"] for r in self.items), default=0) + 1
            item = {"id": new_id, "message": message, "due": due.isoformat(timespec="minutes"),
                    "repeat": repeat, "task_prompt": task_prompt or ""}
            self.items.append(item)
            self._save()
            return item

    def remove(self, reminder_id: int) -> bool:
        with self._lock:
            before = len(self.items)
            self.items = [r for r in self.items if r["id"] != int(reminder_id)]
            self._save()
            return len(self.items) < before

    def get(self, reminder_id: int):
        return next((r for r in self.items if r["id"] == int(reminder_id)), None)

    def all(self):
        with self._lock:
            return sorted(self.items, key=lambda r: r["due"])

    def pop_due(self, now: datetime.datetime = None) -> list:
        """Returns reminders that are due; repeats are moved to their next time."""
        now = now or datetime.datetime.now()
        due_items = []
        with self._lock:
            keep = []
            for r in self.items:
                due = datetime.datetime.fromisoformat(r["due"])
                if due <= now:
                    due_items.append(dict(r))
                    if r["repeat"] != "none":
                        nxt = due
                        while nxt <= now:
                            nxt = _next_time(nxt, r["repeat"])
                        r["due"] = nxt.isoformat(timespec="minutes")
                        keep.append(r)
                else:
                    keep.append(r)
            if due_items:
                self.items = keep
                self._save()
        return due_items
