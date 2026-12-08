"""Tool structure shared by every tool module."""
from dataclasses import dataclass, field
from typing import Callable


@dataclass
class ToolContext:
    """What a tool can use while it runs."""
    settings: object
    memory: object
    scheduler: object
    ask: Callable[[str, str, str], bool]     # ask(title, detail, reason) -> approved?
    event: Callable[[str], None]             # show a small activity line in the chat


@dataclass
class Tool:
    name: str
    description: str
    parameters: dict
    func: Callable                           # func(ctx, **arguments) -> str
    # "auto"  = runs without asking (unless 'ask for everything' is on)
    # "self"  = the tool decides and asks by itself (e.g. shell commands)
    # "ask"   = always asks first, using approval_text
    permission: str = "auto"
    approval_text: Callable[[dict], tuple] = None   # args -> (title, detail)
    required: list = field(default_factory=list)

    def schema(self) -> dict:
        return {
            "name": self.name,
            "description": self.description,
            "input_schema": {"type": "object", "properties": self.parameters,
                             "required": self.required},
        }
