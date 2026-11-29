"""Long-run memory check: open every app, draw frames, close it - many rounds.

After two warm-up rounds (caches fill up: fonts, icons, thumbnails), memory must stay flat.
Reports resident memory (RSS) per round and the Python objects that grew the most.
"""
import gc
import os
import sys
import time
import tracemalloc

os.environ["MOS_SIMULATOR"] = "1"
os.environ.setdefault("MOS_CAMERA_TEST", "1")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import audit_ui as A  # noqa

ROUNDS = int(os.environ.get("MOS_LEAK_ROUNDS", "8"))
SKIP = {"recovery", "terminal", "web"}     # terminal spawns a shell; web hands over to Chromium


def rss_mb():
    with open("/proc/self/statm") as f:
        return int(f.read().split()[1]) * os.sysconf("SC_PAGE_SIZE") / 1048576.0


def one_round(d, apps):
    from microos.core.input import Ev
    W, H = d.size
    for aid in apps:
        d.sh.launch(aid)
        for i in range(6):
            d.frame(Ev("down", W // 2, H // 2, "touch"))
            d.frame(Ev("move", W // 2, H // 2 - 40, "touch"))
            d.frame(Ev("up", W // 2, H // 2 - 40, "touch"))
            d.frame(None)
        d.sh.dialogs.clear()
        d.sh.ui.focus = None
        d.sh.close_all_apps()
        d.sh.go_home()
        d.frame(None)


def main():
    d = A.Driver((800, 480))
    apps = [a for a in sorted(d.sh.apps_info) if a not in SKIP]
    tracemalloc.start(10)
    sizes = []
    snap0 = None
    for r in range(ROUNDS):
        one_round(d, apps)
        gc.collect()
        sizes.append(rss_mb())
        if r == 2:
            snap0 = tracemalloc.take_snapshot()
        print("round %d: RSS %.1f MB" % (r + 1, sizes[-1]))
    snap1 = tracemalloc.take_snapshot()
    growth = sizes[-1] - sizes[2]          # after 3 warm-up rounds (font, icon, text caches fill up)
    per_round = growth / max(1, ROUNDS - 3)
    print("warm-up: %.1f MB -> %.1f MB; then %.1f MB over %d rounds (%.2f MB/round)" % (
        sizes[0], sizes[2], growth, ROUNDS - 3, per_round))
    for st in snap1.compare_to(snap0, "lineno")[:8]:
        print("   ", st)
    py_growth = (sum(st.size for st in snap1.statistics("filename")) -
                 sum(st.size for st in snap0.statistics("filename"))) / 1048576.0
    tail = sizes[-1] - sizes[-5] if len(sizes) >= 5 else growth
    print("Python objects: %+.2f MB after warm-up; process RSS over the last 4 rounds: %+.1f MB" % (py_growth, tail))
    # A leak in MicroOS grows Python objects round after round. One-off RSS steps come from the
    # C allocator (e.g. a background thread's first memory pool) and do not repeat.
    ok = py_growth < 1.0 and tail < 1.5
    print("%s  no memory leak over %d rounds of %d app launches" % ("PASS" if ok else "FAIL", ROUNDS, len(apps)))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
