"""Smoke test run INSIDE the built image (ARM, via qemu-user) by
build/test_image.sh: boots the real interface headless, unlocks, opens and
closes every app, rotates the screen, and reports timings."""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("MOS_CAMERA_TEST", "1")
from sim import make_shell, Script, tap  # noqa

t0 = time.time()
sh, home = make_shell((480, 320))
print("boot shell constructed in %.1fs" % (time.time() - t0))
crashes = []
orig = sh._crash
sh._crash = lambda a, e: (crashes.append(a), orig(a, e))
ids = sorted(sh.apps_info)
times = {}


def opener(aid):
    def f(s):
        times[aid] = time.time()
        s.launch(aid)
    return f


def closer(aid):
    def f(s):
        times[aid] = time.time() - times[aid]
        s.close_app(aid)
        s.dialogs.clear()
    return f


out = os.environ.get("MOS_SHOTS")
steps = [("until", lambda s: s.mode == "lock", 120), ("call", lambda s: print("boot to lock screen %.1fs" % (time.time() - t0))),
         ("shot", "lock"), ("call", lambda s: s.unlock()), ("wait", 0.2), ("shot", "home")]
for aid in ids:
    steps += [("call", opener(aid)), ("wait", 0.3)] + tap(240, 160) + [("call", closer(aid))]
steps += [("call", lambda s: s.settings.set("display.rotation", 90)), ("wait", 0.3), ("shot", "home_rot90"),
          ("call", lambda s: s.settings.set("display.rotation", 0))]
sc = Script(steps, out)
sh.run(sc)
for aid in ids:
    print("app %-12s %s %.2fs" % (aid, "CRASH" if aid in crashes else "ok   ", times.get(aid, 0)))
print("summary: %d apps, %d crashes, total %.1fs" % (len(ids), len(crashes), time.time() - t0))
sys.exit(1 if crashes else 0)
