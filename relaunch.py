"""
Starts Hey Claude again after "Restart Hey Claude" (chat gear menu).

Hey Claude can't start its own replacement: everything it starts is closed with it (job object), and Task
Scheduler ignores a start while the old one is still running. So it has Windows start this small helper
outside its own process tree, then exits. The helper waits for it to be gone, starts the "Hey Claude"
scheduled task, and falls back to starting the program directly.

After a self-edit (Hey Claude changed its own code with the user's yes) a backup folder is passed too: if
the new code doesn't reach "Ready." within READY_TIMEOUT_S, the backed-up files are copied back over the
edited ones and Hey Claude is started again, so a bad edit can't leave it broken.

Usage: pythonw relaunch.py <pid of the Hey Claude that is exiting> [<backups\self-edit-... folder>]
"""
import ctypes
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
TASK, MUTEX = "Hey Claude", "Local\\HeyClaudeListener"
NO_WINDOW = 0x08000000
LOG = HERE / "hey-claude.log"
READY_TIMEOUT_S = 150
kernel32 = ctypes.WinDLL("kernel32")
kernel32.OpenProcess.restype = kernel32.OpenMutexW.restype = ctypes.c_void_p


def wait_gone(pid, seconds):
    h = kernel32.OpenProcess(0x00100000, False, pid)                 # SYNCHRONIZE
    if h:
        kernel32.WaitForSingleObject(ctypes.c_void_p(h), int(seconds * 1000))
        kernel32.CloseHandle(ctypes.c_void_p(h))


def running():
    h = kernel32.OpenMutexW(0x00100000, False, MUTEX)
    if h:
        kernel32.CloseHandle(ctypes.c_void_p(h))
    return bool(h)


def started_within(seconds):
    end = time.time() + seconds
    while time.time() < end:
        if running():
            return True
        time.sleep(0.3)
    return False


def log(msg):
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S") + "  " + msg + "\n")
    except OSError:
        pass


def start():
    for _ in range(2):
        if running():
            return
        r = subprocess.run(["schtasks", "/run", "/tn", TASK], capture_output=True, creationflags=NO_WINDOW)
        if r.returncode == 0 and started_within(20):
            return
    subprocess.Popen([sys.executable, str(HERE / "hey_claude.py")], cwd=str(HERE))


def ready_since(t0, seconds):
    """Did the log say "Ready." after t0, within `seconds`?"""
    end = time.time() + seconds
    while time.time() < end:
        try:
            with open(LOG, "rb") as f:
                f.seek(max(0, LOG.stat().st_size - 20000))
                tail = f.read().decode("utf-8", errors="replace").splitlines()
            for line in tail:
                if line.endswith("  Ready.") and time.mktime(time.strptime(line[:19], "%Y-%m-%d %H:%M:%S")) >= t0 - 1:
                    return True
        except (OSError, ValueError):
            pass
        time.sleep(2)
    return False


def roll_back(backup: Path):
    n = 0
    for f in backup.rglob("*"):
        if f.is_file():
            dest = HERE / f.relative_to(backup)
            if HERE not in dest.resolve().parents:
                continue
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, dest)
            n += 1
    return n


def main():
    wait_gone(int(sys.argv[1]), 20)
    time.sleep(2)                                                    # let Task Scheduler notice it ended
    t0 = time.time()
    start()
    if len(sys.argv) < 3:
        return
    backup = Path(sys.argv[2])
    if not backup.is_dir() or ready_since(t0, READY_TIMEOUT_S):
        return
    log(f"Self-edit check: the new code didn't start within {READY_TIMEOUT_S} s; restoring {backup}.")
    subprocess.run(["schtasks", "/end", "/tn", TASK], capture_output=True, creationflags=NO_WINDOW)
    time.sleep(3)
    try:
        log(f"Self-edit rollback: restored {roll_back(backup)} file(s). Starting the previous version.")
    except Exception as e:
        log(f"Self-edit rollback failed: {e!r}")
    time.sleep(2)
    start()


if __name__ == "__main__":
    main()
