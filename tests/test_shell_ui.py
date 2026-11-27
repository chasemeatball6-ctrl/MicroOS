"""Exercise shell screens (lock/PIN, home, drawer, search, shade, recents,
power menu, folder, edit mode, wizard, boot) at several sizes."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from sim import make_shell, Script, tap, swipe, key  # noqa
from microos.core import util  # noqa

OUT = os.environ.get("MOS_SHOTS", "/tmp/mos-shots/shell")
SIZES = [((480, 320), 0), ((320, 480), 0), ((800, 480), 0), ((320, 240), 0), ((1024, 600), 0)]


def run(size, rot):
    sh, home = make_shell(size, rotation=rot, settings_over={"lock.pin": util.hash_pin("1234")})
    sh.boot.MIN_TIME = 1.0
    lw, lh = sh.canvas.get_size()
    tag = "%dx%d" % size
    crashes = []
    orig = sh._crash
    sh._crash = lambda a, e: (crashes.append(a), orig(a, e))
    steps = [("wait", 0.4), ("shot", "boot_" + tag), ("until", lambda s: s.mode == "lock", 10), ("shot", "lock_" + tag)]
    steps += swipe(lw // 2, lh - 10, lw // 2, lh // 3) + [("wait", 0.1), ("shot", "pin_" + tag)]
    for d in "1234":
        steps += key(d, d)
    steps += [("wait", 0.2), ("call", lambda s: assert_mode(s, "main")), ("wait", 0.3), ("shot", "home_" + tag)]
    steps += [("call", lambda s: s.notifications.post("downloads", "Download complete", "photo.jpg")),
              ("call", lambda s: s.notifications.post("camera", "Camera connected", "USB 2.0 Camera")), ("wait", 0.3),
              ("shot", "banner_" + tag)]
    steps += [("call", lambda s: (s.shade.open(), setattr(s.shade, "expanded", True))), ("wait", 0.6), ("shot", "shade_" + tag),
              ("call", lambda s: s.shade.close()), ("wait", 0.6)]
    steps += [("call", lambda s: s.home.open_drawer()), ("wait", 0.6), ("shot", "drawer_" + tag)]
    steps += [("call", lambda s: (setattr(s.home, "drawer_search", "set"))), ("wait", 0.2), ("shot", "search_" + tag),
              ("call", lambda s: s.home.close_overlays()), ("wait", 0.5)]
    steps += [("call", lambda s: (s.launch("notes"), s.launch("calculator"), s.launch("settings"))), ("wait", 0.2),
              ("call", lambda s: s.toggle_recents()), ("wait", 0.3), ("shot", "recents_" + tag),
              ("call", lambda s: s.go_home()), ("wait", 0.3)]
    steps += [("call", lambda s: s.open_power_menu()), ("wait", 0.2), ("shot", "power_" + tag), ("call", lambda s: s.dialogs.clear())]
    steps += [("call", lambda s: (setattr(s.home, "target_page", 1))), ("wait", 0.6), ("shot", "home2_" + tag)]
    steps += [("call", lambda s: setattr(s.home, "folder", (1, 4))), ("wait", 0.2), ("shot", "folder_" + tag),
              ("call", lambda s: setattr(s.home, "folder", None))]
    steps += [("call", lambda s: (setattr(s.home, "target_page", 0), setattr(s.home, "edit", True))), ("wait", 0.6),
              ("shot", "edit_" + tag), ("call", lambda s: setattr(s.home, "edit", False))]
    steps += [("call", lambda s: s.start_wizard()), ("wait", 0.2), ("shot", "wizard0_" + tag)]
    for i in (5, 8, 9):
        steps += [("call", lambda s, i=i: setattr(s.wizard, "i", i)), ("wait", 0.15), ("shot", "wizard%d_%s" % (i, tag))]
    steps += [("call", lambda s: s.finish_wizard()), ("wait", 0.2)]
    steps += [("call", lambda s: s.show_system_screen("shutdown")), ("shot_raw", "shutdown_" + tag)]
    steps = [x if x[0] != "shot_raw" else ("call", lambda s, n=x[1]: save_raw(s, n)) for x in steps]
    Script(steps, OUT).__class__
    sc = Script(steps, OUT)
    sh.run(sc)
    return crashes


def save_raw(s, name):
    import pygame
    pygame.image.save(s.backend.frame, os.path.join(OUT, name + ".png"))


def assert_mode(s, m):
    assert s.mode == m, "expected mode %s got %s" % (m, s.mode)


if __name__ == "__main__":
    bad = []
    for size, rot in SIZES:
        c = run(size, rot)
        print("%s: %s" % (size, "OK" if not c else c))
        bad += c
    sys.exit(1 if bad else 0)
