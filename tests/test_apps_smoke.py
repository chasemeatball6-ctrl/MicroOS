"""Smoke test: open every app at several resolutions/rotations, interact a
little, and fail on any crash.  Saves screenshots for review."""
import os
import sys
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MOS_CAMERA_TEST"] = "1"
from sim import make_shell, Script, tap, swipe, key  # noqa

SIZES = [((480, 320), 0), ((320, 480), 0), ((320, 240), 0), ((800, 480), 0), ((480, 320), 90), ((1024, 600), 0), ((480, 800), 0)]
OUT = os.environ.get("MOS_SHOTS", "/tmp/mos-shots/apps")


def run(size, rot, apps=None, shots=True):
    sh, home = make_shell(size, rotation=rot)
    crashes = []
    orig = sh._crash

    def crash(app_id, exc):
        crashes.append((app_id, traceback.format_exc()))
        orig(app_id, exc)
    sh._crash = crash
    ids = apps or [a.id for a in sorted(sh.apps_info.values(), key=lambda a: a.id)]
    lw, lh = sh.canvas.get_size()
    tag = "%dx%d_r%d" % (size[0], size[1], rot)
    steps = [("until", lambda s: s.mode == "lock", 10), ("call", lambda s: s.unlock()), ("wait", 0.1)]
    for aid in ids:
        steps += [("call", lambda s, a=aid: s.launch(a)), ("wait", 0.25), ("ev", None)]
        # generic interaction: tap centre, scroll, back
        steps += tap(lw // 2, lh // 2) + [("wait", 0.2)]
        if shots:
            steps += [("shot", "%s_%s" % (aid, tag))]
        steps += swipe(lw // 2, lh * 2 // 3, lw // 2, lh // 3) + [("wait", 0.1)]
        steps += [("call", lambda s: s.dialogs.clear()), ("call", lambda s: s.go_home()), ("wait", 0.05)]
    steps = [s for s in steps if not (s[0] == "ev" and s[1] is None)]
    sc = Script(steps, OUT)
    sh.run(sc)
    return crashes


if __name__ == "__main__":
    total = []
    sizes = SIZES if len(sys.argv) < 2 else SIZES[:int(sys.argv[1])]
    for size, rot in sizes:
        c = run(size, rot)
        print("%-12s rot %3d: %d crash(es)" % ("%dx%d" % size, rot, len(c)))
        for app, tb in c:
            print("  CRASH", app, tb.strip().splitlines()[-1])
        total += c
    if total:
        seen = set()
        for app, tb in total:
            if app not in seen:
                seen.add(app)
                print("=" * 60, app)
                print(tb)
        sys.exit(1)
    print("all apps OK")
