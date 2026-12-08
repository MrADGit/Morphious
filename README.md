# Hey Claude!

**A local "Hey Claude" wake word for Windows that hands your spoken (or typed) commands to Claude Code.**

Say *"Hey Claude, close Chrome"*, *"Hey Claude, what's on my calendar today?"* or *"Hey Claude, add this to my tasks"*.
Speech recognition and the voice run on your laptop. Only the words after "Hey Claude" (and, when you
point at the screen, screenshots) go to Claude. Simple things happen instantly. Everything else goes to an
always-warm Claude Code session (Haiku, Sonnet or Opus, picked for the job), which can actually *do* things on
your computer: open apps, run PowerShell, use your Claude connectors. Then it answers out loud.

There's also a small chat window: tap **F20** (or click the pill) to type to it, scroll back through the
conversation, or hold **F20** to talk.

<p align="center">
  <img src="docs/chat.png" width="430" alt="The chat window: spoken and typed messages, a formatted reply, and Claude working on the next request">
  &nbsp;
  <img src="docs/chat-listening.png" width="430" alt="Saying Hey Claude while the chat is open: the text box becomes a listening panel">
</p>

---

## What it does

- **Wake word, fully local.** [faster-whisper](https://github.com/SYSTRAN/faster-whisper) (`tiny.en` to spot
  "Hey Claude" fast, then a bigger model to confirm and transcribe). A chime and a pill appear as soon as it hears you.
- **GPU speech recognition.** With an NVIDIA GPU and while plugged in, commands are transcribed by
  `large-v3-turbo` on the GPU (about 0.25 s; 1% word errors on a noisy test set). On battery it switches to
  `small.en` on the CPU (about 1 s, 3% errors) so the GPU can power down (`speech_device`: auto / gpu / cpu).
  Recognition is primed with the command words plus your own `speech_words` (names, places, playlists), and
  whole-command mishearings ("Log." alone means "lock") are corrected (`speech_fixes`).
  A false-wake filter (loudness, recognizer confidence, plus a tiny Haiku "was that meant for me?" check)
  quietly ignores roommates, videos and noise.
- **Keep talking.** It keeps collecting your command while you speak. Pauses are fine, and you have 9 s to start
  after "Hey Claude". A **check button** sends it now; **X** or Esc cancels. The pill drops the moment the wake
  word is spotted, and `wake_sensitivity` (normal / high / max) sets how far away and how loud the room can be.
- **Acts the moment a simple command is complete.** "Lock", "sleep", "pause", "next song", "set volume to 20":
  when what you said is already a complete instant command or skill, it runs 0.4 s after you stop instead of
  waiting out the pause window.
- **Ends when *your voice* stops, even with music playing.** End of speech is decided by a voice activity
  detector ([Silero VAD](https://github.com/snakers4/silero-vad), bundled with faster-whisper), not loudness. On top of
  that, a frame only counts if it's clearly above the background measured just before you spoke. Music, TV and fans
  count as silence, and so do sung vocals, which sit at that background level. While it listens, the laptop's
  volume is ducked to 30% and then restored exactly (crash-safe). Two more safeguards: with voice match, a command
  ends after 2 s that aren't your voice, and a long command whose last 2 s contain no words ends there. "Hey Claude"
  said over ongoing music is still spotted.
- **Instant actions** with no model call (~0.2 s): open/close apps, exact volume, media keys,
  maximize/minimize, sleep, "copy that" (its last reply to your clipboard), the time and date, plus any
  **script skills** you've taught it (see below).
- **Timers, alarms and a stopwatch** with sound effects. "Set a timer for 10 minutes for pasta", "wake me up
  at 7", "set an alarm for 6:45 every weekday", "start the stopwatch", "lap", "show my timers". When one goes
  off, the pill drops down as a ring card (the time, the label, Dismiss and Snooze / +1 min) without stealing
  your keyboard, and a soft chime loops (the volume is raised to at least 35% while it rings, then put back).
  Say "Hey Claude, stop" or "snooze", or click. The dropped pill lists running timers and the next alarm; the
  chat window has a timers panel (Timers / Alarms / Stopwatch) with presets, pause, +1 min, alarm switches,
  repeat and laps.
  Snooze length, snooze on/off, ring volume and auto-quiet time are settings it can change by voice.
  Everything survives a restart. Nothing rings while the computer is asleep.
- **Tray icon and taskbar app.** Left-click the tray icon to open the chat; right-click for New conversation,
  Timers & alarms, Restart and Shut down. Pin the "Hey Claude" app to the taskbar: it opens the chat, or starts
  Hey Claude first if it's shut down. Closing the chat hides it to the tray.
- **The right model *and effort* for the job.** Plain questions go to a **Fast** session (Sonnet, low effort, web
  search only, a lean prompt: first words in about 1-2 s). Short actions go to Haiku. Screen, tasks, calendar and
  multi-step work go to Sonnet at medium effort. Research, writing, coding and planning go to Opus at high effort
  with sub-agents. Every session can search the web. Say "use Opus…" to choose. Each one is a long-running
  `claude -p` session, so there's no start-up delay, and models and efforts per tier are settings.
- **Knows what's going on.** Every request carries a one-line snapshot (time, power, running timers and alarms,
  what's open in Hey Claude, plan usage), so "add five minutes" or "turn that off" just work.
- **Says when you're offline.** With no internet it tells you within a couple of seconds, keeps the request, and
  runs it automatically when the connection is back.
- **Sees your screen when you mean it.** "this", "that page", "here" attach a screenshot of every monitor,
  taken the moment you spoke. The HUD is never in them.
- **Talks back.** [Kokoro](https://github.com/thewh1teagle/kokoro-onnx) TTS, sentence by sentence. It never
  clips the first word on Bluetooth speakers (see *How it works*). Say "Hey Claude" over it to interrupt.
- **Conversations.** Commands share context across models until 15 quiet minutes pass, or you press **New
  conversation**. A few seconds after each reply the mic stays open, so a follow-up needs no wake word.
  If it asked you a question, it waits for your answer. Short replies ("yeah", "no", "sure", "go for it",
  "proceed") always count there: they skip the noise filter's list of words Whisper invents ("yeah", "okay"),
  and voice match is lenient for a single word (too short to score reliably).
- **Memory.** `permanent.md` holds things you tell it to remember. `learned.md` is its own notes, reviewed
  automatically at the end of every conversation, including after a restart.
- **Safety first.** Claude Code's auto permission mode checks every action. Destructive or outward-facing
  actions always get a confirmation question. **Sending email, installing software and deleting are behind a code-enforced
  approval lock** (`approval_gate.py`): Send, and install commands (winget, `wsl --install`, msiexec, pip, npm…),
  are blocked unless you said or typed a clear "yes" to its question in the last 90 seconds. One yes allows one.
  **It can change its own code, but only with your yes:** the lock blocks edits to the program folder until you
  approve (one yes opens a 15-minute window), it backs up the files first, and if the new code doesn't start
  within 150 s, `relaunch.py` restores the backup and starts the old version.

### The HUD and chat window

| You do | It does |
|---|---|
| Push the mouse against the **top-center edge** of the screen | A pill slides down. Move away and it slides back up. While the internet is down it says *Offline · N requests waiting*. |
| **Hover** the pill | It grows a little to show the latest messages |
| **Click** the pill, or **tap F20** | Opens the chat window, styled like the Claude app (WebView2): the full conversation, formatted replies labeled with the exact model (*Opus 5.5*), a text box. It's a normal window: resize, maximize, snap. |
| While it works | Each tool call shows as it happens, and the reply appears word by word as it's written |
| **⌄ Used N tools** under a reply | Every tool call it made, with results and line-by-line diffs for file edits (+N −M, unchanged lines folded; thinking too, when there is any) |
| **Chats** sidebar → **Continue this chat** | Picks an old conversation back up: new messages go on its end, and every model gets it as context |
| The **model picker** next to Send | Model (Auto / Haiku / Sonnet / Opus) and effort for this conversation; back to Auto with a new one |
| **📎**, drag-and-drop or paste | Attaches files (copied to `workspace/uploads/`); it reads them |
| Click a **file path** in a reply | Opens it; right-click shows it in Explorer; hover previews images and text |
| Answer **cards** under a question | One click answers (the model adds them with `[choices: A \| B \| C]`) |
| Type and press **Enter** | Sends it (Shift+Enter for a new line, ↑ for your last message). Typed replies are shown as text (with formatting). Ask to hear it ("say it out loud", "read it to me") and it's spoken too. |
| **Hold F20**, or click the mic | Listens like you said "Hey Claude" (push-to-talk) |
| Say **"Hey Claude"** with the chat open | The text box becomes a listening panel, then your words and the reply land in the chat |
| **Stop** under "Working…" | Abandons the request. The model restarts fresh but keeps the conversation as context. |
| **New conversation** (or Ctrl+N) | Starts a new log. The old one is kept (open it from the chats sidebar), and memories and settings carry over. |
| ⋯ → theme, font, text size | Dark / Light / Match Windows, serif or sans replies; also settings (`chat_theme`, `chat_accent`, `chat_font`, `chat_font_size`) it can change by voice |
| ⋯ → **Restart / Shut down Hey Claude** | Restarts or quits the program (not the computer). Click twice to confirm; it stops anything in progress. After a shutdown it starts again at your next sign-in. |
| Drag the **pill** | Moves it anywhere. A click on the pill still opens the chat. |
| **X**, **Esc** or **F20** | Hides the chat (to the tray). |
| Click the **tray icon** or the pinned **Hey Claude** app | Opens the chat. The app also starts Hey Claude if it's shut down. |

Each message has a copy button. If the chat window can't start (no WebView2), the older built-in chat is used
instead (`"chat_window": "classic"` forces it).

When a reply leaves the mic open (a question, or the few seconds after each reply), it starts listening about
**1 second before the voice finishes** and shows it, so you can jump in at the end like in a real conversation
(`listen_early_seconds`; its own words picked up in that overlap are stripped).

### Script skills: teach it new instant commands

Say *"whenever I say 'flip a coin', answer heads or tails — make that a skill"* (or *"make that a skill"* right
after it did something useful). Claude writes a small script and a manifest into `workspace/skills/<name>/`, tests it
once, and from then on that command runs the script **directly, with no model call**. That's about as fast as the
built-in instant commands (a PowerShell skill takes ~0.3 s). The chat labels these replies **Skill: name**.

```json
{
  "name": "Screen brightness",
  "triggers": ["(?:set|change) (?:the )?brightness (?:to )?{n}(?: ?%| percent)?", "brightness {n}(?: ?%| percent)?"],
  "params": {"n": {"type": "int", "min": 0, "max": 100}},
  "script": "run.ps1",
  "args": ["{n}"],
  "reply": "[silent] Brightness {n}%.",
  "approval": false,
  "timeout": 10
}
```

**Spotify by name** ([`skills-examples/spotify-play-by-name`](skills-examples/spotify-play-by-name)): *"play Blank
Space by Taylor Swift"*, *"play my Study playlist"*, *"play the Pints With Aquinas podcast"*, *"play the album 1989"*,
*"play some Taylor Swift"*. It searches the Spotify Web API (your own playlists first) and starts the top result on the
device that's playing, otherwise on this laptop's Spotify app, which it opens if needed. Silent, with no screen clicking.
It needs Spotify Premium and a one-time setup:
1. Create a free app at [developer.spotify.com/dashboard](https://developer.spotify.com/dashboard), with redirect URI
   `http://127.0.0.1:8888/callback` and the Web API.
2. Run `run.py --setup <Client ID>`.
3. Run `run.py --login` (PKCE, no client secret).

The Client ID and the refresh token stay in local, git-ignored files.

Triggers are regular expressions matched against the whole command, and `{n}` captures a parameter (number words
like "seventy five" work too). `reply` can use `{output}` (what the script printed), or `[silent]` to just flash
"Done". Two samples ship in [`skills-examples/`](skills-examples): screen brightness and battery status. See
[`skills.py`](skills.py) for the full format.

Skills can't get around the safety rules:

- **A new or changed skill is not trusted yet.** Its first run goes through the model's own tools, so Claude Code's
  permission checks see it. Only then does it run instantly. The trust list lives outside the workspace. To trust every current skill at once after reviewing them yourself, run
  `hey_claude.py --verify-skills` (it runs none of them; skills that need approval still ask every time). Hey Claude can run it too, on *"verify all skills"*, but only after a yes to a question naming the skills; the approval lock enforces that.
- **Anything destructive or outward-facing always asks first.** A static scan forces approval for scripts that
  delete, overwrite, kill, shut down, change settings or send. The model then asks the confirmation question and
  runs the script only after a clear yes.
- **No downloaded code, no installs.** Scripts that download-and-run code or install software are disabled.
- **Timeouts and sandboxed arguments.** Each run has a timeout (default 15 s, at most 60). Spoken values are passed as
  plain arguments, never through a shell. Scripts must be `.ps1` or `.py` inside their own folder, and triggers so
  broad they'd catch every command are rejected.
- If a skill fails, the request falls back to the normal model, along with the error, so it can do the job (and
  fix the script).

### Follow-ups while it's working

While Claude is still working on something, just keep going. Say *"Hey Claude, also…"* or type in the chat, and
your follow-up is added to the **running task**: Claude Code folds a message that arrives mid-task into the same
turn, so you get one answer that covers both. Instant commands and skills still run immediately in the meantime, and
*"stop"* or *"cancel"* ends the task. (Model calls run on a worker thread, so the mic and the chat never block.)

### Voice match

Say *"Hey Claude, learn my voice"* (or use the chat's ⋯ menu) and read 5 short phrases. From then on it only
wakes for **your** voice. Roommates saying "Hey Claude", or talking in the middle of your command, are ignored silently.
It uses a [WeSpeaker](https://github.com/wenet-e2e/wespeaker) ResNet34 speaker-embedding model, running locally with
onnxruntime (~35 ms per check). Only a voiceprint is stored (256 numbers in `voiceprint.json`), never audio. It keeps
itself current from commands that matched confidently. With too little speech to judge, it falls back to the old
loudness/pitch check instead of dropping you, and F20 and the chat always work. *"Forget my voice"* turns it off.

### Heads-ups

On its own, the pill (never the voice) shows a heads-up for:
- **low battery**, at 20% and again at 10%
- **calendar events**, 10 minutes before they start
- **timed tasks**, an hour before they're due
- **all-day tasks due today**, in the morning, and those **due tomorrow**, in the evening

Low battery is checked locally. Calendar and TickTick are read once an hour by a small, read-only Sonnet session
(no built-in tools, JSON answers only), and only while the screen is on. Heads-ups wait for a quiet moment, then stay
until you move the mouse or type. They're configurable in `settings.json`: `heads_up`, `heads_up_check_minutes`,
`heads_up_battery_percent`.

### Undo

*"Undo that"* reverses the last action. Volume, media keys, window size and opening/closing apps are reversed
instantly. So are skills that ship an undo: their script prints `UNDO: <value>`, which is handed to the skill's undo
script. Anything Claude did goes back to Claude with a note on what to reverse. The approval rules don't change: if
undoing means deleting, closing something with unsaved work or sending, it asks first. Sent messages can't be unsent.

### Session memory

When a conversation ends, the same review that updates learned memory also adds a line to
`workspace/memory/sessions.md`: what you were working on and what's still unfinished. That file is loaded into every
new conversation, so *"what was I working on?"* or *"where did we leave off?"* just works, even days later.

### On battery

The always-on wake word only runs while plugged in or docked, to save power. Everything else still works on
battery: the HUD, the chat, typing, and **holding F20 to talk**. The mic opens just for that command and its
reply, then closes again.

---

## Requirements

- Windows 10/11 (uses Win32 APIs directly; no extra Windows packages)
- Python 3.11
- [Claude Code](https://docs.claude.com/en/docs/claude-code) installed with the native installer
  (`%USERPROFILE%\.local\bin\claude.exe`) and signed in
- A microphone. An F20 key is optional (many mice and macro pads can send it).

## Install

Or let Claude Code do it: copy [`installer-skill/install-hey-claude`](installer-skill/install-hey-claude) into
`%USERPROFILE%\.claude\skills\` and ask Claude to install Hey Claude. It asks before every download.

```powershell
git clone https://github.com/shawnm07/Hey-Claude.git
cd Hey-Claude
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

**Speech models** (download once into `models\`, about 600 MB):

```powershell
.\.venv\Scripts\python.exe -c "from faster_whisper import WhisperModel as W; [W(m, device='cpu', compute_type='int8', download_root='models') for m in ('small.en','tiny.en')]"
```

**Optional, NVIDIA GPU** (much faster, more accurate recognition while plugged in; about 1.6 GB of CUDA
libraries plus a 1.6 GB model). Without these it simply stays on the CPU:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-gpu.txt
.\.venv\Scripts\python.exe -c "from faster_whisper.utils import download_model as d; d('large-v3-turbo', cache_dir='models')"
```

**Voice:** download `kokoro-v1.0.int8.onnx` and `voices-v1.0.bin` from the
[kokoro-onnx releases](https://github.com/thewh1teagle/kokoro-onnx/releases) (model files v1.0) into `voice\`.

**Voice match (optional):** download `voxceleb_resnet34_LM.onnx` (26.5 MB) from
[Wespeaker/wespeaker-voxceleb-resnet34-LM](https://huggingface.co/Wespeaker/wespeaker-voxceleb-resnet34-LM) into
`voice\speaker\`. Without it, everything else works and voice match is simply unavailable.

**Try it:**

```powershell
.\.venv\Scripts\python.exe hey_claude.py --say "Hello, I'm Claude."   # test the voice
.\.venv\Scripts\python.exe hey_claude.py --debug                      # run with a console, logging every phrase
```

**Start it at sign-in** (no console window):

```powershell
$dir = (Get-Location).Path
$action = New-ScheduledTaskAction -Execute "$dir\.venv\Scripts\pythonw.exe" -Argument "`"$dir\hey_claude.py`"" -WorkingDirectory $dir
Register-ScheduledTask -TaskName "Hey Claude" -Action $action -Trigger (New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME)
```

**Taskbar app (optional):** build the small launcher and add it to the Start menu, then right-click
**Hey Claude** in the Start menu → **Pin to taskbar** (Windows doesn't let programs pin themselves):

```powershell
powershell -ExecutionPolicy Bypass -File launcheruild.ps1
```

## Make it yours

On first run Hey Claude creates its private workspace files, which are git-ignored and never leave your computer:

| File | What it is |
|---|---|
| `workspace/CLAUDE.md` | Instructions for the assistant, created from `CLAUDE.example.md`. Add your task app, lists, school or work context, and helper scripts here. |
| `workspace/instructions.md` | Tone and habits ("be more concise"). It can change this itself when you ask. |
| `workspace/memory/` | `permanent.md` (what you told it to remember), `learned.md` (its own notes), `about-user.md` (your profile), `sessions.md` (what you've been working on) |
| `workspace/settings.json` | Models per tier, effort, voice, timings, `chat_hud`. It can edit this by voice ("use Sonnet for simple stuff"). |
| `workspace/conversations/` | One JSON-lines log per conversation, append-only |
| `workspace/skills/` | Your script skills (starts with the samples) |

It may change its settings, instructions and memory by voice. It edits its own code only after you say yes
to the exact change: it backs up first, restarts itself, and rolls back automatically if it doesn't start.

Set `"chat_hud": false` in `settings.json` (then restart) to go back to the plain status pill with no chat window.

## How it works

```
mic ─► energy gate ─► tiny.en: "Hey Claude"? ─► Whisper transcribes ──► false-wake filter
                                                                            │
     typed in the chat / F20 hold ─────────────────────────────────────────┤
                                                                            ▼
                         instant local action ◄── router ──► warm Claude Code session
                                                              (Haiku / Sonnet / Opus,
                                                               stream-json over stdin)
                                                                            │
          HUD: pill + chat window (Tk) ◄── reply ──► Kokoro TTS ─► speaker
```

A few details that took some figuring out:

- **No clipped first words on Bluetooth speakers.** Many speakers mute their amplifier on pure digital silence
  and take about half a second to wake. So "silence" is an inaudible 20 Hz tone at -40 dBFS, and the speaker is
  woken the moment you say "Hey Claude", while Claude is still thinking.
- **No choppy voice.** Task Scheduler starts programs at below-normal priority. Hey Claude raises itself to
  normal and runs playback on an MMCSS "Pro Audio" thread with a 0.4 s buffer.
- **The HUD never steals focus** (`WS_EX_NOACTIVATE`) until you open the chat. Closing the chat gives focus
  back to the window you were in. F20 uses `RegisterHotKey` plus key-state polling for hold detection, not a
  global keyboard hook, so typing elsewhere is never slowed down.
- **Screenshots never include the HUD.** The pill and chat window are permanently excluded from screen capture
  with `SetWindowDisplayAffinity(WDA_EXCLUDEFROMCAPTURE)`. That covers the screen context sent with a command, the
  separate `--screens` process the model runs, and other capture tools. They stay fully visible on your monitor.

### Files

| File | |
|---|---|
| `hey_claude.py` | Listener, wake word, routing, Claude sessions, voice, local actions |
| `hud.py` | The status pill (and the classic Tk chat); bridges the pill, tray and F20 to the chat window |
| `webchat.py` | Starts the chat window process and talks to it (local socket with a random key); restarts it if it dies |
| `chat_window.py` | The chat window process (pywebview + WebView2): native frame, hidden from capture, files, uploads |
| `chatui/` | The chat's HTML, CSS and JavaScript (own markdown renderer, no CDN, works offline) |
| `chatlog.py` | Append-only conversation logs |
| `skills.py` | Script skills: manifests, trigger matching, safety scan, runner, undo |
| `voiceid.py` | Voice match: Kaldi-style filterbank + WeSpeaker embeddings, enrollment, adaptation |
| `headsup.py` | Proactive heads-ups: battery, calendar events, due tasks |
| `audioduck.py` | Turns the laptop's volume down while listening, restores it exactly (crash-safe) |
| `skills-examples/` | Sample skills, copied to `workspace/skills/` on first run |
| `relaunch.py` | Starts Hey Claude again after *Restart Hey Claude*; rolls back a self-edit that doesn't start |
| `tray.py` | The notification-area icon and its menu |
| `clock.py` | Timers, alarms and stopwatch: state, voice phrases, synthesized sounds, a command line |
| `clock_engine.py` | Decides when timers and alarms ring, plays the chime, keeps the volume audible; the pill shows its ring card |
| `chatui/clock.js` | The timers / alarms / stopwatch panel inside the chat window |
| `launcher/` | `HeyClaude.exe` source (C#), its icon, and `build.ps1` (compiles it, adds the Start-menu shortcut) |
| `approval_gate.py` | Claude Code `PreToolUse` hook that enforces the approval lock (email Send, installs, self-edits) |
| `tools/` | Gmail compose / send helpers (browser only; no email API access) |
| `workspace/CLAUDE.example.md` | Template for the assistant's instructions |

## Privacy

- Audio is never saved or uploaded. Only the text after the wake word (or what you type) goes to Claude, plus
  screenshots when your command refers to the screen.
- Conversations, memory, settings and screenshots stay in `workspace/` on your machine and are git-ignored.
- All connectors and MCP servers are off for its Claude sessions, so calendar and task-app features don't work.

## Troubleshooting

- Everything is logged to `hey-claude.log` next to the script.
- "Claude Code isn't signed in": run `claude` once in a terminal and sign in.
- No pill when you push the mouse to the top edge: it only triggers in the middle of the **primary** screen's
  top edge, with no mouse button held.
- F20 does nothing: another app may already own F20. Check the log for "F20 hotkey unavailable".

## License

[MIT](LICENSE): use it, change it, share it. Just keep the copyright notice.
