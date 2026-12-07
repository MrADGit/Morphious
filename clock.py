"""
Hey Claude's timers, alarms and stopwatch: the state, the voice phrases, the sounds, and a command line.

State lives in workspace/clock.json, so timers and alarms survive a restart. Anything may change it (the
voice commands in the listener, the timers panel in the chat window via ui_op(), or this file run from the
command line by Claude); the clock engine (clock_engine.py, in the listener) re-reads it when it changes,
decides when things ring, plays the sounds, and shows the ring card in the pill.

Command line (for Claude, when a request doesn't match the instant phrases):
    python clock.py "set a timer for 10 minutes for pasta"     any phrase handle_voice() understands
    python clock.py list                                        everything that's set, in one sentence
It prints the reply sentence (exit code 1 if the phrase wasn't understood).
"""
import json
import math
import os
import re
import sys
import time
import uuid
from datetime import datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
STATE_FILE = HERE / "workspace" / "clock.json"
SOUND_DIR = HERE / "sounds"
LOCK_FILE = STATE_FILE.with_suffix(".lock")
RING_LIMIT_S = 5 * 60            # defaults; settings.json may change them (ring_quiet_after_minutes,
MISSED_AFTER_S = 30 * 60         # an alarm more than this late (laptop asleep) is reported missed, not rung
SNOOZE_S = 5 * 60                #   snooze_minutes, snooze_enabled, ring_min_volume): see cfg()
POMODORO_S = 25 * 60

try:
    from skills import parse_number
except Exception:                 # (run from elsewhere) digits only
    def parse_number(s):
        try:
            return float(s) if "." in str(s) else int(s)
        except ValueError:
            return None


# ================================================================= settings (workspace/settings.json)

_CFG = {"mtime": None, "data": {}}


def cfg(key, default):
    """A clock setting from settings.json (Hey Claude can change these by voice), re-read when it changes."""
    path = HERE / "workspace" / "settings.json"
    try:
        mt = path.stat().st_mtime
        if mt != _CFG["mtime"]:
            _CFG["data"], _CFG["mtime"] = json.loads(path.read_text(encoding="utf-8")), mt
    except Exception:
        pass
    v = _CFG["data"].get(key, default)
    return v if isinstance(v, type(default)) or (isinstance(default, float) and isinstance(v, int)) else default


def snooze_s():
    return max(60, int(float(cfg("snooze_minutes", 5)) * 60))


def snooze_on():
    return bool(cfg("snooze_enabled", True))


def ring_limit_s():
    return max(60, int(float(cfg("ring_quiet_after_minutes", 5)) * 60))


def ring_min_volume():
    return max(0, min(100, int(cfg("ring_min_volume", 35))))


# ================================================================= state

def _empty():
    return {"timers": [], "alarms": [], "stopwatch": {"start": None, "acc": 0.0, "laps": []}, "show": None}


def load():
    try:
        s = json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except Exception:
        return _empty()
    base = _empty()
    base.update({k: v for k, v in s.items() if k in base})
    return base


def _save(state):
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = STATE_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=1), encoding="utf-8")
    os.replace(tmp, STATE_FILE)


def edit(fn):
    """Change the state under a lock file (the window, the listener and the command line may all write)."""
    end = time.time() + 3
    fd = None
    while fd is None:
        try:
            fd = os.open(LOCK_FILE, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            try:
                if time.time() - LOCK_FILE.stat().st_mtime > 5:        # left behind by a crash
                    LOCK_FILE.unlink(missing_ok=True)
                    continue
            except FileNotFoundError:
                continue
            if time.time() > end:
                break                                                   # write anyway rather than lose it
            time.sleep(0.02)
    try:
        state = load()
        result = fn(state)
        _save(state)
        return result
    finally:
        if fd is not None:
            os.close(fd)
            LOCK_FILE.unlink(missing_ok=True)


def _id():
    return uuid.uuid4().hex[:8]


# ================================================================= words <-> numbers and times

UNITS = {"h": 3600, "hr": 3600, "hrs": 3600, "hour": 3600, "hours": 3600, "m": 60, "min": 60, "mins": 60,
         "minute": 60, "minutes": 60, "s": 1, "sec": 1, "secs": 1, "second": 1, "seconds": 1}
_UNIT_RE = r"(hours?|hrs?|minutes?|mins?|seconds?|secs?|h|m|s)"


def _num(words):
    n = parse_number(words)
    if n is None and " " in words.strip():
        return None
    return n


def parse_duration(text):
    """'10 minutes', '1 hour 30 minutes', 'an hour and a half', 'half an hour', '90 seconds', '25 min',
    '1h30m', '12:30' (minutes:seconds), '12' (minutes) -> seconds, else None. The whole text must be a duration."""
    s = " " + text.lower().strip().replace("-", " ") + " "
    m = re.fullmatch(r"\s*(\d{1,3}):(\d{2})\s*", s)
    if m:
        return int(m.group(1)) * 60 + int(m.group(2))
    if re.fullmatch(r"\s*\d+(?:\.\d+)?\s*", s):
        return float(s) * 60
    if _num(s.strip()) is not None:                                     # "ten" -> minutes
        return float(_num(s.strip())) * 60
    s = re.sub(r"(\d)([a-z])", r"\1 \2", s)                            # 1h30m -> 1 h 30 m
    s = re.sub(r"([a-z])(\d)", r"\1 \2", s)
    s = re.sub(r"\bhalf an? hour\b", "30 minutes", s)
    s = re.sub(r"\bhalf a minute\b", "30 seconds", s)
    s = re.sub(r"\b(?:a )?quarter (?:of an |an )?hour\b", "15 minutes", s)
    s = re.sub(r"\ban? (hour|minute|second) and a half\b", r"1.5 \1s", s)
    s = re.sub(r"\b(\w+(?: \w+)?) and a half (hours?|minutes?|seconds?)\b",
               lambda m: f"{(_num(m.group(1)) or 0) + 0.5} {m.group(2)}" if _num(m.group(1)) is not None else m.group(0), s)
    s = re.sub(r"\ban? (hour|minute|second)\b", r"1 \1", s)
    total, used = 0.0, []
    for m in re.finditer(r"(\d+(?:\.\d+)?|[a-z]+(?:[ -][a-z]+)?)\s*" + _UNIT_RE + r"\b", s):
        words, unit = m.group(1), m.group(2)
        n = _num(words)
        start = m.start()
        if n is None and (" " in words or "-" in words):             # "for twenty" -> just "twenty"
            last = re.split(r"[ -]", words)[-1]
            n = _num(last)
            start = m.start() + len(words) - len(last)
        if n is None:
            return None
        total += float(n) * UNITS[unit]
        used.append((start, m.end()))
    if not used:
        return None
    rest = s
    for a, b in reversed(used):
        rest = rest[:a] + " " + rest[b:]
    if re.sub(r"\b(?:and|,)\b|[ ,]", "", rest):                       # something we didn't understand
        return None
    return total if total > 0 else None


def fmt_duration(sec, short=False):
    sec = int(round(sec))
    h, rem = divmod(sec, 3600)
    m, s = divmod(rem, 60)
    if short:
        return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"
    parts = []
    if h:
        parts.append(f"{h} hour" + ("s" if h != 1 else ""))
    if m:
        parts.append(f"{m} minute" + ("s" if m != 1 else ""))
    if s and not h:
        parts.append(f"{s} second" + ("s" if s != 1 else ""))
    return " and ".join(parts) if parts else "0 seconds"


def fmt_clock(h, m):
    return f"{(h % 12) or 12}:{m:02d} {'AM' if h < 12 else 'PM'}"


def day_word(ts):
    d = datetime.fromtimestamp(ts).date()
    today = datetime.now().date()
    if d == today:
        return "today"
    if d == today + timedelta(days=1):
        return "tomorrow"
    return datetime.fromtimestamp(ts).strftime("%A")


_HOURWORDS = {w: i for i, w in enumerate(["zero", "one", "two", "three", "four", "five", "six", "seven", "eight",
                                          "nine", "ten", "eleven", "twelve"])}


def parse_time(text, prefer_am=False):
    """'7', '7:30', '7 30', '0730', 'seven thirty', '7 am', '7:30 p.m.', 'noon', 'midnight', 'half past 7',
    'quarter to 8', '6:45 in the morning', '19:00' -> (hour 0-23, minute) as the next time it comes up."""
    s = text.lower().strip()
    s = re.sub(r"\b([ap])\.?\s?m\b\.?", r"\1m", s)                      # a.m. / a m -> am
    s = re.sub(r"\bo'?clock\b", "", s)
    ap = None
    if re.search(r"\b(?:am|in the morning|this morning|tomorrow morning)\b", s):
        ap = "am"
    elif re.search(r"\b(?:pm|in the (?:afternoon|evening)|this (?:afternoon|evening)|tonight|at night)\b", s):
        ap = "pm"
    s = re.sub(r"\b(?:am|pm|in the (?:morning|afternoon|evening)|this (?:morning|afternoon|evening)|tonight|"
               r"at night|today|tomorrow(?: morning)?)\b", " ", s).strip()
    s = re.sub(r"\s+", " ", s)
    if s in ("noon", "midday"):
        return 12, 0
    if s == "midnight":
        return 0, 0
    h = mi = None
    m = re.fullmatch(r"(\d{1,2})(?:[:. ](\d{2}))?", s) or re.fullmatch(r"(\d{1,2})(\d{2})", s)
    if m:
        h, mi = int(m.group(1)), int(m.group(2) or 0)
    else:
        m = re.fullmatch(r"(half|quarter|\w+(?: \w+)?) (past|after|to|till|before) (\w+)", s)
        if m and m.group(3) in _HOURWORDS or (m and m.group(3).isdigit()):
            base = _HOURWORDS.get(m.group(3), None) if not m.group(3).isdigit() else int(m.group(3))
            amount = 30 if m.group(1) == "half" else 15 if m.group(1) == "quarter" else _num(m.group(1))
            if base is None or amount is None:
                return None
            h, mi = (base, amount) if m.group(2) in ("past", "after") else ((base - 1) % 24, 60 - amount)
        else:
            words = s.split()
            if words and words[0] in _HOURWORDS:
                h = _HOURWORDS[words[0]]
                rest = " ".join(words[1:]).replace("oh ", "")
                mi = 0 if not rest else _num(rest)
                if mi is None:
                    return None
    if h is None or not (0 <= h <= 23) or not (0 <= mi <= 59):
        return None
    if h > 12 or h == 0:                                                # 24-hour time: as said
        return h, mi
    if ap == "am":
        return h % 12, mi
    if ap == "pm":
        return h % 12 + 12, mi
    if prefer_am:
        return h % 12, mi
    now = datetime.now()                                                # ambiguous: whichever comes first
    cands = [(h % 12, mi), (h % 12 + 12, mi)]
    return min(cands, key=lambda hm: _next_at(hm[0], hm[1], "once", now) - now.timestamp())


def _next_at(h, m, repeat, after=None):
    after = after or datetime.now()
    t = after.replace(hour=h, minute=m, second=0, microsecond=0)
    if t <= after:
        t += timedelta(days=1)
    if repeat == "weekdays":
        while t.weekday() >= 5:
            t += timedelta(days=1)
    return t.timestamp()


# ================================================================= actions (any process)

def timer_left(t, now=None):
    now = now or time.time()
    if t.get("ends") is None:
        return max(0.0, t.get("left", 0.0))
    return max(0.0, t["ends"] - now)


def add_timer(seconds, label=""):
    t = {"id": _id(), "label": label.strip()[:40], "duration": float(seconds), "ends": time.time() + seconds,
         "left": None, "ringing": None, "created": time.time()}
    edit(lambda s: s["timers"].append(t))
    return t


def _pick(items, spec, key):
    """The item a phrase means: by label (or time text), else the only / most recent one."""
    spec = (spec or "").strip()
    if spec:
        hits = [i for i in items if spec in key(i).lower()]
        return hits
    return items


def add_alarm(h, m, label="", repeat="once"):
    a = {"id": _id(), "hour": h, "minute": m, "label": label.strip()[:40], "repeat": repeat, "enabled": True,
         "next": _next_at(h, m, repeat), "ringing": None, "snoozed": None}
    edit(lambda s: s["alarms"].append(a))
    return a


def alarm_due(a):
    return a["snoozed"] if a.get("snoozed") else a["next"]


def stopwatch_elapsed(sw, now=None):
    return sw["acc"] + ((now or time.time()) - sw["start"] if sw.get("start") else 0.0)


def ringing(state=None):
    state = state or load()
    return ([("timer", t) for t in state["timers"] if t.get("ringing")]
            + [("alarm", a) for a in state["alarms"] if a.get("ringing")])


def dismiss(item_id=None):
    """Silence what's ringing (one item, or everything). Rung timers go away; alarms move to their next day."""
    def fn(s):
        n = 0
        for t in list(s["timers"]):
            if t.get("ringing") and item_id in (None, t["id"]):
                s["timers"].remove(t); n += 1
        for a in list(s["alarms"]):
            if a.get("ringing") and item_id in (None, a["id"]):
                _alarm_done(s, a); n += 1
        return n
    return edit(fn)


def _alarm_done(s, a):
    a["ringing"], a["snoozed"] = None, None
    if a["repeat"] == "once":
        s["alarms"].remove(a)
    else:
        a["next"] = _next_at(a["hour"], a["minute"], a["repeat"])


def snooze(seconds=None, item_id=None):
    """Ringing alarms ring again in `seconds`; ringing timers get that much more time."""
    seconds = seconds or snooze_s()

    def fn(s):
        n = 0
        for t in s["timers"]:
            if t.get("ringing") and item_id in (None, t["id"]):
                t["ringing"], t["ends"], t["left"] = None, time.time() + seconds, None
                t["duration"] = seconds; n += 1
        for a in s["alarms"]:
            if a.get("ringing") and item_id in (None, a["id"]):
                a["ringing"], a["snoozed"] = None, time.time() + seconds; n += 1
        return n
    return edit(fn)


def request_show(tab="timers"):
    """Open the timers / alarms / stopwatch panel (in the chat window) on this tab. The clock engine in the
    listener (clock_engine.py) notices the change and opens it."""
    edit(lambda s: s.__setitem__("show", {"t": time.time(), "tab": tab}))


def ui_op(op, a=None):
    """One button in the timers panel (chat window). -> {"ok": bool, "error": str?}. Plays the click sounds."""
    a = a or {}
    iid = a.get("id")
    sound = None
    if op == "timer_add":
        sec = int(a.get("seconds") or 0) or parse_duration(str(a.get("text") or ""))
        if not sec or sec <= 0:
            return {"ok": False, "error": "duration"}
        add_timer(sec, str(a.get("label") or "").strip().capitalize())
        sound = "set"
    elif op == "alarm_add":
        rep = a.get("repeat") if a.get("repeat") in ("once", "daily", "weekdays") else "once"
        hm = parse_time(str(a.get("text") or ""), prefer_am=rep != "once")
        if hm is None:
            return {"ok": False, "error": "time"}
        add_alarm(hm[0], hm[1], str(a.get("label") or "").strip().capitalize(), rep)
        sound = "set"
    elif op in ("timer_toggle", "timer_plus", "timer_remove"):
        def fn(s):
            for t in list(s["timers"]):
                if t["id"] != iid:
                    continue
                if op == "timer_toggle":
                    if t["ends"] is None:
                        t["ends"], t["left"] = time.time() + (t.get("left") or 0), None
                    else:
                        t["left"], t["ends"] = timer_left(t), None
                elif op == "timer_plus":
                    if t["ends"] is None:
                        t["left"] = (t.get("left") or 0) + 60
                    else:
                        t["ends"] += 60
                    t["duration"] += 60
                else:
                    s["timers"].remove(t)
        edit(fn)
    elif op in ("alarm_toggle", "alarm_remove", "alarm_repeat"):
        def fn(s):
            for al in list(s["alarms"]):
                if al["id"] != iid:
                    continue
                if op == "alarm_toggle":
                    al["enabled"], al["snoozed"] = not al["enabled"], None
                    if al["enabled"]:
                        al["next"] = _next_at(al["hour"], al["minute"], al["repeat"])
                elif op == "alarm_repeat":
                    order = ["once", "daily", "weekdays"]
                    al["repeat"] = order[(order.index(al.get("repeat", "once")) + 1) % 3]
                    al["next"] = _next_at(al["hour"], al["minute"], al["repeat"])
                else:
                    s["alarms"].remove(al)
        edit(fn)
    elif op == "sw_toggle":
        def fn(s):
            sw = s["stopwatch"]
            if sw.get("start"):
                sw["acc"], sw["start"] = stopwatch_elapsed(sw), None
                return "stop"
            sw["start"] = time.time()
            return "start"
        sound = edit(fn)
    elif op == "sw_lap":
        def fn(s):
            sw = s["stopwatch"]
            if sw.get("start"):
                sw["laps"].append(stopwatch_elapsed(sw))
                return True
        sound = "lap" if edit(fn) else None
    elif op == "sw_reset":
        edit(lambda s: s.__setitem__("stopwatch", {"start": None, "acc": 0.0, "laps": []}))
    elif op == "dismiss":
        dismiss(iid)
    elif op == "more":
        return {"ok": bool(ring_more(iid))}
    else:
        return {"ok": False, "error": f"unknown op {op!r}"}
    if sound:
        play(sound)
    return {"ok": True}


def ring_more(item_id=None):
    """The ring card's second button: snooze an alarm (if snooze is on), +1 minute for a timer."""
    ring = [(k, i) for k, i in ringing() if item_id in (None, i["id"])]
    if not ring:
        return 0
    alarm = any(k == "alarm" for k, _ in ring)
    if alarm and not snooze_on():
        return 0
    return snooze(snooze_s() if alarm else 60, item_id)


def snapshot():
    """Everything the timers panel shows, with the clock settings it needs."""
    s = load()
    s.pop("show", None)
    s["now"] = time.time()
    s["cfg"] = {"snooze_on": snooze_on(), "snooze_min": snooze_s() // 60}
    for a in s["alarms"]:
        a["due"] = alarm_due(a)
        a["when"] = ({"daily": "Every day", "weekdays": "Weekdays"}.get(a["repeat"])
                     or (day_word(alarm_due(a)).capitalize() if a["enabled"] else "Off"))
        a["time"] = fmt_clock(a["hour"], a["minute"])
    return s


def describe(state=None):
    """One or two sentences: what's set right now."""
    state = state or load()
    parts = []
    for t in sorted(state["timers"], key=timer_left):
        name = f"the {t['label'].lower()} timer" if t["label"] else "a timer"
        if t.get("ringing"):
            parts.append(f"{name} is ringing")
        else:
            parts.append(f"{name} has {fmt_duration(timer_left(t))} left" + (" (paused)" if t["ends"] is None else ""))
    for a in sorted(state["alarms"], key=alarm_due):
        if a["enabled"]:
            when = {"daily": "every day", "weekdays": "on weekdays"}.get(a["repeat"], day_word(alarm_due(a)))
            parts.append(f"an alarm at {fmt_clock(a['hour'], a['minute'])} {when}"
                         + (f" for {a['label'].lower()}" if a["label"] else ""))
    sw = state["stopwatch"]
    if sw.get("start") or sw.get("acc"):
        parts.append(f"the stopwatch is at {fmt_duration(stopwatch_elapsed(sw))}"
                     + ("" if sw.get("start") else " (stopped)"))
    if not parts:
        return "You don't have any timers or alarms set."
    text = "; ".join(parts)
    return text[0].upper() + text[1:] + "."


# ================================================================= voice phrases

_LABEL = r"(?: (?:for|called|named|labeled|labelled) (?:the |my )?(?P<label>[a-z0-9' ]{1,40}?))?"
_REPEAT = r"(?P<rep> (?:every day|everyday|daily|every morning|every weekday|on weekdays|weekdays))?"
_TIMER_WORD = r"(?:timer|countdown)"
RINGING_STOP_RE = re.compile(
    r"(?:stop|stop it|stop that|stop the (?:alarm|timer|ringing|sound|noise)|dismiss(?: it| the (?:alarm|timer))?|"
    r"turn (?:it|that|the (?:alarm|timer)) off|turn off (?:the )?(?:alarm|timer)|cancel(?: it)?|"
    r"ok(?:ay)?|i'?m up|i'?m awake|shut up|be quiet|quiet|silence|enough|thanks?|thank you|got it|done|"
    r"(?:that'?s|i'?m) done)")
RINGING_MORE_RE = re.compile(r"(?:snooze(?: it| the alarm)?|(?:give me |add )?(?:one )?more minutes?|"
                             r"(?:add|give me) (?:a|one|another) minute)(?: (?:for|by) (?P<dur>.+))?")


def handle_ringing(c):
    """While something is ringing, 'stop' / 'dismiss' / 'snooze' go to it first. -> reply or None."""
    if not ringing():
        return None
    if RINGING_STOP_RE.fullmatch(c):
        dismiss()
        return "[silent] Dismissed."
    m = RINGING_MORE_RE.fullmatch(c)
    if m:
        sec = parse_duration(m.group("dur")) if m.group("dur") else None
        if "snooze" in c and not snooze_on() and any(k == "alarm" for k, _ in ringing()):
            return "Snooze is turned off in your settings. Say stop to dismiss it."
        if sec is None:
            sec = snooze_s() if "snooze" in c else 60
        snooze(sec)
        return f"Okay, {fmt_duration(sec)} more."
    return None


def handle_voice(c):
    """The instant timer / alarm / stopwatch phrases. `c` is the normalized command (lowercase, no "please",
    no trailing punctuation). -> spoken reply, or None if it isn't one of these."""
    c = re.sub(r"\s+", " ", c.lower().strip())
    c = re.sub(r"^(?:hey claude,? )?(?:can you |could you |please |i want (?:you )?to |i'?d like (?:you )?to )+", "", c)
    c = re.sub(r"\b([ap])\.\s?m\b\.?", r"\1m", c)

    # ---- show the timers panel (in the chat window)
    m = re.fullmatch(r"(?:show|open|bring up|pull up|go to)(?: me)? (?:my |the |all my |all )?"
                     r"(timers?|alarms?|stopwatch|clock window|timer window|alarm window)", c)
    if m:
        tab = "alarms" if "alarm" in m.group(1) else "stopwatch" if "stop" in m.group(1) else "timers"
        request_show(tab)
        return "[silent] Opened your " + tab + "."

    # ---- timers
    m = re.fullmatch(r"(?:start|begin|set|do|let'?s do) (?:a |an |the |my )?(?:pomodoro|focus timer|focus session|"
                     r"study timer|study session)(?: timer)?(?: for (?P<dur>.+))?|pomodoro", c)
    if m:
        sec = parse_duration(m.group("dur")) if m and m.group("dur") else POMODORO_S
        if sec is None:
            return None
        add_timer(sec, "Focus")
        return f"Focus timer set for {fmt_duration(sec)}."
    for rx in (r"(?:set|start|make|create|put on|give me|add|begin)? ?(?:a |an |the |my )?(?:new )?" + _TIMER_WORD
               + r" (?:for|of|to) (?P<dur>.+?)" + _LABEL,
               r"(?:set|start|make|create|put on|give me|add|begin)? ?(?:a |an |the |my )?(?:new )?(?P<dur>.+?)(?:-| )"
               + _TIMER_WORD + _LABEL,
               _TIMER_WORD + r" (?P<dur>.+?)" + _LABEL,
               r"count ?down (?:from )?(?P<dur>.+?)" + _LABEL):
        m = re.fullmatch(rx, c)
        if m:
            sec = parse_duration(m.group("dur"))
            if sec is None or sec > 24 * 3600:
                continue
            label = (m.group("label") or "").strip()
            add_timer(sec, label.capitalize())
            return (f"{label.capitalize()} timer" if label else "Timer") + f" set for {fmt_duration(sec)}."
    if re.fullmatch(r"(?:how much time|how long)(?: is| do i have| have i got)? (?:left|remaining)(?: on (?:my |the )?"
                    r"(?:[a-z ]+ )?(?:timers?|stopwatch))?|(?:what'?s|check)(?: on)? (?:my |the )?timers?|"
                    r"time left|how long left|(?:what|which) timers? (?:do i have|are (?:set|running))", c):
        return describe()
    m = re.fullmatch(r"(pause|stop|resume|continue|unpause|cancel|delete|remove|clear|end|kill|turn off)(?: (?:my|the|all|all "
                     r"the|all my|both))?(?: (?P<label>[a-z0-9' ]+?))? timers?", c)
    if m:
        return _timer_cmd(m.group(1), (m.group("label") or "").strip(), all_=bool(re.search(r"\b(?:all|both)\b", c)))
    m = re.fullmatch(r"(?:add|put|give(?: me)?) (?P<dur>.+?) (?:more )?(?:to|on) (?:the |my )?(?:(?P<label>[a-z0-9' ]+?) )?timer", c)
    if m and parse_duration(m.group("dur")):
        return _timer_cmd("add", (m.group("label") or "").strip(), seconds=parse_duration(m.group("dur")))

    # ---- alarms
    m = (re.fullmatch(r"(?:set|make|create|add|put)? ?(?:an |a |my |the )?(?:new )?alarm (?:for|at|to) (?P<t>.+?)"
                      + _LABEL + _REPEAT, c)
         or re.fullmatch(r"(?:set|make|create|add)? ?(?:an |a )?(?P<t>.+?) alarm" + _LABEL + _REPEAT, c)
         or re.fullmatch(r"wake me(?: up)? (?:at|by) (?P<t>.+?)" + _LABEL + _REPEAT, c))
    if m:
        rep = m.group("rep") or ""
        hm = parse_time(m.group("t"), prefer_am=c.startswith("wake me") or bool(rep))
    if m and hm is not None:
        repeat = "weekdays" if "weekday" in rep else "daily" if rep.strip() else "once"
        label = (m.group("label") or "").strip().capitalize()
        a = add_alarm(hm[0], hm[1], label, repeat)
        when = {"daily": "every day", "weekdays": "on weekdays"}.get(repeat, day_word(a["next"]))
        return f"Alarm set for {fmt_clock(*hm)} {when}" + (f" for {label.lower()}." if label else ".")
    m = re.fullmatch(r"(cancel|delete|remove|clear|turn off|disable|stop|get rid of)(?: (?:my|the|all|all the|all my|both))?"
                     r"(?: (?P<spec>[a-z0-9:' ]+?))? alarms?(?: (?:for|at) (?P<spec2>[a-z0-9:' ]+))?", c)
    if m:
        return _alarm_cancel((m.group("spec") or m.group("spec2") or "").strip(),
                             all_=bool(re.search(r"\b(?:all|both)\b", c)))
    if re.fullmatch(r"(?:what|which) alarms?(?: do i have| have i got| are set)?(?: set)?|(?:list|check)(?: my| all)? alarms|"
                    r"do i have (?:any )?alarms?(?: set)?|(?:what time is|when is) my alarm(?: set for)?", c):
        st = load()
        if not [a for a in st["alarms"] if a["enabled"]]:
            return "You don't have any alarms set."
        return describe({**st, "timers": [], "stopwatch": {"start": None, "acc": 0, "laps": []}})

    # ---- stopwatch
    if re.fullmatch(r"(?:start|begin|resume|restart|continue|run|go)(?: a| the| my| new)? stopwatch|stopwatch(?: start| go)?", c):
        def fn(s):
            sw = s["stopwatch"]
            if not sw.get("start"):
                sw["start"] = time.time()
            s["show"] = {"t": time.time(), "tab": "stopwatch"}
        edit(fn)
        return "[silent] Stopwatch started."
    if re.fullmatch(r"(?:stop|pause|end|halt|freeze) (?:the |my )?stopwatch", c):
        def fn(s):
            sw = s["stopwatch"]
            if sw.get("start"):
                sw["acc"] = stopwatch_elapsed(sw); sw["start"] = None
            return sw["acc"]
        return f"Stopped at {fmt_duration(edit(fn))}. [keep]"
    if re.fullmatch(r"(?:reset|clear|zero) (?:the |my )?stopwatch", c):
        edit(lambda s: s.__setitem__("stopwatch", {"start": None, "acc": 0.0, "laps": []}))
        return "[silent] Stopwatch reset."
    if re.fullmatch(r"(?:take a |mark a |new |add a )?lap", c):
        def fn(s):
            sw = s["stopwatch"]
            if not sw.get("start"):
                return None
            sw["laps"].append(stopwatch_elapsed(sw))
            return len(sw["laps"])
        n = edit(fn)
        return f"[silent] Lap {n}." if n else "The stopwatch isn't running."
    if re.fullmatch(r"(?:what'?s|check|how long(?: has| is)?)(?: on)? (?:the |my )?stopwatch(?: at| been (?:going|running))?", c):
        sw = load()["stopwatch"]
        if not (sw.get("start") or sw.get("acc")):
            return "The stopwatch isn't running."
        return f"The stopwatch is at {fmt_duration(stopwatch_elapsed(sw))}. [keep]"
    return None


def _timer_cmd(verb, label, all_=False, seconds=60):
    st = load()
    if not st["timers"]:
        return "You don't have any timers running."
    hits = _pick(st["timers"], label, lambda t: t["label"])
    if not hits:
        return f"I couldn't find a {label} timer."
    if verb == "pause":
        hits = [t for t in hits if t["ends"] is not None] or hits
        if label == "" and len(hits) > 1 and not all_:
            hits = [min(hits, key=timer_left)]
    elif verb in ("resume", "continue", "unpause"):
        hits = [t for t in hits if t["ends"] is None] or hits
    ids = {t["id"] for t in (hits if all_ or len(hits) == 1 or verb not in ("cancel", "stop", "delete", "remove", "end", "kill", "clear", "turn off") else [min(hits, key=timer_left)])}

    def fn(s):
        for t in list(s["timers"]):
            if t["id"] not in ids:
                continue
            if verb == "pause" and t["ends"] is not None:
                t["left"], t["ends"] = timer_left(t), None
            elif verb in ("resume", "continue", "unpause") and t["ends"] is None:
                t["ends"], t["left"] = time.time() + (t.get("left") or 0), None
            elif verb == "add":
                if t["ends"] is None:
                    t["left"] = (t.get("left") or 0) + seconds
                else:
                    t["ends"] += seconds
                t["duration"] += seconds
            elif verb in ("cancel", "stop", "delete", "remove", "clear", "end", "kill", "turn off"):
                s["timers"].remove(t)
    edit(fn)
    n = len(ids)
    what = "Both timers" if n == 2 and all_ else f"All {n} timers" if n > 2 else (
        f"The {hits[0]['label'].lower()} timer" if n == 1 and hits[0]["label"] else "Timer")
    if verb == "pause":
        return f"[silent] {what} paused."
    if verb in ("resume", "continue", "unpause"):
        return f"[silent] {what} resumed."
    if verb == "add":
        return f"Added {fmt_duration(seconds)}."
    return f"{what} canceled."


def _alarm_cancel(spec, all_=False):
    st = load()
    alarms = st["alarms"]
    if not alarms:
        return "You don't have any alarms set."
    if spec and not all_:
        hm = parse_time(spec)
        hits = [a for a in alarms if (hm and (a["hour"], a["minute"]) == hm) or (hm and a["hour"] % 12 == hm[0] % 12
                and a["minute"] == hm[1]) or spec in a["label"].lower()]
        if not hits:
            return f"I couldn't find an alarm for {spec}."
    else:
        hits = alarms if all_ or len(alarms) == 1 else [min(alarms, key=alarm_due)]
    ids = {a["id"] for a in hits}
    edit(lambda s: s.__setitem__("alarms", [a for a in s["alarms"] if a["id"] not in ids]))
    if len(hits) == 1:
        return f"Canceled your {fmt_clock(hits[0]['hour'], hits[0]['minute'])} alarm."
    return f"Canceled {len(hits)} alarms."


# ================================================================= sounds

def ensure_sounds():
    """Synthesize the sound effects once (soft chimes, no samples): sounds/*.wav."""
    names = ["alarm", "timer", "start", "stop", "lap", "set"]
    if all((SOUND_DIR / f"{n}.wav").exists() for n in names):
        return
    import wave
    import numpy as np
    rate = 44100
    SOUND_DIR.mkdir(exist_ok=True)

    def bell(freq, dur, amp=0.5, decay=3.0):
        t = np.arange(int(rate * dur)) / rate
        env = np.exp(-decay * t) * np.minimum(1, t / 0.004)              # 4 ms attack: no click
        tone = (np.sin(2 * np.pi * freq * t) + 0.45 * np.sin(2 * np.pi * freq * 2.0 * t) * np.exp(-2 * t)
                + 0.18 * np.sin(2 * np.pi * freq * 3.01 * t) * np.exp(-4 * t))
        return amp * env * tone / 1.6

    def mix(length, *parts):
        out = np.zeros(int(rate * length))
        for start, sig in parts:
            i = int(rate * start)
            n = min(len(sig), len(out) - i)
            out[i:i + n] += sig[:n]
        return out

    def write(name, sig):
        sig = np.clip(sig, -1, 1)
        with wave.open(str(SOUND_DIR / f"{name}.wav"), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate)
            w.writeframes((sig * 32000).astype(np.int16).tobytes())

    C6, E6, G6, C7, A5, E5 = 1046.5, 1318.5, 1568.0, 2093.0, 880.0, 659.3
    # alarm: a bright rising arpeggio, twice, then a breath (loops)
    write("alarm", mix(3.0, *[(i * 0.16 + r * 1.2, bell(f, 1.0, 0.55, 3.5))
                              for r in range(2) for i, f in enumerate((C6, E6, G6, C7))]))
    # timer: two soft bell strikes (loops)
    write("timer", mix(2.2, (0.0, bell(A5, 1.8, 0.6, 2.2)), (0.45, bell(E6, 1.6, 0.5, 2.2))))
    write("start", mix(0.35, (0.0, bell(E6, 0.25, 0.35, 14)), (0.08, bell(A5 * 2, 0.25, 0.35, 14))))
    write("stop", mix(0.35, (0.0, bell(A5 * 2, 0.25, 0.35, 14)), (0.08, bell(E6, 0.25, 0.35, 14))))
    write("lap", bell(G6, 0.18, 0.3, 20))
    write("set", mix(0.9, (0.0, bell(E6, 0.7, 0.4, 5)), (0.12, bell(G6, 0.7, 0.35, 5))))


def play(name, loop=False):
    try:
        import winsound
        ensure_sounds()
        flags = winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT | (winsound.SND_LOOP if loop else 0)
        winsound.PlaySound(str(SOUND_DIR / f"{name}.wav"), flags)
    except Exception:
        pass


def stop_sound():
    try:
        import winsound
        winsound.PlaySound(None, 0)
    except Exception:
        pass


# ================================================================= command line

if __name__ == "__main__":
    args = sys.argv[1:]
    if not args or args[0] in ("-h", "--help"):
        print(__doc__.strip()); sys.exit(0)
    if args[0] == "list":
        print(describe()); sys.exit(0)
    phrase = " ".join(args)
    reply = handle_ringing(phrase.lower()) or handle_voice(phrase)
    if reply is None:
        print("Not understood. Try e.g. 'set a timer for 10 minutes', 'set an alarm for 7:30 am', "
              "'start the stopwatch', 'cancel the pasta timer', or 'list'.")
        sys.exit(1)
    print(re.sub(r"\[(?:silent|keep)\]\s*", "", reply).strip())
