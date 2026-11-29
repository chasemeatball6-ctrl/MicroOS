"""Regression tests for bugs found in the 1.0.5 audit (each one reproduced first)."""
import http.server
import json
import os
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from sim import make_shell  # noqa

results = []


def check(name, cond, detail=""):
    results.append((name, bool(cond)))
    print(("PASS  " if cond else "FAIL  ") + name + (("   [%s]" % (detail,)) if detail != "" and not cond else ""))


def boot(size=(800, 480)):
    sh, home = make_shell(size)
    sh.boot.MIN_TIME = 0.0
    t0 = time.time()
    while sh.mode != "lock" and time.time() - t0 < 10:
        sh.frame(None)
    sh.unlock()
    sh.frame(None)
    return sh


def test_scroll_reset_while_drawing():
    """Settings > Notifications > 'Notification history' crashed (scroll state dropped mid-draw)."""
    sh = boot()
    sh.launch("settings")
    a = sh.apps["settings"]
    a.cat, a.sub = "notifications", None
    crashes = []
    orig = sh._crash
    sh._crash = lambda app, e: (crashes.append(repr(e)), orig(app, e))
    sh.frame(None)
    from microos.core.input import Ev
    target = None
    for rid, rc, _ in sh.ui.prev_regions:
        if rid.startswith("set:page:row"):
            target = target or rc
    # tap every row of the page; one of them switches to the history view
    for rid, rc, _ in list(sh.ui.prev_regions):
        if rid.startswith("set:page:row"):
            a.cat, a.sub = "notifications", None
            sh.frame(None)
            sh.frame(Ev("down", rc.centerx, rc.centery, "touch"))
            sh.frame(Ev("up", rc.centerx, rc.centery, "touch"))
            sh.frame(None)
            sh.dialogs.clear()
    check("Settings > Notifications: every row works without crashing", not crashes, crashes)


def test_auto_update_check():
    """Settings > Updates > 'Check automatically' did nothing."""
    class H(http.server.BaseHTTPRequestHandler):
        hits = 0

        def do_GET(self):
            H.hits += 1
            body = json.dumps({"versions": [{"version": "9.9.9", "url": "http://x/y.mosupd"}]}).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass
    srv = http.server.HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    os.environ["no_proxy"] = os.environ["NO_PROXY"] = "127.0.0.1"
    sh = boot()
    sh.settings.set("update.server", "http://127.0.0.1:%d/index.json" % srv.server_port)
    sh._auto_update_check()
    check("auto check off: no request", H.hits == 0)
    sh.settings.set("update.auto_check", True)
    sh._auto_update_check()
    t0 = time.time()
    while getattr(sh, "_upd_task", None) and not sh._upd_task.done and time.time() - t0 < 10:
        time.sleep(0.05)
    sh._auto_update_check()
    check("auto check on: update server asked once", H.hits == 1, H.hits)
    check("newer version -> notification", any(n.key == "update:available" for n in sh.notifications.items))
    sh._auto_update_check()
    check("not asked again within a day", H.hits == 1, H.hits)
    srv.shutdown()


def test_field_scrolls_above_keyboard():
    """Settings > Keyboard test field near the bottom of the page was covered by the keyboard."""
    os.environ["MOS_SIMULATOR"] = "1"
    import audit_ui as A
    for size in [(480, 320), (320, 240)]:
        d = A.Driver(size)
        sc = [x for x in A.screens(d) if x.name == "settings:keyboard"][0]
        d.reset(sc)
        st = d.sh.ui.state["set:page"]
        found = None
        for off in range(0, 2000, 10):
            st["off"] = off
            d.frame(None)
            f = [(fid, rc) for fid, rc, k, o in d.sh.ui.text_inputs]
            if f and f[0][1].top < st["rect"].bottom - 5:
                found = f[0]
                break
        check("%dx%d: test field found" % size, found is not None)
        if not found:
            continue
        fid, rc = found
        d.tap(rc.centerx, min(rc.bottom, st["rect"].bottom) - 3)
        d.settle(0.5)
        kb, rc2 = d.sh.osk_rect(), d.rect_of(fid)
        check("%dx%d: focused field scrolled fully above the keyboard" % size,
              kb is not None and rc2 is not None and rc2.bottom <= kb.top)
        check("%dx%d: typing works there" % size, d.type_text("Ab1!") and d.sh.ui.cursor.get(fid) == 4)


def test_buttons_reachable():
    """Camera top buttons, calendar days and music controls were covered by other elements."""
    os.environ["MOS_SIMULATOR"] = "1"
    os.environ["MOS_CAMERA_TEST"] = "1"
    import audit_ui as A
    from microos.core.input import Ev
    d = A.Driver((800, 480))
    sc = [x for x in A.screens(d) if x.name == "app:camera"][0]
    d.reset(sc)
    d.tap_rid("cam:back")
    d.settle(0.3)
    check("camera: Back button leaves the camera (800x480)", d.sh.current_app() is None or d.sh.current_app().info.id != "camera")
    sc = [x for x in A.screens(d) if x.name == "app:calendar"][0]
    d.reset(sc)
    cal = d.sh.apps["calendar"]
    day = 1 if cal.day.day != 1 else 2
    d.tap_rid("cal:d:%d" % day)
    check("calendar: tapping a day selects it", cal.day.day == day, cal.day)
    m0 = cal.month
    rc = d.rect_of("cal:d:10")
    d.frame(Ev("down", rc.centerx, rc.centery, "touch"))
    for i in range(1, 9):
        d.frame(Ev("move", rc.centerx - i * 20, rc.centery, "touch"))
    d.frame(Ev("up", rc.centerx - 160, rc.centery, "touch"))
    d.settle()
    check("calendar: swipe starting on a day changes the month", cal.month != m0, (m0, cal.month))
    for size in [(320, 240), (480, 320)]:
        d2 = A.Driver(size)
        sc = [x for x in A.screens(d2) if x.name == "app:music"][0]
        d2.reset(sc)
        rects = {rid: rc for rid, rc in d2.regions() if rid in ("music:prev", "music:play", "music:next")}
        ok = all(d2.sh.ui.hit(*rc.center) == rid for rid, rc in rects.items()) and len(rects) == 3
        check("music %dx%d: prev/play/next each tappable" % size, ok, {k: d2.sh.ui.hit(*v.center) for k, v in rects.items()})


def test_wake_interrupts_input_wait():
    """Background results (Wi-Fi scan, downloads) only showed at the next timeout: wake() did not
    interrupt the evdev wait on the device."""
    from microos.touch.evdev_source import EvdevSource
    src = EvdevSource()
    threading.Timer(0.2, src.wake).start()
    t = time.monotonic()
    src.read(5.0)
    dt = time.monotonic() - t
    check("wake() ends the input wait at once (%.2f s, would be 5 s)" % dt, dt < 1.0)


if __name__ == "__main__":
    test_wake_interrupts_input_wait()
    test_buttons_reachable()
    test_field_scrolls_above_keyboard()
    test_scroll_reset_while_drawing()
    test_auto_update_check()
    failed = [n for n, ok in results if not ok]
    print("%d passed, %d failed" % (len(results) - len(failed), len(failed)))
    sys.exit(1 if failed else 0)
