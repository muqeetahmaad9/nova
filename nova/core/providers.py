"""AI 'brains' Nova can use. Each one turns the same tools and conversation into
the format its service expects.

  claude  - Anthropic Claude (paid API, built-in web search)
  gemini  - Google Gemini (free tier with daily limits)
  grok    - xAI Grok (free starting credits for new accounts)
"""
import json
from dataclasses import dataclass, field

PROVIDERS = {
    "claude": {
        "label": "Claude (Anthropic)",
        "models": ["claude-sonnet-5-5", "claude-haiku-5-5", "claude-opus-5-5"],
        "key_url": "https://console.anthropic.com/settings/keys",
        "key_hint": "sk-ant-…",
    },
    "gemini": {
        "label": "Gemini (Google) - free tier",
        "models": ["gemini-3.8-flash", "gemini-3.6-flash"],
        "key_url": "https://aistudio.google.com/apikey",
        "key_hint": "AIza…",
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai/",
    },
    "grok": {
        "label": "Grok (xAI) - free credits",
        "models": ["grok-4.3"],
        "key_url": "https://console.x.ai",
        "key_hint": "xai-…",
        "base_url": "https://api.x.ai/v1",
    },
}


@dataclass
class Turn:
    text: str = ""
    tool_calls: list = field(default_factory=list)   # [(id, name, args_dict)]
    done: bool = True                                 # True = final answer, no tools


class ClaudeProvider:
    has_builtin_search = True

    def __init__(self, api_key: str, model: str, web_search: bool):
        import anthropic
        self.client = anthropic.Anthropic(api_key=api_key)
        self.model = model
        self.web_search = web_search

    @staticmethod
    def user_message(text):
        return {"role": "user", "content": text}

    def chat(self, system: str, messages: list, tools: list) -> Turn:
        schemas = [{"name": t.name, "description": t.description,
                    "input_schema": {"type": "object", "properties": t.parameters,
                                     "required": t.required}} for t in tools]
        if self.web_search:
            schemas.append({"type": "web_search_20250305", "name": "web_search", "max_uses": 5})
        resp = self.client.messages.create(model=self.model, max_tokens=4096, system=system,
                                           tools=schemas, messages=messages)
        messages.append({"role": "assistant", "content": resp.content})
        text = "".join(b.text for b in resp.content if b.type == "text").strip()
        if resp.stop_reason == "pause_turn":          # long web search: just continue
            return Turn(text="", done=False)
        calls = [(b.id, b.name, dict(b.input or {})) for b in resp.content if b.type == "tool_use"]
        return Turn(text=text, tool_calls=calls, done=resp.stop_reason != "tool_use")

    @staticmethod
    def add_results(messages: list, results: list):
        messages.append({"role": "user", "content": [
            {"type": "tool_result", "tool_use_id": cid, "content": out} for cid, _n, out in results]})

    def list_models(self):
        return [m.id for m in self.client.models.list(limit=50).data]


class OpenAICompatibleProvider:
    """Used for Gemini and Grok (both speak the OpenAI chat format)."""
    has_builtin_search = False

    def __init__(self, api_key: str, model: str, base_url: str):
        from openai import OpenAI
        self.client = OpenAI(api_key=api_key, base_url=base_url)
        self.model = model

    @staticmethod
    def user_message(text):
        return {"role": "user", "content": text}

    def chat(self, system: str, messages: list, tools: list) -> Turn:
        schemas = [{"type": "function", "function": {
            "name": t.name, "description": t.description,
            "parameters": {"type": "object", "properties": t.parameters, "required": t.required}}}
            for t in tools]
        resp = self.client.chat.completions.create(
            model=self.model, messages=[{"role": "system", "content": system}] + messages,
            tools=schemas, max_tokens=4096)
        msg = resp.choices[0].message
        entry = {"role": "assistant", "content": msg.content or ""}
        calls = []
        if msg.tool_calls:
            # keep every field (Gemini needs its hidden 'thought signature' sent back)
            entry["tool_calls"] = [tc.model_dump(exclude_none=True) for tc in msg.tool_calls]
            for tc in msg.tool_calls:
                try:
                    args = json.loads(tc.function.arguments or "{}")
                except ValueError:
                    args = {}
                calls.append((tc.id, tc.function.name, args if isinstance(args, dict) else {}))
        messages.append(entry)
        return Turn(text=(msg.content or "").strip(), tool_calls=calls, done=not calls)

    @staticmethod
    def add_results(messages: list, results: list):
        for cid, _name, out in results:
            messages.append({"role": "tool", "tool_call_id": cid, "content": out})

    def list_models(self):
        return sorted(m.id.replace("models/", "") for m in self.client.models.list().data)


def make_provider(settings):
    name = settings.get("provider")
    key = settings.key_for(name)
    if not key:
        label = PROVIDERS.get(name, {}).get("label", name)
        raise RuntimeError(f"No API key for {label} yet. Open Settings (⚙) and paste it.")
    model = settings.get(f"{name}_model") or PROVIDERS[name]["models"][0]
    if name == "claude":
        return ClaudeProvider(key, model, settings.get("web_search"))
    if name in ("gemini", "grok"):
        return OpenAICompatibleProvider(key, model, PROVIDERS[name]["base_url"])
    raise RuntimeError(f"Unknown AI provider: {name}")
