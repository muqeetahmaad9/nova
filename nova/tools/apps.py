"""App and browser control: open/close apps, media & volume keys, typing, shortcuts."""
import csv
import io
import os
import subprocess
import sys
import time
from pathlib import Path

from .base import Tool

IS_WINDOWS = sys.platform == "win32"

# Friendly names -> what Windows can launch
KNOWN_APPS = {
    "chrome": "chrome", "google chrome": "chrome", "edge": "msedge",
    "microsoft edge": "msedge", "firefox": "firefox", "notepad": "notepad",
    "calculator": "calc", "calc": "calc", "paint": "mspaint",
    "file explorer": "explorer", "explorer": "explorer", "files": "explorer",
    "cmd": "cmd", "command prompt": "cmd", "powershell": "powershell",
    "task manager": "taskmgr", "settings": "ms-settings:", "control panel": "control",
    "word": "winword", "excel": "excel", "powerpoint": "powerpnt", "outlook": "outlook",
    "vs code": "code", "vscode": "code", "visual studio code": "code",
    "spotify": "spotify:", "whatsapp": "whatsapp:", "camera": "microsoft.windows.camera:",
    "snipping tool": "ms-screenclip:", "store": "ms-windows-store:",
    "photos": "ms-photos:", "clock": "ms-clock:", "mail": "outlookmail:",
}

# Friendly names -> process names (for closing)
PROCESS_NAMES = {
    "chrome": "chrome.exe", "google chrome": "chrome.exe", "edge": "msedge.exe",
    "firefox": "firefox.exe", "notepad": "notepad.exe", "word": "winword.exe",
    "excel": "excel.exe", "powerpoint": "powerpnt.exe", "outlook": "outlook.exe",
    "vs code": "code.exe", "vscode": "code.exe", "spotify": "spotify.exe",
    "whatsapp": "whatsapp.exe", "paint": "mspaint.exe", "calculator": "calculatorapp.exe",
}


def _start_menu_shortcuts():
    roots = [Path(os.environ.get("PROGRAMDATA", "C:/ProgramData")) / "Microsoft/Windows/Start Menu/Programs",
             Path(os.environ.get("APPDATA", "")) / "Microsoft/Windows/Start Menu/Programs"]
    for root in roots:
        if root.exists():
            yield from root.rglob("*.lnk")


def open_app(ctx, name: str) -> str:
    if not IS_WINDOWS:
        return "Opening apps is only supported on Windows."
    key = name.lower().strip()
    if Path(name).exists():                      # a file or folder path
        os.startfile(name)
        ctx.event(f"📂 opened {name}")
        return f"Opened {name}"
    target = KNOWN_APPS.get(key)
    if target:
        try:
            os.startfile(target)
            ctx.event(f"🚀 opened {name}")
            return f"Opened {name}."
        except OSError:
            pass
    matches = [lnk for lnk in _start_menu_shortcuts() if key in lnk.stem.lower()]
    if matches:
        best = min(matches, key=lambda p: len(p.stem))
        os.startfile(str(best))
        ctx.event(f"🚀 opened {best.stem}")
        return f"Opened {best.stem}."
    return f"Couldn't find an app called '{name}'. Ask the user for the exact name."


def _running_processes():
    out = subprocess.run(["tasklist", "/FO", "CSV", "/NH"], capture_output=True, text=True,
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
    return {row[0] for row in csv.reader(io.StringIO(out)) if row}


def close_app(ctx, name: str) -> str:
    if not IS_WINDOWS:
        return "Closing apps is only supported on Windows."
    key = name.lower().strip()
    wanted = PROCESS_NAMES.get(key, key if key.endswith(".exe") else key + ".exe")
    running = _running_processes()
    targets = sorted({p for p in running if p.lower() == wanted.lower()}
                     or {p for p in running if key.replace(" ", "") in p.lower()})
    if not targets:
        return f"'{name}' doesn't seem to be running."
    if not ctx.ask("Close this app?", "\n".join(targets),
                   "Unsaved work in it could be lost."):
        return "The user DENIED closing the app."
    for proc in targets:
        subprocess.run(["taskkill", "/IM", proc], capture_output=True,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    ctx.event(f"✖ closed {', '.join(targets)}")
    return f"Asked {', '.join(targets)} to close."


VK = {"volume_up": 0xAF, "volume_down": 0xAE, "mute": 0xAD, "play_pause": 0xB3,
      "next": 0xB0, "previous": 0xB1, "stop": 0xB2}


def _press_vk(code: int, times: int = 1):
    import ctypes
    for _ in range(times):
        ctypes.windll.user32.keybd_event(code, 0, 0, 0)
        ctypes.windll.user32.keybd_event(code, 0, 2, 0)
        time.sleep(0.01)


def media_control(ctx, action: str, level: int = None) -> str:
    if not IS_WINDOWS:
        return "Media control is only supported on Windows."
    action = action.lower()
    if action == "set_volume":
        if level is None:
            return "Give a level from 0 to 100."
        _press_vk(VK["volume_down"], 50)                 # go to 0
        _press_vk(VK["volume_up"], round(max(0, min(100, int(level))) / 2))
        ctx.event(f"🔊 volume {level}%")
        return f"Volume set to about {level}%."
    if action not in VK:
        return f"Unknown action. Use one of: set_volume, {', '.join(VK)}"
    _press_vk(VK[action], 5 if action.startswith("volume") else 1)
    ctx.event(f"🎵 {action.replace('_', ' ')}")
    return f"Done: {action}."


def _focus_window(title_part: str) -> bool:
    try:
        import pygetwindow as gw
    except ImportError:
        return False
    for win in gw.getAllWindows():
        if title_part.lower() in (win.title or "").lower() and "nova" not in win.title.lower():
            try:
                if win.isMinimized:
                    win.restore()
                win.activate()
                return True
            except Exception:  # noqa: BLE001
                continue
    return False


def _prepare_focus(window_title: str):
    if window_title and _focus_window(window_title):
        time.sleep(0.6)
        return
    import pyautogui
    pyautogui.hotkey("alt", "tab")       # go back to the window used before Nova
    time.sleep(0.8)


def type_text(ctx, text: str, window_title: str = "", press_enter: bool = False) -> str:
    if not IS_WINDOWS:
        return "Typing is only supported on Windows."
    where = f"into the window '{window_title}'" if window_title else "into the previous window"
    detail = text + ("\n[then press Enter]" if press_enter else "")
    if not ctx.ask(f"Type this {where}?", detail, ""):
        return "The user DENIED typing."
    try:
        import pyautogui
        import pyperclip
    except ImportError:
        return "Needs: pip install pyautogui pyperclip"
    old_clip = ""
    try:
        old_clip = pyperclip.paste()
    except Exception:  # noqa: BLE001
        pass
    _prepare_focus(window_title)
    pyperclip.copy(text)
    pyautogui.hotkey("ctrl", "v")
    if press_enter:
        time.sleep(0.2)
        pyautogui.press("enter")
    time.sleep(0.4)
    try:
        pyperclip.copy(old_clip)
    except Exception:  # noqa: BLE001
        pass
    ctx.event("⌨ typed text")
    return "Typed the text."


def press_keys(ctx, keys: str, window_title: str = "") -> str:
    if not IS_WINDOWS:
        return "Key presses are only supported on Windows."
    if not ctx.ask("Press these keys?", keys + (f"\nin: {window_title}" if window_title else ""), ""):
        return "The user DENIED the key press."
    try:
        import pyautogui
    except ImportError:
        return "Needs: pip install pyautogui"
    _prepare_focus(window_title)
    parts = [k.strip().lower() for k in keys.replace(" ", "").split("+") if k.strip()]
    pyautogui.hotkey(*parts)
    ctx.event(f"⌨ pressed {keys}")
    return f"Pressed {keys}."


TOOLS = [
    Tool("open_app", "Open an app (e.g. chrome, notepad, word, whatsapp, settings, calculator) or a file/folder path.",
         {"name": {"type": "string"}}, open_app, permission="auto", required=["name"]),
    Tool("close_app", "Close a running app. Always needs approval.",
         {"name": {"type": "string"}}, close_app, permission="self", required=["name"]),
    Tool("media_control", "Control volume and music/video playback.",
         {"action": {"type": "string",
                     "enum": ["set_volume", "volume_up", "volume_down", "mute", "play_pause",
                              "next", "previous", "stop"]},
          "level": {"type": "integer", "description": "0-100, only for set_volume"}},
         media_control, permission="auto", required=["action"]),
    Tool("type_text", ("Type text into another app's window (e.g. a browser search box, Notepad, "
                       "WhatsApp). Give part of the window title so the right window is used. "
                       "Always needs approval."),
         {"text": {"type": "string"},
          "window_title": {"type": "string", "description": "Part of the target window title, e.g. 'Chrome'"},
          "press_enter": {"type": "boolean"}},
         type_text, permission="self", required=["text"]),
    Tool("press_keys", "Press a keyboard shortcut in another window, e.g. 'ctrl+t' or 'alt+f4'. Always needs approval.",
         {"keys": {"type": "string"}, "window_title": {"type": "string"}},
         press_keys, permission="self", required=["keys"]),
]
