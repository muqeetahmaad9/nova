"""The agent brain: talks to the AI model and runs tools, one job at a time.

Runs in its own background thread so the interface never freezes.
Communicates with the interface through callbacks (wired to Qt signals in app.py).
"""
import datetime
import json
import queue
import sys
import threading
from dataclasses import dataclass

from ..tools import ALL_TOOLS, NEVER_ASK, SEARCH_TOOL, TOOLS_BY_NAME
from ..tools.base import ToolContext
from .config import user_folders
from .providers import make_provider

MAX_HISTORY = 40          # messages kept in the conversation
MAX_STEPS = 25            # tool rounds per request (safety limit)


@dataclass
class Job:
    text: str
    source: str = "typed"     # typed | voice | schedule


@dataclass
class Callbacks:
    on_status: callable          # ("thinking"/"idle")
    on_text: callable            # (text) interim assistant text
    on_event: callable           # (text) small activity line
    on_reply: callable           # (text, source) final answer
    on_error: callable           # (text)
    ask: callable                # (title, detail, reason) -> bool  (blocks)


SYSTEM_TEMPLATE = """You are {name}, the user's personal desktop assistant on their Windows laptop.
You live in a floating orb on their screen. You can run PowerShell commands, manage files,
open and close apps, control volume and music, type into other apps, use the browser,
search the web, remember things and set reminders.

Current local time: {now}
User's folders:
{folders}

What you remember about the user:
{memory}

How to work:
- Do tasks with your tools instead of explaining how to do them.
- Each run_command starts fresh in the home folder: use absolute paths.
- Look before you act: list/search first, show the user what will be affected, then act.
- To delete anything use move_to_recycle_bin (never permanent delete commands).
- Anything that creates, changes, moves, closes, types or deletes is shown to the user for
  approval. Never try to get around approval (no hidden commands, no scripts that do more
  than you described). If the user denies something, stop and ask what they want instead.
- Never handle passwords, banking, payments or private messages without the user typing them.
- Use {search_tool} to answer questions from the internet (read_webpage for details);
  use open_url / search_in_browser
  when the user wants to SEE something in the browser.
- To type into an app: open/focus it first, then type_text with its window title.
- Save useful facts with remember (e.g. "my paintings are in D:/Art") - briefly mention it.
- For reminders, work out the exact date/time from the current local time above.
- Keep replies short and friendly - they may be read aloud. Use plain sentences, few lists.
- The user may write in English, Urdu or Roman Urdu; reply in the same style.
"""


class Brain:
    def __init__(self, settings, memory, scheduler, callbacks: Callbacks):
        self.settings = settings
        self.memory = memory
        self.scheduler = scheduler
        self.cb = callbacks
        self.messages = []
        self.jobs = queue.Queue()
        self._stop = threading.Event()
        self.busy = False
        self._provider = None
        self._provider_sig = None
        threading.Thread(target=self._worker, daemon=True).start()

    # ------------------------------------------------------------ public API
    def submit(self, text: str, source: str = "typed"):
        self.jobs.put(Job(text, source))

    def stop(self):
        self._stop.set()

    def reset(self):
        self.messages = []

    # --------------------------------------------------------------- helpers
    def _get_provider(self):
        """Builds the AI connection; a new brain/key/model starts a fresh conversation."""
        name = self.settings.get("provider")
        sig = (name, self.settings.api_key, self.settings.get(f"{name}_model"),
               self.settings.get("web_search"))
        if self._provider is None or sig != self._provider_sig:
            if self._provider_sig and self._provider_sig[0] != name:
                self.messages = []          # message formats differ between brains
            self._provider = make_provider(self.settings)
            self._provider_sig = sig
        return self._provider

    def _system_prompt(self, provider) -> str:
        now = datetime.datetime.now()
        folders = "\n".join(f"- {k}: {v}" for k, v in user_folders().items())
        search = "web_search" if provider.has_builtin_search else "search_web"
        return SYSTEM_TEMPLATE.format(
            name=self.settings.get("assistant_name"),
            now=now.strftime("%A %d %B %Y, %I:%M %p") + f" (ISO {now.isoformat(timespec='minutes')})",
            folders=folders, memory=self.memory.as_prompt(), search_tool=search)

    def _tools_for(self, provider):
        tools = list(ALL_TOOLS)
        if not provider.has_builtin_search and self.settings.get("web_search"):
            tools.append(SEARCH_TOOL)
        return tools

    def _trim_history(self):
        if len(self.messages) <= MAX_HISTORY:
            return
        cut = len(self.messages) - MAX_HISTORY
        # start the kept history at a plain user message (not a tool result)
        while cut < len(self.messages):
            m = self.messages[cut]
            if m["role"] == "user" and isinstance(m["content"], str):
                break
            cut += 1
        self.messages = self.messages[cut:]

    def _context(self) -> ToolContext:
        return ToolContext(settings=self.settings, memory=self.memory, scheduler=self.scheduler,
                           ask=self.cb.ask, event=self.cb.on_event)

    def _run_tool(self, name: str, args: dict) -> str:
        tool = TOOLS_BY_NAME.get(name)
        if tool is None:
            return f"Unknown tool: {name}"
        ctx = self._context()
        if (tool.permission == "auto" and name not in NEVER_ASK
                and self.settings.get("ask_for_everything")):
            if not ctx.ask(f"Allow '{name}'?", json.dumps(args, ensure_ascii=False, indent=1), ""):
                return "The user DENIED this action."
        try:
            return str(tool.func(ctx, **args))
        except TypeError as e:
            return f"Wrong arguments for {name}: {e}"
        except Exception as e:  # noqa: BLE001
            return f"Error in {name}: {e}"

    # ---------------------------------------------------------------- worker
    def _worker(self):
        while True:
            job = self.jobs.get()
            self._stop.clear()
            self.busy = True
            self.cb.on_status("thinking")
            try:
                reply = self._handle(job)
                self.cb.on_reply(reply, job.source)
            except Exception as e:  # noqa: BLE001
                self.messages = []
                self.cb.on_error(self._friendly_error(e))
            finally:
                self.busy = False
                self.cb.on_status("idle")

    def _handle(self, job: Job) -> str:
        provider = self._get_provider()
        prefix = "[Scheduled task] " if job.source == "schedule" else ""
        self.messages.append(provider.user_message(prefix + job.text))
        self._trim_history()
        system = self._system_prompt(provider)
        tools = self._tools_for(provider)
        for _ in range(MAX_STEPS):
            if self._stop.is_set():
                self.messages.append({"role": "assistant", "content": "(stopped by the user)"})
                return "Stopped."
            turn = provider.chat(system, self.messages, tools)
            if turn.done:
                return turn.text
            if turn.text:
                self.cb.on_text(turn.text)
            results = []
            for call_id, name, args in turn.tool_calls:
                if self._stop.is_set():
                    output = "Stopped by the user before running."
                else:
                    output = self._run_tool(name, args)
                results.append((call_id, name, output))
            if results:
                provider.add_results(self.messages, results)
        return "I stopped because this task took too many steps. Tell me how to continue."

    @staticmethod
    def _friendly_error(e: Exception) -> str:
        text = str(e)
        name = type(e).__name__
        low = text.lower()
        if "authentication" in name.lower() or "401" in text or "api key not valid" in low \
                or "incorrect api key" in low or "permission_denied" in low:
            return "Your API key was rejected. Check it in Settings (⚙)."
        if "ratelimit" in name.lower() or "429" in text or "resource_exhausted" in low or "quota" in low:
            return ("You've hit this AI's free limit for now. Wait a minute (or until tomorrow for "
                    "daily limits), or switch brain from the orb menu → AI brain.")
        if "credit" in low or "billing" in low or "insufficient" in low:
            return "Your API account is out of credit. Add credit, or switch brain from the orb menu."
        if "web_search" in text:
            return "Web search isn't available for your account. Turn it off in Settings."
        if "connection" in name.lower() or "connect" in text.lower():
            return "Can't reach the internet right now."
        if "model" in low and ("not" in low or "does not exist" in low):
            return f"Model not available. Change the model in Settings. ({text[:120]})"
        return f"Something went wrong: {text[:300]}"


if __name__ == "__main__":
    sys.exit("Run main.py instead.")
