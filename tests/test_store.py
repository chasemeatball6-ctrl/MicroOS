"""App Store end-to-end test in the simulator.

* installs every catalog app through the Store UI code path, launches each
* packages an app as .mosapp, installs it from Downloads, rejects bad packages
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
    steps += [("call", mosapp_tests), ("call", lambda s: s.close_all_apps())]
    sh.run(Script(steps, OUT))
    check("no app crashed (%s)" % tag, not crashes)


if __name__ == "__main__":
    run((480, 320))
    run((320, 480))
    failed = [n for n, ok in results if not ok]
    print("%d passed, %d failed" % (len(results) - len(failed), len(failed)))
    sys.exit(1 if failed else 0)
