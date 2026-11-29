"""Web app + focus mode hand-off, in the simulator.

The browser itself (Chromium in cage) is tested separately by running
rootfs/usr/lib/microos/bin/mos-web under a headless compositor; here we check
MicroOS's side: the Web screen, closing everything, the exit code for
mos-session and resuming afterwards.
"""
import json
import os
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RUN = tempfile.mkdtemp(prefix="mosrun")
os.environ["MOS_RUN_DIR"] = RUN
os.environ["MOS_WEB_FAKE"] = "1"
from sim import make_shell, Script, tap  # noqa

results = []


def check(name, cond, detail=""):
    results.append((name, bool(cond)))
    print(("PASS  " if cond else "FAIL  ") + name + (("   [%s]" % (detail,)) if detail != "" and not cond else ""))


def rect_of(s, rid):
    return next((rc for r, rc, _ in s.ui.prev_regions if r == rid), None)


def main():
    from microos.applications import web
    check("address: domain -> https", web.to_url("wikipedia.org") == "https://wikipedia.org")
    check("address: full URL kept", web.to_url("http://192.168.1.5:8080/x") == "http://192.168.1.5:8080/x")
    check("address: words -> search", web.to_url("pi zero camera", "duckduckgo") == "https://duckduckgo.com/?q=pi+zero+camera")
    check("address: google search", web.to_url("cats", "google").startswith("https://www.google.com/search?q=cats"))

    sh, home = make_shell((800, 480))
    from microos.core import paths
    check("run dir from MOS_RUN_DIR", paths.RUN_DIR == RUN)
    st = {}

    def open_two(s):
        s.launch("notes")
        s.launch("web")

    def type_and_go(s):
        s.apps["web"].text = "example.com"
        r = rect_of(s, "web:go")
        check("Go button on screen", r is not None)
        st["script"].steps[0:0] = tap(r.centerx, r.centery) + [("wait", 0.3)]

    def confirm_shown(s):
        names = [type(d).__name__ for d in s.dialogs]
        check("asks before closing other open apps", "Confirm" in names, names)
        d = s.dialogs[-1]
        d.on_ok()           # press "Open"
        s.dialogs.clear()

    steps = [("until", lambda s: s.mode == "lock", 10), ("call", lambda s: s.unlock()),
             ("call", open_two), ("wait", 0.4), ("shot", "web_screen"),
             ("call", type_and_go), ("call", lambda s: None), ("wait", 0.2), ("call", confirm_shown), ("wait", 0.2)]
    st["script"] = Script(steps, os.environ.get("MOS_SHOTS", "/tmp/mos-shots/web"))
    rc = sh.run(st["script"])
    check("MicroOS exits with code 10 for mos-session", rc == 10, rc)
    req = os.path.join(RUN, "web-request")
    check("web request written", os.path.exists(req) and open(req).read() == "https://example.com")
    res = json.load(open(os.path.join(RUN, "resume.json")))
    check("resume state saved (unlocked, Web)", res.get("unlocked") is True and res.get("app") == "web", res)
    check("all apps were closed", not sh.apps, list(sh.apps))
    check("recent site remembered", sh.settings.get("web.history")[0] == "https://example.com")

    # mos-session would now run the browser, then start MicroOS again:
    os.remove(req)
    sh2, _ = make_shell((800, 480), home=home)
    t0 = time.time()
    seen = {}
    steps2 = [("until", lambda s: s.mode != "boot", 10),
              ("call", lambda s: seen.update(mode=s.mode, app=s.current_app() and s.current_app().info.id,
                                             t=time.time() - t0)),
              ("shot", "web_resumed"), ("call", lambda s: s.close_all_apps())]
    sh2.run(Script(steps2, os.environ.get("MOS_SHOTS", "/tmp/mos-shots/web")))
    check("back from the browser: no lock screen, Web app open", seen.get("mode") == "main" and seen.get("app") == "web", seen)
    check("back from the browser quickly (%.1f s here)" % seen.get("t", 99), seen.get("t", 99) < 3)
    check("resume state used only once", not os.path.exists(os.path.join(RUN, "resume.json")))

    # a resume written while locked must not unlock
    json.dump({"t": time.time(), "unlocked": False, "app": "web"}, open(os.path.join(RUN, "resume.json"), "w"))
    sh3, _ = make_shell((800, 480), home=home)
    seen.clear()
    sh3.run(Script([("until", lambda s: s.mode != "boot", 10), ("call", lambda s: seen.update(mode=s.mode))]))
    check("resume from a locked state still shows the lock screen", seen.get("mode") == "lock", seen)

    failed = [n for n, ok in results if not ok]
    print("%d passed, %d failed" % (len(results) - len(failed), len(failed)))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
