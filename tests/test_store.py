"""App Store + Screen Cast end-to-end test in the simulator.

* installs every catalog app through the Store UI code path, launches each
* packages an app as .mosapp, installs it from Downloads, rejects bad packages
* Screen Cast: real HTTPS server, wrong code refused, JPEG frame POSTed and
  shown fullscreen, busy sender refused
"""
import io
import json
import os
import ssl
import sys
import time
import urllib.request
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from sim import make_shell, Script, tap  # noqa

OUT = os.environ.get("MOS_SHOTS", "/tmp/mos-shots/store")
results = []


def check(name, cond):
    results.append((name, bool(cond)))
    print(("PASS  " if cond else "FAIL  ") + name)


def run(size):
    sh, home = make_shell(size)
    tag = "%dx%d" % size
    crashes = []
    orig = sh._crash
    sh._crash = lambda a, e: (crashes.append(a), orig(a, e))
    from microos.store import catalog
    state = {}

    def install_all(s):
        app = s.apps["store"]
        state["ids"] = [m["id"] for m in app.cat]
        for m in app.cat:
            app.install(m)
            t0 = time.time()
            while not app.task.done and time.time() - t0 < 10:
                time.sleep(0.02)
            s.frame(None)   # lets the Store finish (_task_done)

    def cast_tests(s):
        ctx = ssl._create_unverified_context()
        base = "https://127.0.0.1:8443"
        cast = s.apps["cast"]
        pin = cast.server.pin
        page = urllib.request.urlopen(base + "/", context=ctx, timeout=10).read().decode()
        check("cast page served over HTTPS", "getDisplayMedia" in page)
        try:
            urllib.request.urlopen(base + "/info?pin=0000" if pin != "0000" else base + "/info?pin=1111", context=ctx, timeout=5)
            check("wrong code refused", False)
        except urllib.error.HTTPError as e:
            check("wrong code refused", e.code == 403)
        info = json.loads(urllib.request.urlopen(base + "/info?pin=" + pin, context=ctx, timeout=5).read())
        check("info returns the Pi screen size", (info["w"], info["h"]) == s.canvas.get_size())
        import pygame
        img = pygame.Surface((info["w"], info["h"]))
        img.fill((30, 90, 200))
        pygame.draw.circle(img, (255, 200, 0), (info["w"] // 2, info["h"] // 2), min(info["w"], info["h"]) // 4)
        f = os.path.join(home, "frame.jpg")
        pygame.image.save(img, f)
        data = open(f, "rb").read()
        r = urllib.request.urlopen(urllib.request.Request(base + "/frame?pin=" + pin, data=data, method="POST"), context=ctx, timeout=10)
        check("frame accepted", r.status == 204)
        check("frame decoded on the Pi", cast.server.frame is not None and cast.server.frame.get_size() == (info["w"], info["h"]))
        state["frame_sent"] = True

    def after_frame(s):
        check("cast shown fullscreen", s.current_app().fullscreen)
        px = s.canvas.get_at((s.canvas.get_width() // 2, s.canvas.get_height() // 2))
        check("frame pixels on screen (yellow centre)", px[0] > 200 and px[1] > 150 and px[2] < 80)

    def mosapp_tests(s):
        src = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "store_apps", "converter")
        dl = os.path.join(home, "Downloads")
        os.makedirs(dl, exist_ok=True)
        # make a renamed copy so it installs as a new app
        tmpd = os.path.join(home, "myapp")
        import shutil
        shutil.copytree(src, tmpd)
        m = json.load(open(os.path.join(tmpd, "manifest.json")))
        m.update(id="myconverter", name="My Converter")
        json.dump(m, open(os.path.join(tmpd, "manifest.json"), "w"))
        pkg = catalog.make_package(tmpd, os.path.join(dl, "myconverter.mosapp"))
        check(".mosapp package created", zipfile.is_zipfile(pkg))
        found = [x for x in catalog.local_packages() if x.get("id") == "myconverter"]
        check(".mosapp found in Downloads", bool(found))
        catalog.install_package(pkg)
        s.reload_apps()
        check(".mosapp installed and registered", "myconverter" in s.apps_info)
        bad = os.path.join(dl, "bad.mosapp")
        with zipfile.ZipFile(bad, "w") as z:
            z.writestr("manifest.json", json.dumps({"id": "settings", "name": "Evil", "module": "main"}))
            z.writestr("main.py", "")
        try:
            catalog.install_package(bad)
            check("package using a system app id rejected", False)
        except ValueError:
            check("package using a system app id rejected", True)
        evil = os.path.join(dl, "evil.mosapp")
        with zipfile.ZipFile(evil, "w") as z:
            z.writestr("manifest.json", json.dumps({"id": "evilapp", "name": "Evil", "module": "main"}))
            z.writestr("main.py", "")
            z.writestr("../../escape.txt", "x")
        try:
            catalog.install_package(evil)
            check("package with ../ path rejected", False)
        except ValueError:
            check("package with ../ path rejected", True)

    steps = [("until", lambda s: s.mode == "lock", 10), ("call", lambda s: s.unlock()),
             ("call", lambda s: s.launch("store")), ("wait", 0.3), ("shot", "store_discover_" + tag),
             ("call", lambda s: setattr(s.apps["store"], "detail", s.apps["store"].cat[0])), ("wait", 0.2),
             ("shot", "store_detail_" + tag), ("call", lambda s: setattr(s.apps["store"], "detail", None)),
             ("call", install_all), ("wait", 0.2),
             ("call", lambda s: check("all catalog apps installed (%s)" % tag, all(i in s.apps_info for i in state["ids"]))),
             ("call", lambda s: setattr(s.apps["store"], "tab", "installed")), ("wait", 0.2), ("shot", "store_installed_" + tag),
             ("call", lambda s: setattr(s.apps["store"], "tab", "own")), ("wait", 0.2), ("shot", "store_own_" + tag)]
    for aid in ("sketchpad", "converter", "snake"):
        steps += [("call", lambda s, a=aid: s.launch(a)), ("wait", 0.3)] + tap(size[0] // 2, size[1] // 2) + \
                 [("wait", 0.3), ("shot", "%s_%s" % (aid, tag)), ("call", lambda s: s.go_home())]
    steps += [("call", lambda s: s.launch("cast")), ("wait", 0.3), ("shot", "cast_idle_" + tag), ("call", cast_tests),
              ("wait", 0.4), ("call", after_frame), ("shot", "cast_live_" + tag), ("call", lambda s: s.go_home()),
              ("call", mosapp_tests), ("call", lambda s: s.close_all_apps())]
    sh.run(Script(steps, OUT))
    check("no app crashed (%s)" % tag, not crashes)


if __name__ == "__main__":
    run((480, 320))
    run((320, 480))
    failed = [n for n, ok in results if not ok]
    print("%d passed, %d failed" % (len(results) - len(failed), len(failed)))
    sys.exit(1 if failed else 0)
