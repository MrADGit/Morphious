"""
The clock window: timers, alarms and a stopwatch, in Hey Claude's dark style, with sound effects.

It runs on the HUD's Tk thread. State lives in workspace/clock.json (see clock.py); voice commands and the
command line change that file, and this window re-reads it when it changes. This window is the one place
that decides when something rings: it then plays a looping chime, makes sure the volume is at least
RING_MIN_VOLUME, and pops up (without taking the keyboard from what you're typing in).
"""
import ctypes
import ctypes.wintypes as wt
import math
import time
import tkinter as tk
import tkinter.font as tkfont

import clock

_u32 = ctypes.WinDLL("user32", use_last_error=True)
for _f, _r, _a in [(_u32.GetParent, wt.HWND, [wt.HWND]), (_u32.GetForegroundWindow, wt.HWND, []),
                   (_u32.SetForegroundWindow, wt.BOOL, [wt.HWND]), (_u32.IsWindow, wt.BOOL, [wt.HWND]),
                   (_u32.SendMessageW, ctypes.c_ssize_t, [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM])]:
    _f.restype, _f.argtypes = _r, _a

BG, PANEL, HOVER, BORDER = "#18181b", "#222226", "#303038", "#2c2c33"
FG, SUB, MUTED = "#fafafa", "#a1a1aa", "#71717a"
ACCENT, ACCENT_HOVER, RED, GREEN, INPUT_BG = "#d97757", "#e48a6c", "#f87171", "#34d399", "#1f1f23"
RING_MIN_VOLUME = 35
ICONS = ("Segoe Fluent Icons", "Segoe MDL2 Assets")
I_PLAY, I_PAUSE, I_CLOSE, I_BELL, I_DELETE = "", "", "", "", ""
TIMER_PRESETS = [(60, "1 min"), (180, "3 min"), (300, "5 min"), (600, "10 min"),
                 (900, "15 min"), (1500, "25 min"), (1800, "30 min"), (3600, "1 hour")]
TABS = [("timers", "Timers"), ("alarms", "Alarms"), ("stopwatch", "Stopwatch")]


class ClockWindow:
    def __init__(self, root, scale=1.0, icon_path=None, identity=None, get_volume=None, set_volume=None, log=print):
        self.root, self.S, self.log = root, scale, log
        self.get_volume, self.set_volume = get_volume, set_volume
        self.state, self.mtime, self.last_show = clock.load(), None, None
        self.tab, self.sig, self.sounding, self.vol_saved = "timers", None, None, None
        self.ring_started, self.repeat_choice, self.auto_shown = {}, "once", False
        try:
            clock.ensure_sounds()
        except Exception as e:
            log(f"Clock: couldn't make the sounds ({e!r}).")
        fams = set(tkfont.families(root))
        icon_fam = next((f for f in ICONS if f in fams), "Segoe UI Symbol")
        F = lambda fam, size, weight="normal": tkfont.Font(root, family=fam, size=size, weight=weight)
        self.f_title, self.f_tab = F("Segoe UI Semibold", 11), F("Segoe UI Semibold", 10)
        self.f_body, self.f_small, self.f_meta = F("Segoe UI", 10), F("Segoe UI", 9), F("Segoe UI", 8)
        self.f_big, self.f_huge, self.f_mid = F("Segoe UI Light", 26), F("Segoe UI Light", 40), F("Segoe UI Light", 22)
        self.f_ring, self.f_btn = F("Segoe UI Semibold", 20), F("Segoe UI Semibold", 10)
        self.f_icon, self.f_icon_big = F(icon_fam, 11), F(icon_fam, 28)

        w = self.win = tk.Toplevel(root)
        w.withdraw()
        w.title("Clock · Hey Claude")
        w.configure(bg=BG)
        w.resizable(False, False)
        self.W, self.H = self.px(400), self.px(640)
        w.geometry(f"{self.W}x{self.H}")
        w.protocol("WM_DELETE_WINDOW", self.hide)
        w.bind("<Escape>", lambda e: self.hide())
        w.update_idletasks()
        self.hwnd = _u32.GetParent(w.winfo_id())
        try:
            ctypes.windll.dwmapi.DwmSetWindowAttribute(wt.HWND(self.hwnd), 20, ctypes.byref(ctypes.c_int(1)), 4)
        except Exception:
            pass
        if icon_path:
            try:
                from tray import load_icon
                for which, size in ((0, 16), (1, 32)):
                    h = load_icon(icon_path, size)
                    if h:
                        _u32.SendMessageW(self.hwnd, 0x80, which, h)          # WM_SETICON
            except Exception as e:
                log(f"Clock: no icon ({e!r}).")
        if identity:
            try:
                identity(self.hwnd)                                          # groups under the Hey Claude icon
            except Exception as e:
                log(f"Clock: no taskbar identity ({e!r}).")
        self._build()
        self._tick()

    def px(self, v):
        return int(round(v * self.S))

    # ============================================================ building blocks
    def _btn(self, parent, text, cmd, kind="ghost", font=None, padx=12, pady=6, width=None):
        bg = {"accent": ACCENT, "danger": "#3a2326", "ghost": PANEL, "flat": BG}[kind]
        hv = {"accent": ACCENT_HOVER, "danger": "#4a2a2e", "ghost": HOVER, "flat": PANEL}[kind]
        fg = {"accent": "#1b1209", "danger": RED}.get(kind, FG)
        b = tk.Label(parent, text=text, font=font or self.f_btn, bg=bg, fg=fg, cursor="hand2",
                     padx=self.px(padx), pady=self.px(pady), width=width or 0)
        b.bind("<Enter>", lambda e: b.config(bg=hv))
        b.bind("<Leave>", lambda e: b.config(bg=bg))
        b.bind("<Button-1>", lambda e: cmd())
        b.kind_colors = (bg, hv)
        return b

    def _icon(self, parent, glyph, cmd, fg=SUB, bg=PANEL):
        b = tk.Label(parent, text=glyph, font=self.f_icon, bg=bg, fg=fg, cursor="hand2",
                     padx=self.px(7), pady=self.px(5))
        b.bind("<Enter>", lambda e: b.config(bg=HOVER, fg=FG))
        b.bind("<Leave>", lambda e: b.config(bg=bg, fg=fg))
        b.bind("<Button-1>", lambda e: cmd())
        return b

    def _entry(self, parent, placeholder, width):
        e = tk.Entry(parent, font=self.f_body, bg=INPUT_BG, fg=MUTED, insertbackground=FG, relief="flat",
                     highlightthickness=1, highlightbackground=BORDER, highlightcolor=ACCENT, width=width)
        e.insert(0, placeholder)
        e.placeholder = placeholder

        def focus_in(_):
            if e.get() == e.placeholder and e.cget("fg") == MUTED:
                e.delete(0, "end"); e.config(fg=FG)

        def focus_out(_):
            if not e.get():
                e.insert(0, e.placeholder); e.config(fg=MUTED)
        e.bind("<FocusIn>", focus_in)
        e.bind("<FocusOut>", focus_out)
        return e

    @staticmethod
    def _val(e):
        v = e.get().strip()
        return "" if (v == e.placeholder and e.cget("fg") == MUTED) else v

    def _flash(self, e):
        e.config(highlightbackground=RED, highlightcolor=RED)
        self.root.after(900, lambda: e.config(highlightbackground=BORDER, highlightcolor=ACCENT))

    # ============================================================ layout
    def _build(self):
        w, px = self.win, self.px
        head = tk.Frame(w, bg=BG)
        head.pack(fill="x", padx=px(18), pady=(px(16), px(10)))
        tabs = tk.Frame(head, bg=PANEL, padx=px(3), pady=px(3))
        tabs.pack(fill="x")
        self.tab_btns = {}
        for key, name in TABS:
            b = tk.Label(tabs, text=name, font=self.f_tab, bg=PANEL, fg=SUB, pady=px(7), cursor="hand2")
            b.pack(side="left", expand=True, fill="x")
            b.bind("<Button-1>", lambda e, k=key: self.show_tab(k))
            self.tab_btns[key] = b
        self.body = tk.Frame(w, bg=BG)
        self.body.pack(fill="both", expand=True, padx=px(18), pady=(0, px(16)))
        self.pages = {k: tk.Frame(self.body, bg=BG) for k, _ in TABS}
        self._build_timers(self.pages["timers"])
        self._build_alarms(self.pages["alarms"])
        self._build_stopwatch(self.pages["stopwatch"])
        self._build_ring()
        self.show_tab("timers", focus=False)

    def show_tab(self, key, focus=True):
        self.tab = key
        for k, b in self.tab_btns.items():
            b.config(bg=HOVER if k == key else PANEL, fg=FG if k == key else SUB)
        for k, p in self.pages.items():
            p.pack_forget()
        self.pages[key].pack(fill="both", expand=True)
        self.sig = None
        self._refresh()

    # ---- timers
    def _build_timers(self, page):
        px = self.px
        self.timer_list = tk.Frame(page, bg=BG)
        self.timer_list.pack(fill="both", expand=True)
        add = tk.Frame(page, bg=BG)
        add.pack(fill="x", side="bottom")
        tk.Label(add, text="New timer", font=self.f_small, bg=BG, fg=SUB, anchor="w").pack(fill="x", pady=(px(8), px(6)))
        grid = tk.Frame(add, bg=BG)
        grid.pack(fill="x")
        for i, (sec, name) in enumerate(TIMER_PRESETS):
            b = self._btn(grid, name, lambda s=sec, n=name: self._ui_timer(s), font=self.f_small, padx=4, pady=7)
            b.grid(row=i // 4, column=i % 4, sticky="ew", padx=(0 if i % 4 == 0 else px(6), 0), pady=(0, px(6)))
        for col in range(4):
            grid.columnconfigure(col, weight=1, uniform="p")
        row = tk.Frame(add, bg=BG)
        row.pack(fill="x", pady=(px(2), 0))
        self.t_dur = self._entry(row, "e.g. 12 or 1h 30m", 15)
        self.t_dur.pack(side="left", ipady=px(6), ipadx=px(6))
        self.t_label = self._entry(row, "Label", 10)
        self.t_label.pack(side="left", padx=px(6), ipady=px(6), ipadx=px(6), fill="x", expand=True)
        self._btn(row, "Start", self._ui_custom_timer, "accent").pack(side="right")
        self.t_dur.bind("<Return>", lambda e: self._ui_custom_timer())
        self.t_label.bind("<Return>", lambda e: self._ui_custom_timer())

    def _ui_timer(self, sec, label=""):
        clock.add_timer(sec, label)
        clock.play("set")
        self._reload()

    def _ui_custom_timer(self):
        sec = clock.parse_duration(self._val(self.t_dur))
        if not sec:
            self._flash(self.t_dur)
            return
        self._ui_timer(sec, self._val(self.t_label).capitalize())
        for e in (self.t_dur, self.t_label):
            e.delete(0, "end"); e.insert(0, e.placeholder); e.config(fg=MUTED)
        self.win.focus_set()

    def _timer_op(self, tid, op):
        def fn(s):
            for t in list(s["timers"]):
                if t["id"] != tid:
                    continue
                if op == "toggle":
                    if t["ends"] is None:
                        t["ends"], t["left"] = time.time() + (t.get("left") or 0), None
                    else:
                        t["left"], t["ends"] = clock.timer_left(t), None
                elif op == "plus":
                    if t["ends"] is None:
                        t["left"] = (t.get("left") or 0) + 60
                    else:
                        t["ends"] += 60
                    t["duration"] += 60
                elif op == "remove":
                    s["timers"].remove(t)
        clock.edit(fn)
        self._reload()

    def _render_timers(self):
        for c in self.timer_list.winfo_children():
            c.destroy()
        self.timer_rows = {}
        timers = sorted(self.state["timers"], key=lambda t: t.get("created", 0))
        if not timers:
            self._empty(self.timer_list, "No timers", "Pick one below, or say\n“Hey Claude, set a timer for 10 minutes”.")
            return
        for t in timers[:4]:
            card = tk.Frame(self.timer_list, bg=PANEL, padx=self.px(14), pady=self.px(10))
            card.pack(fill="x", pady=(0, self.px(8)))
            top = tk.Frame(card, bg=PANEL)
            top.pack(fill="x")
            name = t["label"] or ("Timer · " + clock.fmt_duration(t["duration"]))
            tk.Label(top, text=name, font=self.f_small, bg=PANEL, fg=SUB, anchor="w").pack(side="left")
            self._icon(top, I_CLOSE, lambda i=t["id"]: self._timer_op(i, "remove")).pack(side="right")
            self._btn(top, "+1 min", lambda i=t["id"]: self._timer_op(i, "plus"), font=self.f_meta,
                      padx=6, pady=3).pack(side="right", padx=self.px(4))
            pp = self._icon(top, I_PLAY if t["ends"] is None else I_PAUSE, lambda i=t["id"]: self._timer_op(i, "toggle"))
            pp.pack(side="right")
            big = tk.Label(card, text="", font=self.f_big, bg=PANEL, fg=FG, anchor="w")
            big.pack(fill="x")
            bar = tk.Canvas(card, height=self.px(4), bg=HOVER, highlightthickness=0, bd=0)
            bar.pack(fill="x", pady=(self.px(4), 0))
            fill = bar.create_rectangle(0, 0, 0, self.px(4), fill=ACCENT, width=0)
            self.timer_rows[t["id"]] = (big, bar, fill)
        if len(timers) > 4:
            tk.Label(self.timer_list, text=f"+ {len(timers) - 4} more", font=self.f_small, bg=BG, fg=MUTED).pack()

    def _update_timers(self, now):
        for t in self.state["timers"]:
            row = self.timer_rows.get(t["id"])
            if not row:
                continue
            big, bar, fill = row
            left = clock.timer_left(t, now)
            if t.get("ringing"):
                big.config(text="Time's up", fg=ACCENT)
            else:
                big.config(text=clock.fmt_duration(math.ceil(left), short=True), fg=FG if t["ends"] else SUB)
            frac = 0 if t.get("ringing") else min(1.0, left / max(1.0, t["duration"]))
            width = bar.winfo_width()
            bar.coords(fill, 0, 0, width * frac, self.px(4))
            bar.itemconfig(fill, fill=ACCENT if t["ends"] else MUTED)

    # ---- alarms
    def _build_alarms(self, page):
        px = self.px
        self.alarm_list = tk.Frame(page, bg=BG)
        self.alarm_list.pack(fill="both", expand=True)
        add = tk.Frame(page, bg=BG)
        add.pack(fill="x", side="bottom")
        tk.Label(add, text="New alarm", font=self.f_small, bg=BG, fg=SUB, anchor="w").pack(fill="x", pady=(px(8), px(6)))
        row = tk.Frame(add, bg=BG)
        row.pack(fill="x")
        self.a_time = self._entry(row, "7:30 am", 9)
        self.a_time.pack(side="left", ipady=px(6), ipadx=px(6))
        self.a_label = self._entry(row, "Label", 8)
        self.a_label.pack(side="left", padx=px(6), ipady=px(6), ipadx=px(6), fill="x", expand=True)
        self.a_repeat = self._btn(row, "Once", self._cycle_repeat, font=self.f_small, padx=8, pady=7)
        self.a_repeat.pack(side="left", padx=(0, px(6)))
        self._btn(row, "Add", self._ui_alarm, "accent").pack(side="right")
        for e in (self.a_time, self.a_label):
            e.bind("<Return>", lambda ev: self._ui_alarm())

    def _cycle_repeat(self):
        order = ["once", "daily", "weekdays"]
        self.repeat_choice = order[(order.index(self.repeat_choice) + 1) % 3]
        self.a_repeat.config(text={"once": "Once", "daily": "Daily", "weekdays": "Weekdays"}[self.repeat_choice])

    def _ui_alarm(self):
        hm = clock.parse_time(self._val(self.a_time), prefer_am=self.repeat_choice != "once")
        if hm is None:
            self._flash(self.a_time)
            return
        clock.add_alarm(hm[0], hm[1], self._val(self.a_label).capitalize(), self.repeat_choice)
        clock.play("set")
        for e in (self.a_time, self.a_label):
            e.delete(0, "end"); e.insert(0, e.placeholder); e.config(fg=MUTED)
        self.win.focus_set()
        self._reload()

    def _alarm_op(self, aid, op):
        def fn(s):
            for a in list(s["alarms"]):
                if a["id"] != aid:
                    continue
                if op == "toggle":
                    a["enabled"] = not a["enabled"]
                    a["snoozed"] = None
                    if a["enabled"]:
                        a["next"] = clock._next_at(a["hour"], a["minute"], a["repeat"])
                elif op == "remove":
                    s["alarms"].remove(a)
        clock.edit(fn)
        self._reload()

    def _render_alarms(self):
        for c in self.alarm_list.winfo_children():
            c.destroy()
        alarms = sorted(self.state["alarms"], key=lambda a: (a["hour"], a["minute"]))
        if not alarms:
            self._empty(self.alarm_list, "No alarms", "Add one below, or say\n“Hey Claude, wake me up at 7”.")
            return
        for a in alarms[:5]:
            card = tk.Frame(self.alarm_list, bg=PANEL, padx=self.px(14), pady=self.px(10))
            card.pack(fill="x", pady=(0, self.px(8)))
            left = tk.Frame(card, bg=PANEL)
            left.pack(side="left", fill="x", expand=True)
            on = a["enabled"]
            t = clock.fmt_clock(a["hour"], a["minute"])
            tk.Label(left, text=t, font=self.f_mid, bg=PANEL, fg=FG if on else MUTED, anchor="w").pack(fill="x")
            when = {"daily": "Every day", "weekdays": "Weekdays"}.get(a["repeat"])
            if not when:
                when = clock.day_word(clock.alarm_due(a)).capitalize() if on else "Off"
            if a.get("snoozed") and on:
                when = "Snoozed until " + time.strftime("%I:%M %p", time.localtime(a["snoozed"])).lstrip("0")
            meta = when + (f"  ·  {a['label']}" if a["label"] else "")
            tk.Label(left, text=meta, font=self.f_small, bg=PANEL, fg=SUB if on else MUTED, anchor="w").pack(fill="x")
            self._icon(card, I_DELETE, lambda i=a["id"]: self._alarm_op(i, "remove")).pack(side="right")
            sw = tk.Canvas(card, width=self.px(42), height=self.px(24), bg=PANEL, highlightthickness=0, cursor="hand2")
            sw.pack(side="right", padx=(0, self.px(8)))
            h, r = self.px(24), self.px(12)
            col = ACCENT if on else HOVER
            sw.create_oval(0, 0, h, h, fill=col, width=0)
            sw.create_oval(self.px(42) - h, 0, self.px(42), h, fill=col, width=0)
            sw.create_rectangle(r, 0, self.px(42) - r, h, fill=col, width=0)
            kx = self.px(42) - h + self.px(3) if on else self.px(3)
            sw.create_oval(kx, self.px(3), kx + h - self.px(6), h - self.px(3), fill=FG, width=0)
            sw.bind("<Button-1>", lambda e, i=a["id"]: self._alarm_op(i, "toggle"))

    # ---- stopwatch
    def _build_stopwatch(self, page):
        px = self.px
        self.sw_big = tk.Label(page, text="00:00.00", font=self.f_huge, bg=BG, fg=FG)
        self.sw_big.pack(pady=(px(26), px(18)))
        row = tk.Frame(page, bg=BG)
        row.pack()
        self.sw_main = self._btn(row, "Start", self._sw_toggle, "accent", padx=22, pady=9)
        self.sw_main.pack(side="left")
        self.sw_lap = self._btn(row, "Lap", self._sw_lap, padx=18, pady=9)
        self.sw_lap.pack(side="left", padx=px(8))
        self._btn(row, "Reset", self._sw_reset, padx=18, pady=9).pack(side="left")
        self.lap_list = tk.Frame(page, bg=BG)
        self.lap_list.pack(fill="both", expand=True, pady=(px(20), 0))

    def _sw_toggle(self):
        def fn(s):
            sw = s["stopwatch"]
            if sw.get("start"):
                sw["acc"] = clock.stopwatch_elapsed(sw); sw["start"] = None
                return "stop"
            sw["start"] = time.time()
            return "start"
        clock.play(clock.edit(fn))
        self._reload()

    def _sw_lap(self):
        def fn(s):
            sw = s["stopwatch"]
            if sw.get("start"):
                sw["laps"].append(clock.stopwatch_elapsed(sw))
                return True
        if clock.edit(fn):
            clock.play("lap")
        self._reload()

    def _sw_reset(self):
        clock.edit(lambda s: s.__setitem__("stopwatch", {"start": None, "acc": 0.0, "laps": []}))
        self._reload()

    @staticmethod
    def _sw_fmt(sec):
        m, s = divmod(sec, 60)
        h, m = divmod(int(m), 60)
        return (f"{h}:{m:02d}:" if h else f"{m:02d}:") + f"{s:05.2f}"

    def _render_stopwatch(self):
        sw = self.state["stopwatch"]
        running = bool(sw.get("start"))
        bg = "#3a2326" if running else ACCENT
        self.sw_main.config(text="Stop" if running else ("Resume" if sw.get("acc") else "Start"), bg=bg,
                            fg=RED if running else "#1b1209")
        self.sw_main.bind("<Leave>", lambda e: self.sw_main.config(bg=bg))
        self.sw_lap.config(fg=FG if running else MUTED)
        for c in self.lap_list.winfo_children():
            c.destroy()
        laps = sw.get("laps") or []
        prev = [0.0] + laps[:-1]
        for i in range(len(laps) - 1, max(-1, len(laps) - 9), -1):
            r = tk.Frame(self.lap_list, bg=BG)
            r.pack(fill="x", pady=self.px(2))
            tk.Label(r, text=f"Lap {i + 1}", font=self.f_body, bg=BG, fg=SUB).pack(side="left")
            tk.Label(r, text=self._sw_fmt(laps[i]), font=self.f_body, bg=BG, fg=FG).pack(side="right")
            tk.Label(r, text="+" + self._sw_fmt(laps[i] - prev[i]), font=self.f_small, bg=BG,
                     fg=MUTED).pack(side="right", padx=self.px(14))

    def _empty(self, parent, title, hint):
        tk.Label(parent, text=title, font=self.f_title, bg=BG, fg=SUB).pack(pady=(self.px(40), self.px(6)))
        tk.Label(parent, text=hint, font=self.f_small, bg=BG, fg=MUTED, justify="center").pack()

    # ---- ringing panel
    def _build_ring(self):
        px = self.px
        p = self.ring = tk.Frame(self.win, bg=BG)
        self.ring_cv = tk.Canvas(p, width=px(150), height=px(150), bg=BG, highlightthickness=0)
        self.ring_cv.pack(pady=(px(70), px(16)))
        c = px(75)
        self.ring_halo = self.ring_cv.create_oval(c - px(60), c - px(60), c + px(60), c + px(60), outline=ACCENT, width=px(2))
        self.ring_cv.create_oval(c - px(44), c - px(44), c + px(44), c + px(44), fill=ACCENT, width=0)
        self.ring_cv.create_text(c, c, text=I_BELL, font=self.f_icon_big, fill="#1b1209")
        self.ring_title = tk.Label(p, text="", font=self.f_ring, bg=BG, fg=FG)
        self.ring_title.pack()
        self.ring_sub = tk.Label(p, text="", font=self.f_body, bg=BG, fg=SUB, justify="center")
        self.ring_sub.pack(pady=(px(6), px(28)))
        self.ring_main = self._btn(p, "Dismiss", self._ui_dismiss, "accent", padx=40, pady=11)
        self.ring_main.pack()
        self.ring_more = self._btn(p, "", self._ui_more, padx=24, pady=8)
        self.ring_more.pack(pady=(px(10), 0))
        self.ring_shown = False

    def _ui_dismiss(self):
        clock.dismiss()
        self._reload()

    def _ui_more(self):
        clock.snooze(clock.SNOOZE_S if any(k == "alarm" for k, _ in clock.ringing(self.state)) else 60)
        self._reload()

    def _update_ring(self, now):
        ringing = clock.ringing(self.state)
        if ringing and not self.ring_shown:
            self.ring.place(x=0, y=0, relwidth=1, relheight=1)
            self.ring.lift()
            self.ring_shown = True
        elif not ringing and self.ring_shown:
            self.ring.place_forget()
            self.ring_shown = False
        if not ringing:
            return
        kind, item = ringing[0]
        if kind == "alarm":
            self.ring_title.config(text=clock.fmt_clock(item["hour"], item["minute"]))
            sub = item["label"] or "Alarm"
            self.ring_more.config(text=f"Snooze {clock.SNOOZE_S // 60} min")
        else:
            self.ring_title.config(text="Time's up")
            sub = item["label"] or (clock.fmt_duration(item["duration"]) + " timer")
            self.ring_more.config(text="+1 min")
        if len(ringing) > 1:
            sub += f"\nand {len(ringing) - 1} more"
        self.ring_sub.config(text=sub)
        pulse = (math.sin(now * 4.2) + 1) / 2
        c, r = self.px(75), self.px(50 + 22 * pulse)
        self.ring_cv.coords(self.ring_halo, c - r, c - r, c + r, c + r)
        self.ring_cv.itemconfig(self.ring_halo, outline=ACCENT if pulse > 0.15 else BG)

    # ============================================================ showing
    def show(self, tab=None, activate=True):
        if activate:
            self.auto_shown = False                                  # you opened it: it stays open
        if tab:
            self.show_tab(tab)
        if self.win.state() != "normal":
            self.win.update_idletasks()
            sw, sh = self.win.winfo_screenwidth(), self.win.winfo_screenheight()
            self.win.geometry(f"{self.W}x{self.H}+{(sw - self.W) // 2}+{max(0, (sh - self.H) // 3)}")
        prev = _u32.GetForegroundWindow()
        self.win.deiconify()
        self.win.lift()
        if activate:
            self.win.focus_force()
        elif prev and prev != self.hwnd and _u32.IsWindow(prev):
            self.root.after(60, lambda: _u32.SetForegroundWindow(prev))   # pop up, but keep your keyboard

    def hide(self):
        self.win.attributes("-topmost", False)
        self.win.withdraw()

    # ============================================================ the clock itself
    def _reload(self):
        self.state = clock.load()
        try:
            self.mtime = clock.STATE_FILE.stat().st_mtime
        except OSError:
            self.mtime = None
        self._refresh()

    def _refresh(self):
        sig = (self.tab, tuple((t["id"], t["ends"] is None, bool(t.get("ringing")), t["label"]) for t in self.state["timers"]),
               tuple((a["id"], a["enabled"], a.get("snoozed"), a["next"]) for a in self.state["alarms"]),
               (bool(self.state["stopwatch"].get("start")), len(self.state["stopwatch"].get("laps") or []),
                self.state["stopwatch"].get("acc")))
        if sig != self.sig:
            self.sig = sig
            if self.tab == "timers":
                self._render_timers()
            elif self.tab == "alarms":
                self._render_alarms()
            else:
                self._render_stopwatch()
        self._paint(time.time())

    def _paint(self, now):
        if self.tab == "timers":
            self._update_timers(now)
        elif self.tab == "stopwatch":
            self.sw_big.config(text=self._sw_fmt(clock.stopwatch_elapsed(self.state["stopwatch"], now)))
        self._update_ring(now)

    def _fire(self, now):
        """Start ringing whatever is due. Alarms missed by a lot (laptop asleep) are skipped, not rung late."""
        due_t = [t["id"] for t in self.state["timers"] if t["ends"] is not None and not t.get("ringing") and t["ends"] <= now]
        due_a = [a["id"] for a in self.state["alarms"]
                 if a["enabled"] and not a.get("ringing") and clock.alarm_due(a) <= now]
        if not (due_t or due_a):
            return
        missed = []

        def fn(s):
            for t in s["timers"]:
                if t["id"] in due_t:
                    t["ringing"] = now
            for a in list(s["alarms"]):
                if a["id"] in due_a:
                    if now - clock.alarm_due(a) > clock.MISSED_AFTER_S:
                        missed.append(clock.fmt_clock(a["hour"], a["minute"]))
                        clock._alarm_done(s, a)
                    else:
                        a["ringing"] = now
        clock.edit(fn)
        for m in missed:
            self.log(f"Clock: the {m} alarm was missed (the laptop was asleep).")
        self._reload()
        self.log(f"Clock: ringing ({len(due_t)} timer(s), {len(due_a) - len(missed)} alarm(s)).")

    def _sound(self, now):
        ringing = clock.ringing(self.state)
        loud = [(k, i) for k, i in ringing if now - (i.get("ringing") or now) < clock.RING_LIMIT_S]
        want = ("alarm" if any(k == "alarm" for k, _ in loud) else "timer") if loud else None
        if want == self.sounding:
            return
        self.sounding = want
        if want:
            clock.play(want, loop=True)
            if self.get_volume and self.vol_saved is None:
                try:
                    v = self.get_volume()
                    if v < RING_MIN_VOLUME:
                        self.set_volume(RING_MIN_VOLUME)
                        self.vol_saved = v
                except Exception as e:
                    self.log(f"Clock: volume check failed ({e!r}).")
            if self.win.state() != "normal":
                self.auto_shown = True                               # close it again once it's dealt with
                self.show(activate=False)
            self.win.attributes("-topmost", True)
        else:
            clock.stop_sound()
            self.win.attributes("-topmost", False)
            if self.auto_shown and not ringing:
                self.auto_shown = False
                self.hide()
            if self.vol_saved is not None:
                try:
                    if self.get_volume() == RING_MIN_VOLUME:          # you didn't change it meanwhile
                        self.set_volume(self.vol_saved)
                except Exception:
                    pass
                self.vol_saved = None

    def _tick(self):
        now = time.time()
        try:
            try:
                mt = clock.STATE_FILE.stat().st_mtime
            except OSError:
                mt = None
            if mt != self.mtime:
                self.mtime = mt
                self.state = clock.load()
                req = self.state.get("show")
                if req and req.get("t") != self.last_show:
                    if self.last_show is not None or now - req.get("t", 0) < 10:
                        self.show(req.get("tab"))
                    self.last_show = req.get("t")
                self._refresh()
            self._fire(now)
            self._sound(now)
            if self.win.state() == "normal":
                self._paint(now)
        except Exception as e:
            if now - getattr(self, "_err_t", 0) > 10:
                self._err_t = now
                self.log(f"Clock error: {e!r}")
        fast = self.win.state() == "normal" and (self.tab == "stopwatch" or self.ring_shown)
        self.root.after(50 if fast else 200, self._tick)
