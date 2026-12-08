"""Settings, app folders and 'start with Windows'."""
import json
import os
import sys
import threading
from pathlib import Path

APP_NAME = "NovaAgent"

DEFAULTS = {
    "provider": "gemini",            # claude | gemini | grok
    "claude_api_key": "",
    "gemini_api_key": "",
    "grok_api_key": "",
    "claude_model": "claude-sonnet-5-5",
    "gemini_model": "gemini-3.8-flash",
    "grok_model": "grok-4.3",
    "assistant_name": "Nova",
    "wake_word_enabled": False,
    "voice_language": "en-US",       # "ur-PK" for Urdu
    "speak_replies": True,           # speak answers when you used your voice
    "always_speak": False,           # speak every answer
    "ask_for_everything": False,     # ask permission even for read-only actions
    "web_search": True,
    "start_with_windows": False,
    "orb_x": -1,
    "orb_y": -1,
}


def app_dir() -> Path:
    base = os.environ.get("APPDATA") or str(Path.home() / ".config")
    folder = Path(base) / APP_NAME
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def user_folders() -> dict:
    """Main user folders (handles OneDrive-redirected Desktop/Documents)."""
    home = Path.home()
    result = {"Home": home}
    for name in ("Desktop", "Documents", "Pictures", "Downloads", "Music", "Videos"):
        onedrive = home / "OneDrive" / name
        local = home / name
        result[name] = onedrive if (onedrive.exists() and name != "Downloads") else local
    return result


class Settings:
    def __init__(self):
        self.path = app_dir() / "settings.json"
        self._lock = threading.Lock()
        self.data = dict(DEFAULTS)
        if self.path.exists():
            try:
                self.data.update(json.loads(self.path.read_text(encoding="utf-8")))
            except (OSError, ValueError):
                pass
        # older versions stored one Claude key as "api_key"
        if self.data.get("api_key") and not self.data.get("claude_api_key"):
            self.data["claude_api_key"] = self.data.pop("api_key")
            self.data["provider"] = "claude"
            self.save()

    def get(self, key):
        return self.data.get(key, DEFAULTS.get(key))

    def set(self, key, value):
        with self._lock:
            self.data[key] = value
            self.save()

    def update(self, values: dict):
        with self._lock:
            self.data.update(values)
            self.save()

    def save(self):
        try:
            self.path.write_text(json.dumps(self.data, indent=2), encoding="utf-8")
        except OSError:
            pass

    ENV_KEYS = {"claude": "ANTHROPIC_API_KEY", "gemini": "GEMINI_API_KEY", "grok": "XAI_API_KEY"}

    def key_for(self, provider: str) -> str:
        return self.get(f"{provider}_api_key") or os.environ.get(self.ENV_KEYS.get(provider, ""), "")

    @property
    def api_key(self) -> str:
        """Key for the currently selected AI brain."""
        return self.key_for(self.get("provider"))


def set_start_with_windows(enabled: bool) -> str:
    """Adds/removes a small launcher in the Windows Startup folder."""
    if sys.platform != "win32":
        return "Only available on Windows."
    startup = (Path(os.environ["APPDATA"]) / "Microsoft" / "Windows" / "Start Menu"
               / "Programs" / "Startup" / "NovaAgent.bat")
    if not enabled:
        if startup.exists():
            startup.unlink()
        return "Removed from startup."
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    exe = pythonw if pythonw.exists() else Path(sys.executable)
    main_py = Path(__file__).resolve().parents[2] / "main.py"
    startup.write_text(f'@echo off\nstart "" "{exe}" "{main_py}"\n', encoding="utf-8")
    return "Added to startup."
