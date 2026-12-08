"""Laptop tools: run commands, write files, move files to the Recycle Bin."""
import os
import subprocess
import sys
from pathlib import Path

from ..core.safety import is_read_only
from .base import Tool

IS_WINDOWS = sys.platform == "win32"
TIMEOUT = 120
MAX_OUTPUT = 8000


def _shell(command: str, workdir: str):
    if IS_WINDOWS:
        args = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command",
                "[Console]::OutputEncoding=[Text.Encoding]::UTF8; " + command]
        return subprocess.run(args, cwd=workdir, capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=TIMEOUT,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return subprocess.run(command, cwd=workdir, shell=True, executable="/bin/bash",
                          capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=TIMEOUT)


def run_command(ctx, command: str, reason: str = "", working_directory: str = "") -> str:
    workdir = os.path.expanduser(working_directory) if working_directory else str(Path.home())
    if not os.path.isdir(workdir):
        return f"Error: folder does not exist: {workdir}"
    needs_ok = ctx.settings.get("ask_for_everything") or not is_read_only(command)
    if needs_ok and not ctx.ask("Run this command?", command, reason):
        return "The user DENIED this command. Do not run it; ask what they want instead."
    ctx.event(f"⚙ {command}")
    try:
        result = _shell(command, workdir)
    except subprocess.TimeoutExpired:
        return f"Stopped after {TIMEOUT} seconds (timeout)."
    except Exception as e:  # noqa: BLE001
        return f"Error: {e}"
    out = (result.stdout or "") + (("\nERRORS:\n" + result.stderr) if result.stderr.strip() else "")
    out = out.strip() or "(no output)"
    if len(out) > MAX_OUTPUT:
        out = out[:MAX_OUTPUT] + f"\n...(cut, {len(out)} characters in total)"
    return f"Exit code {result.returncode}\n{out}"


def write_file(ctx, path: str, content: str) -> str:
    target = Path(os.path.expanduser(path))
    if not target.is_absolute():
        target = Path.home() / target
    action = "Overwrite this file?" if target.exists() else "Create this file?"
    preview = "\n".join(content.splitlines()[:12])
    if not ctx.ask(action, f"{target}\n\n{preview}", ""):
        return "The user DENIED writing this file."
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    except OSError as e:
        return f"Error: {e}"
    ctx.event(f"📝 saved {target}")
    return f"Saved {target}"


def move_to_recycle_bin(ctx, paths: list, reason: str = "") -> str:
    files = [Path(os.path.expanduser(p)) for p in paths]
    missing = [str(p) for p in files if not p.exists()]
    files = [p for p in files if p.exists()]
    if not files:
        return "None of these paths exist: " + ", ".join(missing)
    listing = "\n".join(str(p) for p in files[:30])
    if len(files) > 30:
        listing += f"\n... and {len(files) - 30} more"
    if not ctx.ask(f"Move {len(files)} item(s) to the Recycle Bin?", listing, reason):
        return "The user DENIED this. Nothing was deleted."
    try:
        from send2trash import send2trash
    except ImportError:
        return "send2trash is not installed (pip install send2trash)."
    done, failed = 0, []
    for p in files:
        try:
            send2trash(str(p))
            done += 1
        except Exception as e:  # noqa: BLE001
            failed.append(f"{p}: {e}")
    ctx.event(f"🗑 moved {done} item(s) to the Recycle Bin")
    msg = f"Moved {done} item(s) to the Recycle Bin (they can be restored from there)."
    if failed:
        msg += "\nFailed:\n" + "\n".join(failed)
    if missing:
        msg += "\nNot found: " + ", ".join(missing)
    return msg


TOOLS = [
    Tool(
        name="run_command",
        description=("Run a PowerShell command on the user's Windows laptop and get the output. "
                     "Use it to search, list, sort, organise, rename, check disk space, system info "
                     "and similar. Read-only commands run immediately; anything that changes "
                     "something is shown to the user for approval. Do NOT use it to delete files: "
                     "use move_to_recycle_bin instead."),
        parameters={
            "command": {"type": "string", "description": "The exact PowerShell command."},
            "reason": {"type": "string", "description": "One short plain-language line for the user."},
            "working_directory": {"type": "string", "description": "Absolute folder to run in (default: home)."},
        },
        required=["command", "reason"],
        func=run_command,
        permission="self",
    ),
    Tool(
        name="write_file",
        description="Create or overwrite a text file (notes, lists, to-dos, scripts). Always needs approval.",
        parameters={"path": {"type": "string", "description": "Absolute path."},
                    "content": {"type": "string"}},
        required=["path", "content"],
        func=write_file,
        permission="self",
    ),
    Tool(
        name="move_to_recycle_bin",
        description=("The ONLY way to delete files or folders: moves them to the Recycle Bin so they "
                     "can be restored. Always needs approval. List what will be removed first."),
        parameters={"paths": {"type": "array", "items": {"type": "string"},
                              "description": "Absolute paths of files/folders."},
                    "reason": {"type": "string"}},
        required=["paths"],
        func=move_to_recycle_bin,
        permission="self",
    ),
]
