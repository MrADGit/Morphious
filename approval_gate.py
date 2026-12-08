"""
Approval lock for Hey Claude (a Claude Code PreToolUse hook on PowerShell/Bash/Edit/Write).

A few actions need the user's explicit "yes" first, enforced here in code rather than left to the model:
- pressing Send on an email (the send-compose.ps1 helper, or any Ctrl+Enter keystroke). Email is done in
  the browser: compose-email.ps1 opens a filled-in Gmail compose tab (allowed freely), and pressing Send is
  the only step that needs approval;
- deleting or wiping anything (Remove-Item, del, rm, emptying the Recycle Bin, git clean...);
- installing software (winget, choco, scoop, wsl --install, msiexec, Add-AppxPackage, Install-Module /
  Install-Package, pip and npm installs);
- trusting skills (`hey_claude.py --verify-skills`);
- editing Hey Claude's OWN code (any file in its folder outside workspace\ and backups\). One yes opens a
  15-minute self-edit window, because one change usually takes several edits.

This hook looks at every shell command Claude runs and, if it does one of those, allows it ONLY if the
listener recorded a clear spoken or typed "yes" to a confirmation question within the last 90 seconds.
Each "yes" allows exactly one such command. Otherwise the command is blocked (exit code 2) and Claude is
told to ask first.

The listener writes workspace/.approval (timestamp + the approved question) when the user answers a
question with a clear yes.
"""
import json
import re
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOKEN = HERE / "workspace" / ".approval"
GRANT = HERE / "workspace" / ".selfedit-grant"        # one yes -> a 15-minute self-edit window
MAX_AGE_S = 90
GRANT_S = 15 * 60
FREE_DIRS = ("workspace", "backups", "quick", "triage", "plans")   # Hey Claude may write here freely
WRITE_RE = re.compile(r"set-content|add-content|out-file|copy-item|move-item|remove-item|rename-item|new-item|"
                      r"clear-content|writealltext|appendalltext|write_text|write_bytes|\bsed\s+-i|\btee\b|>>?|"
                      r"\b(?:cp|mv|rm|del|copy|move|ren)\s")

SEND_RE = re.compile(r"send-compose|\^\{enter\}|\^~|ctrl\s*\+\s*enter|vk_return.{0,80}vk_control|vk_control.{0,80}vk_return")
INSTALL_RE = re.compile(
    r"\bwinget(?:\.exe)?\s+(?:install|upgrade|add|import)\b|\b(?:choco|scoop)(?:\.exe)?\s+(?:install|upgrade|update)\b"
    r"|\bwsl(?:\.exe)?\s+(?:--install|--update)\b|\bmsiexec(?:\.exe)?\b|\badd-appx(?:provisioned)?package\b"
    r"|\binstall-(?:module|package|script|psresource)\b|\bpip3?(?:\.exe)?\s+install\b|\b-m\s+pip\s+install\b"
    r"|\bnpm(?:\.cmd)?\s+(?:i|install|add)\b|\b(?:pnpm|yarn)\s+(?:add|install)\b|\bdism(?:\.exe)?\b[^\n]*/enable-feature"
    r"|\benable-windowsoptionalfeature\b|\badd-windowscapability\b")

# Deleting or wiping. It errs on the side of asking: a harmless command that matches just needs a yes.
DELETE_RE = re.compile(
    r"\b(?:remove-\w+|clear-content|clear-recyclebin|clear-disk|format-volume|diskpart|rimraf|sendtorecyclebin)\b"
    r"|(?<![\w.\-$])(?:rm|del|erase|rmdir|rd|ri|unlink|shred)(?:\.exe)?(?=$|[\s;|&)'\"/])"
    r"|\.delete\w*\s*\(|::\s*delete\w*"
    r"|\bos\.(?:remove|unlink|rmdir|removedirs)\b|\brmtree\b|\.unlink\s*\("
    r"|\bgit\b[^\n;|&]*\s(?:clean\b|reset\s+--hard)"
    r"|\brobocopy\b[^\n]*\s/(?:mir|purge|mov|move)\b|\bformat(?:\.com)?\s+[a-z]:"
    r"|(?<!\w)-delete\b|invokeverb\(\s*['\"]delete"
    r"|(?<![\w-])-(?:e|ec|enc|encodedcommand)\s+[a-z0-9+/=]{16,}")      # encoded: can't be checked
# The lock's own "yes" files: only the listener may write them, never Claude.
TOKEN_RE = re.compile(r"(?:^|[\\/\"'\s=])\.approval\b|\.selfedit-grant")

raw = sys.stdin.buffer.read().decode("utf-8", errors="replace").lstrip("﻿")
try:
    event = json.loads(raw)
    tool, tool_input = event.get("tool_name", ""), event.get("tool_input", {}) or {}
    command = json.dumps(tool_input).lower()
except Exception:
    tool, tool_input = "", {}
    command = raw.lower()                              # can't parse: still check the raw text (fail closed)


def is_own_code(path_text: str) -> bool:
    """A path inside Hey Claude's folder but outside the folders it may write freely."""
    try:
        path = Path(path_text).resolve()
    except Exception:
        return False
    if HERE != path and HERE not in path.parents:
        return False
    rel = path.relative_to(HERE).parts
    return not (rel and rel[0].lower() in FREE_DIRS)


def self_edit() -> bool:
    if tool in ("Edit", "Write"):
        return is_own_code(str(tool_input.get("file_path", "")))
    if not WRITE_RE.search(command):
        return False
    here = str(HERE).lower()
    for variant in (here, here.replace("\\", "/"), here.replace("\\", "\\\\")):
        i = command.find(variant)
        while i >= 0:
            rest = command[i + len(variant):].lstrip("\\/")
            first = re.split(r"[\/\"' ]", rest, 1)[0]
            if first and first not in FREE_DIRS and not first.startswith(("workspace", "backups")):
                return True
            i = command.find(variant, i + 1)
    return False

shell_text = str(tool_input.get("command", "")).lower() if tool else command
target = str(tool_input.get("file_path", "")) if tool in ("Edit", "Write") else shell_text
if TOKEN_RE.search(target.lower()):
    print("Blocked by the approval lock: its own approval files can't be touched. Ask the user instead.",
          file=sys.stderr)
    sys.exit(2)

if tool in ("Edit", "Write"):
    if not self_edit():
        sys.exit(0)                                    # editing anything else (memory, skills...): fine
    kind = "selfedit"
elif SEND_RE.search(command):
    kind = "send"
elif INSTALL_RE.search(command):
    kind = "install"
elif "verify-skills" in command:
    kind = "verify"
elif DELETE_RE.search(shell_text):                     # before self-edit: its 15-minute window never covers deleting
    kind = "delete"
elif self_edit():
    kind = "selfedit"
else:
    sys.exit(0)                                        # anything else: not our business

try:
    stamp = float(TOKEN.read_text(encoding="utf-8").splitlines()[0])
    fresh = 0 <= time.time() - stamp < MAX_AGE_S
except Exception:
    fresh = False

SURE = ' End the question with exactly: "Are you sure, sir?"'

if kind == "selfedit":
    try:
        granted = 0 <= time.time() - float(GRANT.read_text(encoding="utf-8").strip()) < GRANT_S
    except Exception:
        granted = False
    if granted:
        sys.exit(0)
    if fresh:                                          # the yes opens the self-edit window
        TOKEN.unlink(missing_ok=True)
        GRANT.write_text(str(time.time()), encoding="utf-8")
        sys.exit(0)
    print("Blocked by the approval lock: editing Hey Claude's own code needs the user's clear yes first. Ask ONE "
          "question naming the file(s) and the change, wait for a clear yes, then back up the files to "
          "backups\self-edit-<date-time>\ (same relative paths) before editing. One yes allows 15 minutes of "
          "edits." + SURE,
          file=sys.stderr)
    sys.exit(2)

if fresh:
    TOKEN.unlink(missing_ok=True)                      # one approval = one command
    sys.exit(0)

if kind == "verify":
    print("Blocked by the approval lock: marking skills as trusted needs the user's clear yes first. Read the "
          "new or changed skills' scripts, then ask ONE question naming them, and wait for a clear yes." + SURE,
          file=sys.stderr)
elif kind == "delete":
    print("Blocked by the approval lock: deleting needs the user's clear yes first (spoken or typed in the chat "
          "window, within the last 90 seconds). Ask ONE question naming exactly what will be deleted and where, "
          "wait for a clear yes, then run that one command right away." + SURE, file=sys.stderr)
elif kind == "install":
    print("Blocked by the approval lock: installing software needs the user's clear yes first (spoken or typed "
          "in the chat window, within the last 90 seconds). Ask ONE question naming exactly what you'll install "
          "and from where (winget, the Microsoft Store, wsl --install or the vendor's official installer), wait "
          "for a clear yes, then run the install command right away." + SURE, file=sys.stderr)
else:
    print("Blocked by the approval lock: pressing Send needs the user's approval first (a clear yes, spoken or "
          "typed in the chat window). "
          "Ask ONE confirmation question that names the recipient(s), the subject and how it starts, "
          "and wait for a clear yes before trying again." + SURE, file=sys.stderr)
sys.exit(2)
