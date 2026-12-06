"""
Hey Claude's notification-area (tray) icon.

Left-click opens the chat window. Right-click shows a menu: Open chat, New conversation, Timers & alarms, Restart Hey Claude,
Shut down Hey Claude. The icon lives exactly as long as Hey Claude runs.

The taskbar launcher (launcher/HeyClaude.exe) finds this icon's hidden window by its class name and posts
WM_OPEN_CHAT to it to open the chat. If the window isn't there, Hey Claude isn't running, so the launcher
starts it.

Pure ctypes: a hidden window with its own message loop on a daemon thread.
"""
import ctypes
import ctypes.wintypes as wt
import threading

CLASS_NAME = "HeyClaudeTray"
WM_OPEN_CHAT = 0x8001                       # WM_APP + 1, posted by the launcher
WM_TRAY = 0x8002                            # WM_APP + 2, the icon's callback message
_NIM_ADD, _NIM_MODIFY, _NIM_DELETE, _NIM_SETVERSION = 0, 1, 2, 4
_NIF_MESSAGE, _NIF_ICON, _NIF_TIP, _NIF_SHOWTIP = 0x1, 0x2, 0x4, 0x80
_MENU = [(1, "Open chat"), (2, "New conversation"), (5, "Timers && alarms"), None, (3, "Restart Hey Claude"), (4, "Shut down Hey Claude")]

_u32 = ctypes.WinDLL("user32", use_last_error=True)
_shell = ctypes.WinDLL("shell32", use_last_error=True)
_k32 = ctypes.WinDLL("kernel32", use_last_error=True)
LRESULT = ctypes.c_ssize_t
WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM)


class _WNDCLASSEX(ctypes.Structure):
    _fields_ = [("cbSize", wt.UINT), ("style", wt.UINT), ("lpfnWndProc", WNDPROC), ("cbClsExtra", ctypes.c_int),
                ("cbWndExtra", ctypes.c_int), ("hInstance", wt.HINSTANCE), ("hIcon", wt.HICON),
                ("hCursor", wt.HANDLE), ("hbrBackground", wt.HBRUSH), ("lpszMenuName", wt.LPCWSTR),
                ("lpszClassName", wt.LPCWSTR), ("hIconSm", wt.HICON)]


class _NOTIFYICONDATA(ctypes.Structure):
    _fields_ = [("cbSize", wt.DWORD), ("hWnd", wt.HWND), ("uID", wt.UINT), ("uFlags", wt.UINT),
                ("uCallbackMessage", wt.UINT), ("hIcon", wt.HICON), ("szTip", wt.WCHAR * 128),
                ("dwState", wt.DWORD), ("dwStateMask", wt.DWORD), ("szInfo", wt.WCHAR * 256),
                ("uVersion", wt.UINT), ("szInfoTitle", wt.WCHAR * 64), ("dwInfoFlags", wt.DWORD),
                ("guidItem", ctypes.c_byte * 16), ("hBalloonIcon", wt.HICON)]


for fn, res, args in [
    (_u32.DefWindowProcW, LRESULT, [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]),
    (_u32.RegisterClassExW, wt.ATOM, [ctypes.POINTER(_WNDCLASSEX)]),
    (_u32.CreateWindowExW, wt.HWND, [wt.DWORD, wt.LPCWSTR, wt.LPCWSTR, wt.DWORD, ctypes.c_int, ctypes.c_int,
                                     ctypes.c_int, ctypes.c_int, wt.HWND, wt.HMENU, wt.HINSTANCE, wt.LPVOID]),
    (_u32.LoadImageW, wt.HANDLE, [wt.HINSTANCE, wt.LPCWSTR, wt.UINT, ctypes.c_int, ctypes.c_int, wt.UINT]),
    (_u32.RegisterWindowMessageW, wt.UINT, [wt.LPCWSTR]),
    (_u32.CreatePopupMenu, wt.HMENU, []),
    (_u32.AppendMenuW, wt.BOOL, [wt.HMENU, wt.UINT, ctypes.c_size_t, wt.LPCWSTR]),
    (_u32.SetMenuDefaultItem, wt.BOOL, [wt.HMENU, wt.UINT, wt.UINT]),
    (_u32.TrackPopupMenu, wt.BOOL, [wt.HMENU, wt.UINT, ctypes.c_int, ctypes.c_int, ctypes.c_int, wt.HWND, wt.LPVOID]),
    (_u32.DestroyMenu, wt.BOOL, [wt.HMENU]),
    (_u32.GetCursorPos, wt.BOOL, [ctypes.POINTER(wt.POINT)]),
    (_u32.SetForegroundWindow, wt.BOOL, [wt.HWND]),
    (_u32.PostMessageW, wt.BOOL, [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]),
    (_u32.GetMessageW, wt.BOOL, [ctypes.POINTER(wt.MSG), wt.HWND, wt.UINT, wt.UINT]),
    (_u32.TranslateMessage, wt.BOOL, [ctypes.POINTER(wt.MSG)]),
    (_u32.DispatchMessageW, LRESULT, [ctypes.POINTER(wt.MSG)]),
    (_u32.GetSystemMetrics, ctypes.c_int, [ctypes.c_int]),
    (_shell.Shell_NotifyIconW, wt.BOOL, [wt.DWORD, ctypes.POINTER(_NOTIFYICONDATA)]),
    (_k32.GetModuleHandleW, wt.HMODULE, [wt.LPCWSTR]),
]:
    fn.restype, fn.argtypes = res, args


def load_icon(path, size=0):
    """An HICON from an .ico file (size 0 = the system's default size)."""
    return _u32.LoadImageW(None, str(path), 1, size, size, 0x10 | (0x40 if not size else 0))  # LOADFROMFILE


class Tray:
    def __init__(self, icon_path, on_open, on_action, log=print):
        self.icon_path, self.on_open, self.on_action, self.log = icon_path, on_open, on_action, log
        self.hwnd, self.added = None, False
        self._proc = WNDPROC(self._wndproc)                      # keep a reference: Windows calls it
        threading.Thread(target=self._run, name="tray", daemon=True).start()

    # ---- the hidden window's thread
    def _run(self):
        try:
            hinst = _k32.GetModuleHandleW(None)
            wc = _WNDCLASSEX(cbSize=ctypes.sizeof(_WNDCLASSEX), lpfnWndProc=self._proc, hInstance=hinst,
                             lpszClassName=CLASS_NAME)
            if not _u32.RegisterClassExW(ctypes.byref(wc)):
                self.log(f"Tray: couldn't register the window class (error {ctypes.get_last_error()}).")
                return
            self.taskbar_created = _u32.RegisterWindowMessageW("TaskbarCreated")
            self.hwnd = _u32.CreateWindowExW(0, CLASS_NAME, "Hey Claude", 0, 0, 0, 0, 0, None, None, hinst, None)
            sm = _u32.GetSystemMetrics(49)                         # SM_CXSMICON
            self.hicon = load_icon(self.icon_path, sm) or load_icon(self.icon_path)
            self._add()
            msg = wt.MSG()
            while _u32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                _u32.TranslateMessage(ctypes.byref(msg))
                _u32.DispatchMessageW(ctypes.byref(msg))
        except Exception as e:
            self.log(f"Tray icon failed: {e!r}")

    def _nid(self):
        nid = _NOTIFYICONDATA(cbSize=ctypes.sizeof(_NOTIFYICONDATA), hWnd=self.hwnd, uID=1,
                              uFlags=_NIF_MESSAGE | _NIF_ICON | _NIF_TIP | _NIF_SHOWTIP,
                              uCallbackMessage=WM_TRAY, hIcon=self.hicon)
        nid.szTip = "Hey Claude"
        return nid

    def _add(self):
        nid = self._nid()
        self.added = bool(_shell.Shell_NotifyIconW(_NIM_ADD, ctypes.byref(nid)))
        if self.added:
            nid.uVersion = 4                                         # NOTIFYICON_VERSION_4
            _shell.Shell_NotifyIconW(_NIM_SETVERSION, ctypes.byref(nid))
        else:
            self.log(f"Tray: couldn't add the icon (error {ctypes.get_last_error()}).")

    def remove(self):
        """Take the icon away now (call before the process exits, or a dead icon stays until hovered)."""
        if self.added and self.hwnd:
            nid = self._nid()
            _shell.Shell_NotifyIconW(_NIM_DELETE, ctypes.byref(nid))
            self.added = False

    def _wndproc(self, hwnd, msg, wparam, lparam):
        try:
            if msg == WM_OPEN_CHAT:
                self.on_open()
                return 0
            if msg == WM_TRAY:
                event = lparam & 0xFFFF                              # version 4: the mouse message
                if event in (0x0202, 0x0400):                        # WM_LBUTTONUP, NIN_SELECT
                    self.on_open()
                elif event in (0x0205, 0x007B):                      # WM_RBUTTONUP, WM_CONTEXTMENU
                    self._menu()
                return 0
            if msg == getattr(self, "taskbar_created", -1):          # Explorer restarted: put the icon back
                self._add()
                return 0
        except Exception as e:
            self.log(f"Tray event failed: {e!r}")
        return _u32.DefWindowProcW(hwnd, msg, wparam, lparam)

    def _menu(self):
        m = _u32.CreatePopupMenu()
        for item in _MENU:
            if item is None:
                _u32.AppendMenuW(m, 0x800, 0, None)                  # MF_SEPARATOR
            else:
                _u32.AppendMenuW(m, 0, item[0], item[1])
        _u32.SetMenuDefaultItem(m, 1, 0)
        pt = wt.POINT()
        _u32.GetCursorPos(ctypes.byref(pt))
        _u32.SetForegroundWindow(self.hwnd)                           # so the menu closes when you click away
        cmd = _u32.TrackPopupMenu(m, 0x0100 | 0x0002 | 0x0020, pt.x, pt.y, 0, self.hwnd, None)
        _u32.PostMessageW(self.hwnd, 0, 0, 0)                         # WM_NULL (documented menu quirk)
        _u32.DestroyMenu(m)
        if cmd == 1:
            self.on_open()
        elif cmd == 2:
            self.on_action("new")
        elif cmd == 3:
            self.on_action("restart")
        elif cmd == 4:
            self.on_action("shutdown")
        elif cmd == 5:
            self.on_action("clock")
