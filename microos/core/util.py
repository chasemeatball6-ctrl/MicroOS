"""Small helpers shared across MicroOS."""
import hashlib
import os
import shutil
import subprocess
import threading
import time

from . import log

L = log.get("util")


def run(cmd, timeout=10, input=None):
    """Run a command, return (returncode, stdout, stderr). Never raises."""
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, input=input)
        return p.returncode, p.stdout, p.stderr
    except FileNotFoundError:
        return 127, "", "%s: not installed" % cmd[0]
    except subprocess.TimeoutExpired:
        return 124, "", "timed out"
    except OSError as e:
        return 1, "", str(e)


def have(cmd):
    return shutil.which(cmd) is not None


def bg(fn, *args, **kw):
    """Run fn in a daemon thread."""
    t = threading.Thread(target=fn, args=args, kwargs=kw, daemon=True)
    t.start()
    return t


_running = 0
_running_lock = threading.Lock()


def running_tasks():
    """Number of background Tasks still working (their UIs show progress)."""
    return _running


class Task:
    """Background job whose result is polled by the UI (no callbacks across threads)."""

    def __init__(self, fn, *args, **kw):
        self.done = False
        self.result = None
        self.error = None
        self.progress = 0.0
        self.started = time.monotonic()
        kw_fn = kw

        def runner():
            global _running
            with _running_lock:
                _running += 1
            try:
                self.result = fn(*args, **kw_fn)
            except Exception as e:  # reported to the UI
                L.exception("task failed")
                self.error = str(e) or e.__class__.__name__
            finally:
                with _running_lock:
                    _running -= 1
            self.done = True
            wake()

        bg(runner)


_waker = None


def set_waker(fn):
    global _waker
    _waker = fn


def wake():
    """Ask the main loop to redraw (thread-safe)."""
    if _waker:
        try:
            _waker()
        except Exception:
            pass


def human_size(n):
    n = float(n or 0)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB":
            return ("%d %s" % (n, unit)) if unit == "B" else ("%.1f %s" % (n, unit))
        n /= 1024.0


def human_time(seconds):
    seconds = int(seconds)
    if seconds < 60:
        return "%ds" % seconds
    if seconds < 3600:
        return "%dm %02ds" % (seconds // 60, seconds % 60)
    return "%dh %02dm" % (seconds // 3600, (seconds % 3600) // 60)


def sha256_file(path, bufsize=1 << 16):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(bufsize)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def read_file(path, default=""):
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return default


def clamp(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


def dir_size(path, limit_files=20000):
    total = 0
    count = 0
    for root, dirs, files in os.walk(path, onerror=lambda e: None):
        for f in files:
            try:
                total += os.lstat(os.path.join(root, f)).st_size
            except OSError:
                pass
            count += 1
            if count > limit_files:
                return total
    return total


def hash_pin(pin, salt=None):
    salt = salt or os.urandom(8).hex()
    return salt + "$" + hashlib.sha256((salt + pin).encode()).hexdigest()


def check_pin(pin, stored):
    if not stored:
        return True
    try:
        salt, _ = stored.split("$", 1)
    except ValueError:
        return False
    return hash_pin(pin, salt) == stored
