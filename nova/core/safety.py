"""Decides which shell commands are clearly read-only (may run without asking).

Rule: a command runs automatically ONLY if every part of it (across | && ; &)
starts with a known read-only command AND nothing risky appears anywhere in it.
Everything else needs the user's approval.
"""
import re

SAFE_COMMANDS = {
    # PowerShell / Windows (read-only)
    "dir", "get-childitem", "gci", "ls", "get-content", "gc", "cat", "type",
    "select-string", "sls", "findstr", "get-process", "gps", "tasklist",
    "get-service", "get-date", "get-location", "pwd", "test-path",
    "measure-object", "measure", "sort-object", "sort", "select-object", "select",
    "where-object", "where", "?", "format-table", "ft", "format-list", "fl",
    "get-item", "gi", "get-itemproperty", "resolve-path", "whoami", "hostname",
    "systeminfo", "ipconfig", "ping", "get-command", "gcm", "get-psdrive",
    "get-volume", "echo", "write-output", "ver", "get-computerinfo",
    "group-object", "get-netadapter", "get-filehash", "tree", "get-ciminstance",
    "get-wmiobject", "get-netipaddress", "get-printer", "get-uptime",
    "foreach-object", "%", "split-path", "join-path", "get-acl",
    # macOS / Linux (read-only) - useful for testing
    "find", "head", "tail", "grep", "du", "df", "ps", "uname", "date", "wc",
    "file", "stat", "which", "uniq", "ifconfig", "uptime", "free", "lsblk",
}

RISKY_PATTERNS = [
    r">",                    # writing output to a file
    r"\s-o\b",               # sort -o and similar "output file" flags
    r"-delete\b", r"-exec", r"-ok\b",
    r"\$\(", r"`",           # hidden sub-commands
    r"\bsudo\b", r"\brm\b", r"\bdel\b", r"\berase\b", r"\brmdir\b", r"\brd\b",
    r"remove-", r"set-", r"new-", r"move-", r"rename-", r"copy-", r"clear-",
    r"add-", r"out-file", r"invoke-", r"\biex\b", r"start-process", r"stop-",
    r"\bformat\b(?!-)", r"\bshutdown\b", r"\brestart", r"\bkill\b", r"taskkill",
    r"\bmkdir\b", r"\bmd\b", r"\bmv\b", r"\bcp\b", r"\btouch\b", r"\bren\b",
    r"\binstall", r"\buninstall", r"\bchmod\b", r"\bchown\b", r"\breg\b",
    r"\.delete\(", r"\.kill\(", r"\.moveto\(", r"\.copyto\(", r"\.create",
    r"\[system\.io", r"\bwinget\b", r"\bchoco\b", r"\bnetsh\b", r"\bbcdedit\b",
    r"\bschtasks\b", r"\bsc\b", r"\battrib\b", r"\bicacls\b", r"\bcipher\b",
]


def is_read_only(command: str) -> bool:
    lowered = command.lower()
    for pattern in RISKY_PATTERNS:
        if re.search(pattern, lowered):
            return False
    for part in re.split(r"\|\||&&|;|\||&|\n", lowered):
        part = part.strip().lstrip("{(").strip()
        if not part:
            continue
        if part.split()[0] not in SAFE_COMMANDS:
            return False
    return True
