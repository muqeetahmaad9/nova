"""Memory and reminder tools."""
import datetime

from .base import Tool


# ---------------------------------------------------------------- memory
def remember(ctx, fact: str) -> str:
    new_id = ctx.memory.add(fact)
    ctx.event(f"🧠 remembered: {fact}")
    return f"Saved to memory as #{new_id}."


def forget(ctx, memory_id: int) -> str:
    item = ctx.memory.get(memory_id)
    if not item:
        return f"No memory #{memory_id}."
    if not ctx.ask("Delete this memory?", item["text"], ""):
        return "The user DENIED deleting this memory."
    ctx.memory.remove(memory_id)
    ctx.event(f"🧠 forgot #{memory_id}")
    return f"Deleted memory #{memory_id}."


# ------------------------------------------------------------- reminders
def create_reminder(ctx, message: str, when: str, repeat: str = "none", task_prompt: str = "") -> str:
    try:
        due = ctx.scheduler.parse_when(when)
    except ValueError:
        return "Invalid time. Use ISO format like 2026-12-08T17:00"
    if due < datetime.datetime.now() - datetime.timedelta(minutes=1) and repeat == "none":
        return "That time is in the past."
    kind = "Scheduled task" if task_prompt else "Reminder"
    detail = (f"{message}\nWhen: {due.strftime('%a %d %b %Y, %I:%M %p')}\nRepeat: {repeat}"
              + (f"\nTask: {task_prompt}" if task_prompt else ""))
    if not ctx.ask(f"Create this {kind.lower()}?", detail, ""):
        return "The user DENIED creating it."
    try:
        item = ctx.scheduler.add(message, when, repeat, task_prompt)
    except ValueError as e:
        return f"Error: {e}"
    ctx.event(f"⏰ {kind} #{item['id']} set for {due.strftime('%a %I:%M %p')}")
    return f"{kind} #{item['id']} created for {item['due']} (repeat: {repeat})."


def list_reminders(ctx) -> str:
    items = ctx.scheduler.all()
    if not items:
        return "No reminders or scheduled tasks."
    lines = []
    for r in items:
        kind = "task" if r["task_prompt"] else "reminder"
        lines.append(f"#{r['id']} [{kind}] {r['due']} repeat={r['repeat']}: {r['message']}")
    return "\n".join(lines)


def cancel_reminder(ctx, reminder_id: int) -> str:
    item = ctx.scheduler.get(reminder_id)
    if not item:
        return f"No reminder #{reminder_id}."
    if not ctx.ask("Cancel this reminder?", f"{item['message']}\n{item['due']} ({item['repeat']})", ""):
        return "The user DENIED cancelling it."
    ctx.scheduler.remove(reminder_id)
    ctx.event(f"⏰ cancelled #{reminder_id}")
    return f"Cancelled #{reminder_id}."


TOOLS = [
    Tool("remember", ("Save a short, useful fact about the user for future conversations "
                      "(preferences, important folders, names, routines). Only when useful or asked."),
         {"fact": {"type": "string"}}, remember, permission="auto", required=["fact"]),
    Tool("forget", "Delete a saved memory by its number. Needs approval.",
         {"memory_id": {"type": "integer"}}, forget, permission="self", required=["memory_id"]),
    Tool("create_reminder",
         ("Create a reminder (just notifies the user) or a scheduled task (task_prompt = what the "
          "assistant should do at that time, e.g. 'summarise my Downloads folder'). "
          "'when' is local time in ISO format, e.g. 2026-12-08T17:00. Needs approval."),
         {"message": {"type": "string", "description": "Short title shown to the user"},
          "when": {"type": "string"},
          "repeat": {"type": "string", "enum": ["none", "hourly", "daily", "weekdays", "weekly"]},
          "task_prompt": {"type": "string", "description": "Optional: instruction for the assistant to carry out"}},
         create_reminder, permission="self", required=["message", "when"]),
    Tool("list_reminders", "List all reminders and scheduled tasks.", {}, list_reminders, permission="auto"),
    Tool("cancel_reminder", "Cancel a reminder or scheduled task by number. Needs approval.",
         {"reminder_id": {"type": "integer"}}, cancel_reminder, permission="self", required=["reminder_id"]),
]
