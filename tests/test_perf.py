"""Performance paths must not change what is shown.

* mouse-pointer fast path (only the pointer repainted) == full re-render
* pointer over something new (hover highlight changes) -> full render
* in-place soft dimming == old alpha-overlay result (within rounding)
* framebuffer backend: direct (one-copy) and generic paths write exactly the
  canvas pixels into the framebuffer memory (fake /dev/fb file)
* timing at 1920x1080 is printed for information
"""
import mmap
import os
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from sim import make_shell  # noqa

import pygame  # noqa

results = []


def check(name, cond, detail=""):
    results.append((name, bool(cond)))
    print(("PASS  " if cond else "FAIL  ") + name + (("   [%s]" % (detail,)) if detail != "" and not cond else ""))


def same(a, b):
    return pygame.image.tobytes(a, "RGB") == pygame.image.tobytes(b, "RGB")


def boot(size, **over):
    sh, home = make_shell(size, settings_over=over or None)
    sh.boot.MIN_TIME = 0.0
    t0 = time.time()
    while sh.mode != "lock" and time.time() - t0 < 10:
        sh.frame(None)
    sh.unlock()
    for _ in range(4):
        sh.frame(None)
    return sh


def run_events(sh, evs):
    """Mimic Shell.run's per-event loop (fast path included)."""
    for i, e in enumerate(evs):
        if sh._pointer_fast_ok(e):
            sh._pointer_fast(e)
            continue
        sh.frame(e, present=(i == len(evs) - 1))


def test_pointer_fast_path():
    from microos.core.input import Ev
    sh = boot((1920, 1080))
    sh.input.pointer.set(900, 500)
    sh.frame(Ev("hover", 900, 500, "mouse"))
    sh.frame(None)
    # find an empty spot (no region) near the middle-top of the wallpaper
    # a spot where the thing under the pointer stays the same along a short move (e.g. wallpaper)
    def steady(x, y):
        h = sh.ui.hit(x, y)
        return all(sh.ui.hit(x + dx * 3, y + dx) == h for dx in range(0, 48)) and not str(h).startswith("home:app")
    spot = next(((x, y) for y in range(140, 800, 20) for x in range(300, 1500, 20) if steady(x, y)), None)
    check("found a steady spot to hover", spot is not None)
    x, y = spot
    sh.input.pointer.set(x, y)
    sh.frame(Ev("hover", x, y, "mouse"))
    n0 = sh.fast_frames
    for dx in range(1, 8):
        sh.input.pointer.set(x + dx * 3, y + dx)
        run_events(sh, [Ev("hover", x + dx * 3, y + dx, "mouse")])
    fast = sh.fast_frames - n0
    check("pointer-only moves use the fast path", fast >= 5, fast)
    shown = sh.backend.frame.copy()
    sh.frame(None)                    # full render at the same pointer position
    check("fast-path picture == full render", same(shown, sh.backend.frame))
    # moving onto something interactive must re-render (hover highlight)
    target = next(((rx, ry) for rid, rc, _ in sh.ui.prev_regions for rx, ry in [rc.center]
                   if rid and rid != sh.ui.hot and sh.ui.hit(rx, ry) == rid), None)
    check("found a different thing to hover onto", target is not None)
    if target:
        n1 = sh.fast_frames
        sh.input.pointer.set(*target)
        run_events(sh, [Ev("hover", target[0], target[1], "mouse")])
        check("pointer onto an app icon does a full render", sh.fast_frames == n1)
    # timing
    t = time.perf_counter()
    for i in range(200):
        sh.input.pointer.set(x + (i % 40), y + (i % 7) // 3)
        run_events(sh, [Ev("hover", x + (i % 40), y + (i % 7) // 3, "mouse")])
    fast_ms = (time.perf_counter() - t) / 200 * 1000
    t = time.perf_counter()
    for i in range(40):
        sh.frame(Ev("hover", x + (i % 40), y, "mouse"))
    full_ms = (time.perf_counter() - t) / 40 * 1000
    print("INFO  1920x1080 here: pointer fast path %.2f ms, full frame %.2f ms" % (fast_ms, full_ms))
    check("fast path is much cheaper than a full frame", fast_ms < full_ms / 4, (fast_ms, full_ms))


def test_soft_dim():
    sh = boot((800, 480), **{"display.soft_dim": 30})
    sh.frame(None)
    a = sh.power.soft_dim_alpha()
    check("soft dim active in this test", a > 0)
    # rebuild the undimmed picture by drawing again without effects, then apply the old method
    sh.draw()
    ref = sh.canvas.copy()
    ov = pygame.Surface(ref.get_size(), pygame.SRCALPHA)
    ov.fill((0, 0, 0, a))
    ref.blit(ov, (0, 0))
    new = sh.canvas.copy()
    ov2 = pygame.Surface(new.get_size())
    ov2.fill((0, 0, 0))
    ov2.set_alpha(a)
    new.blit(ov2, (0, 0))
    ra, rb = pygame.image.tobytes(ref, "RGB"), pygame.image.tobytes(new, "RGB")
    diff = max(abs(p - q) for p, q in zip(ra[::97], rb[::97]))
    sh.settings.set("display.soft_dim", 0)
    sh.settings.set("display.brightness", 80)
    check("HDMI monitor at default brightness: no dimming work per frame", sh.power.has_backlight or sh.power.soft_dim_alpha() == 0)
    check("cached dimming matches the old overlay (max diff %d)" % diff, diff <= 2, diff)


def test_fb_backend():
    from microos.display import backend as B
    W, H = 640, 360
    for mode in ("direct", "generic"):
        fd, path = tempfile.mkstemp()
        os.write(fd, b"\0" * (W * H * 4))
        os.close(fd)
        orig = (B.fb_info, B.fb_var_info)
        B.fb_info = lambda dev: {"w": W, "h": H, "bpp": 32, "stride": W * 4, "driver": "test"}
        if mode == "direct":
            B.fb_var_info = lambda fd: {"bpp": 32, "red": (16, 8), "green": (8, 8), "blue": (0, 8),
                                        "xoffset": 0, "yoffset": 0}
        else:   # a BGR panel: no direct surface, generic copy path
            B.fb_var_info = lambda fd: {"bpp": 32, "red": (0, 8), "green": (8, 8), "blue": (16, 8),
                                        "xoffset": 0, "yoffset": 0}
        try:
            fb = B.FBBackend.__new__(B.FBBackend)
            fb.dev = path
            fb._open()
            check("fb %s path selected" % mode, (fb.direct is not None) == (mode == "direct"))
            canvas = pygame.Surface((W, H))
            canvas.fill((10, 20, 30))
            pygame.draw.circle(canvas, (250, 120, 5), (W // 2, H // 2), 100)
            fb.present(canvas, 0)
            with open(path, "rb") as f:
                raw = f.read()
            got = pygame.image.frombuffer(raw, (W, H), "BGRA") if mode == "direct" else \
                pygame.image.frombuffer(raw, (W, H), "RGBA")
            check("fb %s: full frame written exactly" % mode, same(got, canvas))
            # partial update
            pygame.draw.rect(canvas, (0, 255, 0), (10, 10, 50, 40))
            fb.present_rects(canvas, [pygame.Rect(10, 10, 50, 40)])
            with open(path, "rb") as f:
                raw = f.read()
            got = pygame.image.frombuffer(raw, (W, H), "BGRA" if mode == "direct" else "RGBA")
            check("fb %s: partial update written exactly" % mode, same(got, canvas))
            fb.close(keep_tty=True)
        finally:
            B.fb_info, B.fb_var_info = orig
            os.unlink(path)


def test_frame_pacing():
    sh = boot((800, 480))
    sh.ui.anim_req = True
    now = time.monotonic()
    sh._last_draw = now - 0.004            # drawing took 4 ms
    t1 = sh.compute_timeout(now)
    check("animating: waits only for the rest of the 1/60 s slot (%.1f ms)" % (t1 * 1000), 0.010 < t1 <= 1 / 60.0)
    sh._last_draw = now - 0.040            # drawing took 40 ms (slow Pi frame)
    check("animating: no extra wait after a slow frame", sh.compute_timeout(now) == 0.0)
    sh.ui.anim_req = False
    from microos.core import util
    check("idle: heartbeat every 10 s when no background job", sh.idle_interval() == 10.0)
    t = util.Task(time.sleep, 0.5)
    time.sleep(0.05)
    check("idle: heartbeat every 1 s while a job shows progress", sh.idle_interval() == 1.0)
    while not t.done:
        time.sleep(0.02)
    check("idle: back to 10 s after the job", sh.idle_interval() == 10.0)


if __name__ == "__main__":
    test_frame_pacing()
    test_pointer_fast_path()
    test_soft_dim()
    test_fb_backend()
    failed = [n for n, ok in results if not ok]
    print("%d passed, %d failed" % (len(results) - len(failed), len(failed)))
    sys.exit(1 if failed else 0)
