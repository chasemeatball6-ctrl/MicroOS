"""Scripted headless simulator used by the automated tests and to produce
screenshots.  It drives the real MicroOS shell with synthetic touch /
mouse / key events through the same code path as the device input layer.

    python3 tests/sim.py --size 480x320 --out /tmp/shots
"""
import argparse
import os
import shutil
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("MOS_SIMULATOR", "1")
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")


class Script:
    """Feeds a list of steps to Shell.run(). A step is ('ev', Ev) | ('wait', s) |
    ('shot', name) | ('call', fn) | ('until', fn, timeout)."""

    def __init__(self, steps, outdir=None):
        self.steps = list(steps)
        self.outdir = outdir
        self.wait_until = 0
        self.log = []

    def next_events(self, shell):
        from microos.core.input import Ev
        now = time.monotonic()
        if now < self.wait_until:
            time.sleep(min(0.02, self.wait_until - now))
            return []
        if not self.steps:
            return None
        step = self.steps.pop(0)
        kind = step[0]
        if kind == "ev":
            return [step[1]]
        if kind == "wait":
            self.wait_until = now + step[1]
            return []
        if kind == "shot":
            shell.frame(None)
            if self.outdir:
                import pygame
                os.makedirs(self.outdir, exist_ok=True)
                pygame.image.save(shell.backend.frame, os.path.join(self.outdir, step[1] + ".png"))
            self.log.append(step[1])
            return []
        if kind == "call":
            step[1](shell)
            return []
        if kind == "until":
            fn, timeout = step[1], step[2]
            if not fn(shell):
                if not hasattr(self, "_until_t"):
                    self._until_t = now
                if now - self._until_t > timeout:
                    raise AssertionError("timeout waiting for %s" % getattr(fn, "__name__", fn))
                self.steps.insert(0, step)
                time.sleep(0.02)
                return []
            if hasattr(self, "_until_t"):
                del self._until_t
            return []
        raise ValueError(kind)


def tap(x, y, src="touch"):
    from microos.core.input import Ev
    return [("ev", Ev("down", x, y, src)), ("ev", Ev("up", x, y, src)), ("wait", 0.05)]


def swipe(x0, y0, x1, y1, steps=8, src="touch"):
    from microos.core.input import Ev
    out = [("ev", Ev("down", x0, y0, src))]
    for i in range(1, steps + 1):
        out.append(("ev", Ev("move", int(x0 + (x1 - x0) * i / steps), int(y0 + (y1 - y0) * i / steps), src)))
        out.append(("wait", 0.01))
    out.append(("ev", Ev("up", x1, y1, src)))
    out.append(("wait", 0.05))
    return out


def key(name, char=""):
    from microos.core.input import Ev
    return [("ev", Ev("key", key=name, char=char)), ("wait", 0.02)]


def make_shell(size, home=None, settings_over=None, rotation=0):
    home = home or tempfile.mkdtemp(prefix="moshome")
    os.environ["MOS_HOME"] = home
    import importlib
    from microos.core import paths
    importlib.reload(paths)
    from microos.core import config
    importlib.reload(config)
    from microos.database import db
    db.close()
    importlib.reload(db)
    s = config.Settings(os.path.join(home, ".config", "microos", "settings.json"))
    s.data.update({"setup.done": True, "display.rotation": rotation})
    if settings_over:
        s.data.update(settings_over)
    from microos.launcher import shell as shmod
    sh = shmod.Shell("headless", size, "normal", s)
    sh.boot.MIN_TIME = 0.1
    return sh, home


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--size", default="480x320")
    ap.add_argument("--out", default="/tmp/mos-shots")
    a = ap.parse_args()
    w, h = (int(v) for v in a.size.split("x"))
    sh, home = make_shell((w, h))
    steps = [("until", lambda s: s.mode == "lock", 10), ("shot", "lock")] + swipe(w // 2, h - 20, w // 2, h // 3) + \
            [("wait", 0.3), ("shot", "home")]
    sc = Script(steps, a.out)
    sh.run(sc)
    print("ok", sc.log)
