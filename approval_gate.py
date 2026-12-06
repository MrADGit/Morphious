"""
Approval lock for Hey Claude (a Claude Code PreToolUse hook on PowerShell/Bash).

A few actions need the user's explicit "yes" first, enforced here in code rather than left to the model:
- pressing Send on an email (the send-compose.ps1 helper, or any Ctrl+Enter keystroke). Email is done in
  the browser: compose-email.ps1 opens a filled-in Gmail compose tab (allowed freely), and pressing Send is
  the only step that needs approval;
- installing software (winget, choco, scoop, wsl --install, msiexec, Add-AppxPackage, Install-Module /
  Install-Package, pip and npm installs);
- trusting skills (`hey_claude.py --verify-skills`).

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

TOKEN = Path(__file__).resolve().parent / "workspace" / ".approval"
MAX_AGE_S = 90

SEND_RE = re.compile(r"send-compose|\^\{enter\}|\^~|ctrl\s*\+\s*enter|vk_return.{0,80}vk_control|vk_control.{0,80}vk_return")
INSTALL_RE = re.compile(
    r"\bwinget(?:\.exe)?\s+(?:install|upgrade|add|import)\b|\b(?:choco|scoop)(?:\.exe)?\s+(?:install|upgrade|update)\b"
    r"|\bwsl(?:\.exe)?\s+(?:--install|--update)\b|\bmsiexec(?:\.exe)?\b|\badd-appx(?:provisioned)?package\b"
    r"|\binstall-(?:module|package|script|psresource)\b|\bpip3?(?:\.exe)?\s+install\b|\b-m\s+pip\s+install\b"
    r"|\bnpm(?:\.cmd)?\s+(?:i|install|add)\b|\b(?:pnpm|yarn)\s+(?:add|install)\b|\bdism(?:\.exe)?\b[^\n]*/enable-feature"
    r"|\benable-windowsoptionalfeature\b|\badd-windowscapability\b")

raw = sys.stdin.buffer.read().decode("utf-8", errors="replace").lstrip("﻿")
try:
    command = json.dumps(json.loads(raw).get("tool_input", {})).lower()
except Exception:
    command = raw.lower()                              # can't parse: still check the raw text (fail closed)

if SEND_RE.search(command):
    kind = "send"
elif INSTALL_RE.search(command):
    kind = "install"
elif "verify-skills" in command:
    kind = "verify"
else:
    sys.exit(0)                                        # anything else: not our business

try:
    stamp = float(TOKEN.read_text(encoding="utf-8").splitlines()[0])
    fresh = 0 <= time.time() - stamp < MAX_AGE_S
except Exception:
    fresh = False

if fresh:
    TOKEN.unlink(missing_ok=True)                      # one approval = one command
    sys.exit(0)

if kind == "verify":
    print("Blocked by the approval lock: marking skills as trusted needs the user's clear yes first. Read the "
          "new or changed skills' scripts, then ask ONE question naming them, and wait for a clear yes.",
          file=sys.stderr)
elif kind == "install":
    print("Blocked by the approval lock: installing software needs the user's clear yes first (spoken or typed "
          "in the chat window, within the last 90 seconds). Ask ONE question naming exactly what you'll install "
          "and from where (winget, the Microsoft Store, wsl --install or the vendor's official installer), wait "
          "for a clear yes, then run the install command right away.", file=sys.stderr)
else:
    print("Blocked by the approval lock: pressing Send needs the user's approval first (a clear yes, spoken or "
          "typed in the chat window). "
          "Ask ONE confirmation question that names the recipient(s), the subject and how it starts, "
          "and wait for a clear yes before trying again.", file=sys.stderr)
sys.exit(2)
