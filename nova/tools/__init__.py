"""All tools the assistant can use. Add a new module here to give it new skills."""
from . import apps, organizer, system, web

ALL_TOOLS = system.TOOLS + apps.TOOLS + web.TOOLS + organizer.TOOLS
SEARCH_TOOL = web.SEARCH_TOOL
TOOLS_BY_NAME = {t.name: t for t in ALL_TOOLS + [SEARCH_TOOL]}

# Tools that only read (never ask, even with "ask for everything")
NEVER_ASK = {"list_reminders", "search_web", "read_webpage"}
