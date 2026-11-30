---
name: install-hey-claude
description: Install Hey Claude, a free, open-source "Hey Claude" wake word and voice assistant for Windows that hands spoken or typed commands to Claude Code (local speech recognition, Kokoro voice, chat window on F20). Use when the user asks to install, set up, or try Hey Claude, or wants a voice assistant or wake word for Claude Code on Windows.
---

# Install Hey Claude

Hey Claude (https://github.com/shawnm07/Hey-Claude, MIT license) listens for "Hey Claude" on the user's
Windows PC, transcribes the command locally with faster-whisper, and sends it to an always-ready Claude Code
session that does the job and answers out loud. This skill sets it up from the public repo.

Work through the steps in order. Check each one before moving on, and tell the user briefly what you're
doing. Use PowerShell.

## Ground rules

- **Windows 10 or 11 only.** On macOS or Linux, stop and say Hey Claude is Windows-only.
- **Ask before every download** and say what it is, where it comes from and roughly how big it is. Step 4
  totals about 700 MB, all from the sources named below. Never download from anywhere else.
- **Ask before registering the sign-in task** (step 6). It is the only change outside the install folder.
- Don't change the user's system Python, PATH or Claude Code installation. If something is missing, say
  what's needed and how to get it, and let the user install it.
- If a step fails, show the error, fix what you can inside the install folder, and stop rather than guess
  if it needs something outside it.

## 1. Check the prerequisites

```powershell
[Environment]::OSVersion.Version             # Windows 10/11 = 10.0.x
py -3.11 --version                           # Python 3.11 is required (not 3.12+)
Test-Path "$env:USERPROFILE\.local\bin\claude.exe"
git --version
```

- **Python 3.11 missing:** ask the user to install Python 3.11 from https://www.python.org/downloads/
  (with the "py launcher" option), then continue.
- **`claude.exe` not at `%USERPROFILE%\.local\bin\claude.exe`:** Hey Claude runs Claude Code from that exact
  path, which is where the native installer puts it. If Claude Code was installed another way (npm,
  WinGet), ask the user to install it with the native installer from the Claude Code docs
  (https://docs.claude.com/en/docs/claude-code), then sign in by running `claude` once.
- **No git:** download https://github.com/shawnm07/Hey-Claude/archive/refs/heads/main.zip instead (ask
  first; under 1 MB) and extract it in step 2.
- A microphone is needed. An F20 key is optional (many mice and macro pads can send it).

## 2. Get the code

Ask where to put it. Default: `$env:USERPROFILE\Hey-Claude`. Avoid OneDrive-synced folders, because the
speech models are large.

```powershell
$dir = "$env:USERPROFILE\Hey-Claude"
git clone https://github.com/shawnm07/Hey-Claude.git $dir
Set-Location $dir
```

## 3. Python environment

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

This installs faster-whisper, kokoro-onnx, onnxruntime, sounddevice and numpy into `.venv` only. It takes a
few minutes.

## 4. Models (ask first: about 700 MB)

**Speech recognition** (from Hugging Face, Systran faster-whisper `small.en` and `tiny.en`, about 540 MB):

```powershell
.\.venv\Scripts\python.exe -c "from faster_whisper import WhisperModel as W; [W(m, device='cpu', compute_type='int8', download_root='models') for m in ('small.en','tiny.en')]"
```

**Voice** (from the kokoro-onnx GitHub releases, about 115 MB):

```powershell
New-Item -ItemType Directory -Force voice | Out-Null
$base = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0"
Invoke-WebRequest "$base/kokoro-v1.0.int8.onnx" -OutFile voice\kokoro-v1.0.int8.onnx
Invoke-WebRequest "$base/voices-v1.0.bin"      -OutFile voice\voices-v1.0.bin
```

**Voice match, optional** (from Hugging Face, WeSpeaker ResNet34, 26.5 MB). It lets Hey Claude respond only
to the owner's voice. Everything else works without it.

```powershell
New-Item -ItemType Directory -Force voice\speaker | Out-Null
Invoke-WebRequest "https://huggingface.co/Wespeaker/wespeaker-voxceleb-resnet34-LM/resolve/main/voxceleb_resnet34_LM.onnx" -OutFile voice\speaker\voxceleb_resnet34_LM.onnx
```

Check: `models\` holds two `models--Systran--faster-whisper-*` folders, `voice\` has both Kokoro files, and
no file is tiny (a few KB means an error page was saved instead).

## 5. Test it

```powershell
.\.venv\Scripts\python.exe hey_claude.py --say "Hello, I'm Claude."
```

The user should hear that sentence. If not, check the default output device and the error printed.

Then tell the user to run it with a console once, say "Hey Claude, what time is it?", and then close the console window:

```powershell
.\.venv\Scripts\python.exe hey_claude.py --debug
```

The first run creates the private, git-ignored `workspace\` files (instructions, memory, settings,
conversation logs). If it says Claude Code isn't signed in, run `claude` once in a terminal and sign in.

## 6. Start it at sign-in (ask first)

This registers a Windows scheduled task named "Hey Claude" for the current user, with no admin rights and
no console window:

```powershell
$dir = (Get-Location).Path
$action = New-ScheduledTaskAction -Execute "$dir\.venv\Scripts\pythonw.exe" -Argument "`"$dir\hey_claude.py`"" -WorkingDirectory $dir
Register-ScheduledTask -TaskName "Hey Claude" -Action $action -Trigger (New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME)
Start-ScheduledTask -TaskName "Hey Claude"
```

After about 15 seconds a pill at the top of the screen says "Hey Claude is ready". Its log is
`hey-claude.log` in the install folder.

## 7. Tell the user how to use it

Keep it short:

- Say **"Hey Claude"** and then the command. The wake word works while the PC is plugged in. On battery,
  hold **F20** or click the mic in the chat.
- **Tap F20**, or push the mouse to the top-center edge of the screen and click the pill, to open the chat
  window and type.
- Say **"Hey Claude, learn my voice"** to turn on voice match (if its model was downloaded).
- The chat's **gear menu** has New conversation, voice match setup, the conversation logs, and Restart / Shut
  down Hey Claude.
- Personalize it in `workspace\CLAUDE.md` (task app, lists, context). Settings such as which model to use and
  the voice can be changed by just asking it.

## Uninstall

```powershell
Unregister-ScheduledTask -TaskName "Hey Claude" -Confirm:$false
```

Then shut it down from the gear menu, and the user can delete the install folder themselves. It holds their
conversation logs and memory, so make sure they want those gone before suggesting it.
