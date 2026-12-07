"""
Bridge from the HUD (hud.Hud, Tk) to the Claude-app-style chat window (chat_window.py, its own process).

Hud forwards chat messages, status, tool steps, usage, offline state and theme here; the window's buttons and
typed messages come back through hud.web_action(). If the window can't start or dies, `ok` turns False and the
HUD uses its built-in (classic) chat until a restart succeeds.
"""
import ctypes
import os
import secrets
import subprocess
import sys
import threading
from multiprocessing.connection import Listener
from pathlib import Path

HERE = Path(__file__).resolve().parent
NO_WINDOW = 0x08000000
LOG_FILE = HERE / "chat-window.log"
_u32 = ctypes.WinDLL("user32", use_last_error=True)
_u32.GetForegroundWindow.restype = ctypes.c_void_p


class WebChat:
    def __init__(self, hud, log, init_fn):
        """init_fn() -> dict: everything the window needs when it (re)connects (messages, theme, state)."""
        self.hud, self.log, self.init_fn = hud, log, init_fn
        self.ok = self.visible = self.quitting = False
        self.conn = self.proc = self.lst = None
        self.hwnd = self.pid = 0
        self.slock = threading.Lock()
        self.restarts = 0
        self.start()

    # ---------------------------------------------------------------- process
    def start(self):
        if self.quitting:
            return
        key = secrets.token_bytes(16)
        self.lst = Listener(("127.0.0.1", 0), authkey=key)
        env = dict(os.environ, HC_CHAT_PORT=str(self.lst.address[1]), HC_CHAT_KEY=key.hex())
        exe = Path(sys.executable)
        if exe.name.lower() == "python.exe" and exe.with_name("pythonw.exe").exists():
            exe = exe.with_name("pythonw.exe")
        try:
            if LOG_FILE.exists() and LOG_FILE.stat().st_size > 512 * 1024:
                LOG_FILE.unlink()
        except OSError:
            pass
        out = open(LOG_FILE, "a", encoding="utf-8")
        self.proc = subprocess.Popen([str(exe), str(HERE / "chat_window.py")], env=env, cwd=str(HERE),
                                     stdout=out, stderr=out, creationflags=NO_WINDOW)
        threading.Thread(target=self._accept, daemon=True, name="webchat").start()

    def _accept(self):
        lst = self.lst
        timer = threading.Timer(40, lambda: self.conn is None and self._close_listener(lst))
        timer.start()
        try:
            conn = lst.accept()
        except Exception as e:
            timer.cancel()
            self._fail(f"it didn't start: {e!r}")
            return
        timer.cancel()
        self.conn = conn
        self._read(conn)

    def _close_listener(self, lst):
        try:
            lst.close()
        except Exception:
            pass

    def _read(self, conn):
        while True:
            try:
                msg = conn.recv()
            except (EOFError, OSError):
                break
            t = msg.get("t")
            if t == "ready":
                self.hwnd = int(msg.get("hwnd") or 0)
                self.pid = int(msg.get("pid") or 0)
                try:
                    self.send(dict(self.init_fn(), t="init"))
                except Exception as e:
                    self.log(f"Chat window init failed: {e!r}")
                if not self.ok:
                    self.log("Chat window ready (WebView2).")
                self.ok, self.restarts = True, 0
            elif t == "action":
                a = tuple(msg.get("a") or ())
                if a:
                    self.hud.web_action(a)
            elif t == "visible":
                self.visible = bool(msg.get("on"))
                if msg.get("hwnd"):
                    self.hwnd = int(msg["hwnd"])
                self.hud.q.put(("web_visible", self.visible))
        self._fail("its process ended")

    def _fail(self, why):
        self.ok = self.visible = False
        self.conn = None
        self._close_listener(self.lst)
        self.hud.q.put(("web_visible", False))
        if self.quitting:
            return
        self.log(f"Chat window unavailable ({why}); the classic chat is used meanwhile.")
        if self.restarts < 3:
            self.restarts += 1
            threading.Timer(5.0 * self.restarts, self.start).start()

    # ---------------------------------------------------------------- talking to it
    def send(self, msg):
        c = self.conn
        if c is None:
            return
        try:
            with self.slock:
                c.send(msg)
        except Exception as e:
            self.log(f"Chat window send failed: {e!r}")

    def focused(self) -> bool:
        return bool(self.ok and self.visible and self.hwnd and _u32.GetForegroundWindow() == self.hwnd)

    def _allow_fg(self):
        try:
            pid = self.pid or (self.proc.pid if self.proc is not None else 0)
            if pid:
                _u32.AllowSetForegroundWindow(pid)       # the window's own process (not the venv launcher)
        except Exception:
            pass

    def show(self):
        self._allow_fg()
        self.send({"t": "show"})

    def hide(self):
        self.send({"t": "hide"})

    def toggle(self):
        self._allow_fg()
        self.send({"t": "toggle"})

    def quit(self):
        self.quitting = True
        self.send({"t": "quit"})
