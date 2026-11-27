"""Screen Cast PC-control end-to-end test (Linux helper, real X server).

A virtual X display (Xvfb) plays the part of the PC. A small pygame window on
it logs every click, scroll and key it receives. The Linux helper script is
downloaded from the cast server exactly as a user would (curl ... | python3 -)
and drives the PC with xdotool. Touch, mouse and keyboard input is fed to the
MicroOS shell in the simulator, and we check what arrives on the "PC".

Needs: Xvfb, xdotool. The Windows PowerShell helper is NOT covered here.
"""
import json
import os
import shutil
import ssl
import subprocess
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from sim import make_shell, Script, tap, swipe  # noqa

DISPLAY = ":77"
PW, PH = 1280, 720
results = []

TARGET = r'''
import json, os, sys
os.environ["SDL_VIDEODRIVER"] = "x11"
import pygame
pygame.init()
s = pygame.display.set_mode((%d, %d), pygame.NOFRAME)
pygame.key.start_text_input()
log = open(sys.argv[1], "a", buffering=1)
while True:
    for e in pygame.event.get():
        d = None
        if e.type == pygame.MOUSEBUTTONDOWN and e.button in (1, 3):
            d = {"t": "down", "b": e.button, "x": e.pos[0], "y": e.pos[1]}
        elif e.type == pygame.MOUSEBUTTONUP and e.button in (1, 3):
            d = {"t": "up", "b": e.button, "x": e.pos[0], "y": e.pos[1]}
        elif e.type == pygame.MOUSEWHEEL:
            d = {"t": "wheel", "y": e.y}
        elif e.type == pygame.TEXTINPUT:
            d = {"t": "text", "s": e.text}
        elif e.type == pygame.KEYDOWN:
            d = {"t": "key", "k": pygame.key.name(e.key), "ctrl": bool(e.mod & pygame.KMOD_CTRL)}
        if d:
            log.write(json.dumps(d) + "\n")
    s.fill((40, 40, 60))
    pygame.display.flip()
    pygame.time.wait(10)
''' % (PW, PH)


def check(name, cond, detail=""):
    results.append((name, bool(cond)))
    print(("PASS  " if cond else "FAIL  ") + name + (("   [%s]" % (detail,)) if detail and not cond else ""))


def main():
    for tool in ("Xvfb", "xdotool"):
        if not shutil.which(tool):
            print("SKIP: %s not installed" % tool)
            return 0
    work = os.environ.get("MOS_TMP", "/tmp/mos-castctl")
    os.makedirs(work, exist_ok=True)
    logf = os.path.join(work, "pc-events.log")
    open(logf, "w").close()
    env = dict(os.environ, DISPLAY=DISPLAY)
    env.pop("SDL_VIDEODRIVER", None)
    xvfb = subprocess.Popen(["Xvfb", DISPLAY, "-screen", "0", "%dx%dx24" % (PW, PH), "-nolisten", "tcp"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    procs = [xvfb]
    time.sleep(1.0)
    tpath = os.path.join(work, "target.py")
    open(tpath, "w").write(TARGET)
    procs.append(subprocess.Popen([sys.executable, tpath, logf], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
    time.sleep(1.5)

    def events():
        return [json.loads(x) for x in open(logf) if x.strip()]

    def mouse_pos():
        o = subprocess.run(["xdotool", "getmouselocation"], env=env, capture_output=True, text=True).stdout
        d = dict(p.split(":") for p in o.split() if ":" in p)
        return int(d["x"]), int(d["y"])

    size = (480, 320)
    sh, home = make_shell(size)
    ctx = ssl._create_unverified_context()
    base = "https://127.0.0.1:8443"
    st = {}
    # image rect of a 1280x720 frame on a 480x320 screen: 480x270 at y=25
    ix, iy, iw, ih = 0, 25, 480, 270

    def to_pi(fx, fy):
        return int(ix + fx * iw), int(iy + fy * ih)

    def near(a, b, tol=12):
        return abs(a[0] - b[0]) <= tol and abs(a[1] - b[1]) <= tol

    def install_cast(s):
        from microos.store import catalog
        catalog.install_folder(os.path.join(catalog.catalog_dir(), "cast"))
        s.reload_apps()

    def start_helper(s):
        cast = s.apps["cast"]
        pin = cast.server.pin
        st["pin"] = pin
        try:
            urllib.request.urlopen(base + "/control.py?pin=x" + pin, context=ctx, timeout=5)
            check("helper download refused without the right code", False)
        except urllib.error.HTTPError as e:
            check("helper download refused without the right code", e.code == 403)
        script = urllib.request.urlopen(base + "/control.py?pin=" + pin, context=ctx, timeout=5).read().decode()
        check("Linux helper served with address and code filled in", base in script and pin in script and "__PIN__" not in script)
        ps1 = urllib.request.urlopen(base + "/control.ps1?pin=" + pin, context=ctx, timeout=5).read().decode()
        check("Windows helper served (not run in this test)", "SendInput" in ps1 and pin in ps1)
        # same as the user's   curl -sk URL | python3 -
        p = subprocess.Popen("curl -sk '%s/control.py?pin=%s' | %s -" % (base, pin, sys.executable), shell=True, env=env,
                             stdout=open(os.path.join(work, "helper.log"), "w"), stderr=subprocess.STDOUT)
        procs.append(p)
        import pygame
        img = pygame.Surface((PW, PH))
        img.fill((20, 60, 140))
        f = os.path.join(home, "frame.jpg")
        pygame.image.save(img, f)
        data = open(f, "rb").read()

        def pump():   # a real PC sends frames continuously; keep doing that like the browser page does
            while not st.get("stop"):
                try:
                    urllib.request.urlopen(urllib.request.Request(base + "/frame?pin=" + pin, data=data, method="POST"),
                                           context=ctx, timeout=10).read()
                except Exception:
                    pass
                time.sleep(0.5)
        import threading
        threading.Thread(target=pump, daemon=True).start()

    def wait_helper(s):
        return s.apps["cast"].server.helper_active() and s.apps["cast"].server.frame is not None

    def mark(name):
        return ("call", lambda s: st.__setitem__(name, len(events())))

    def since(name):
        return events()[st[name]:]

    def settle(sec=0.8):
        return ("wait", sec)

    def chk_tap(s):
        ev = since("tap")
        downs = [e for e in ev if e["t"] == "down"]
        check("tap on the Pi = left click on the PC", downs and downs[0]["b"] == 1, ev)
        check("tap lands at the same spot on the PC", downs and near((downs[0]["x"], downs[0]["y"]), (320, 180)), downs)

    def chk_long(s):
        ev = since("long")
        downs = [e for e in ev if e["t"] == "down"]
        check("long press on the Pi = right click on the PC", downs and downs[0]["b"] == 3, ev)

    def chk_drag(s):
        ev = since("drag")
        d = [e for e in ev if e["t"] == "down"]
        u = [e for e in ev if e["t"] == "up"]
        ok = d and u and d[0]["b"] == 1 and near((d[0]["x"], d[0]["y"]), (256, 360)) and near((u[-1]["x"], u[-1]["y"]), (1024, 360))
        check("drag on the Pi = press, move, release on the PC", ok, ev)

    def chk_scroll(s):
        ev = since("scroll")
        w = [e for e in ev if e["t"] == "wheel"]
        check("scroll mode: dragging up/down scrolls the PC", w and not [e for e in ev if e["t"] == "down"], ev)
        s.apps["cast"].scroll_mode = False

    def chk_mouse(s):
        check("mouse on the Pi moves the PC pointer", near(mouse_pos(), (960, 540), 16), mouse_pos())
        ev = since("mouse")
        check("mouse right-click on the Pi = right click on the PC", [e for e in ev if e["t"] == "down" and e["b"] == 3], ev)
        check("mouse wheel on the Pi scrolls the PC", [e for e in ev if e["t"] == "wheel"], ev)

    def chk_keys(s):
        if os.environ.get("DBG"):
            print("DBG app", s.current_app(), s.mode, "pushed", s.apps["cast"].server.events[-8:])
        ev = since("keys")
        text = "".join(e["s"] for e in ev if e["t"] == "text")
        check("typing on the Pi types on the PC", "Hi!" in text, text)
        check("Enter / Backspace reach the PC", any(e["t"] == "key" and e["k"] == "return" for e in ev)
              and any(e["t"] == "key" and e["k"] == "backspace" for e in ev), ev)
        check("Ctrl+A shortcut reaches the PC", any(e["t"] == "key" and e["k"] == "a" and e["ctrl"] for e in ev), ev)
        check("keys are not also used by the Pi while controlling", s.current_app() is s.apps["cast"])

    def chk_osk(s):
        if os.environ.get("DBG"):
            print("DBG osk", s.ui.focus, s.apps["cast"].server.events[-3:], s.current_app())
        ev = since("osk")
        text = "".join(e["s"] for e in ev if e["t"] == "text")
        check("on-screen keyboard shows while Keyboard is on", s.osk_visible())
        check("on-screen keyboard types on the PC", "q" in text, (text, ev))

    from microos.core.input import Ev

    def tap_osk(s):
        # find the "q" key of the on-screen keyboard (as drawn last frame) and tap it
        r = next((rc for rid, rc, _ in s.ui.prev_regions if rid == "osk:k:q"), None)
        check("on-screen keyboard key found", r is not None)
        if r is not None:
            if os.environ.get("DBG"):
                print("DBG key rect", r, "hit", s.ui.hit(r.centerx, r.centery), "screen", s.canvas.get_size())
                orig = s.osk._emit
                s.osk._emit = lambda ui, c, b: (print("DBG emit", c), orig(ui, c, b))
            st["script"].steps[0:0] = tap(r.centerx, r.centery)

    lp = 0.75
    cx, cy = to_pi(0.25, 0.25)
    steps = [("until", lambda s: s.mode == "lock", 10), ("call", lambda s: s.unlock()), ("call", install_cast),
             ("call", lambda s: s.launch("cast")), ("wait", 0.5), ("call", start_helper),
             ("until", wait_helper, 15), settle(1.0),
             mark("tap")] + tap(cx, cy) + [settle(), ("call", chk_tap),
             mark("long"), ("ev", Ev("down", *to_pi(0.6, 0.6), "touch")), ("wait", lp), ("ev", Ev("up", *to_pi(0.6, 0.6), "touch")),
             settle(), ("call", chk_long),
             mark("drag")] + swipe(*to_pi(0.2, 0.5), *to_pi(0.8, 0.5), steps=12) + [settle(), ("call", chk_drag),
             ("call", lambda s: setattr(s.apps["cast"], "scroll_mode", True)),
             mark("scroll")] + swipe(*to_pi(0.5, 0.8), *to_pi(0.5, 0.2), steps=12) + [settle(), ("call", chk_scroll),
             ("call", lambda s: os.environ.get("DBG") and print("DBG before mouse", s.current_app())), mark("mouse"), ("ev", Ev("hover", *to_pi(0.75, 0.75), "mouse")), ("wait", 0.1),
             ("call", lambda s: os.environ.get("DBG") and print("DBG after hover", s.current_app())),
             ("ev", Ev("rclick", *to_pi(0.75, 0.75), "mouse")), ("wait", 0.1),
             ("call", lambda s: os.environ.get("DBG") and print("DBG after rclick", s.current_app())),
             ("ev", Ev("wheel", *to_pi(0.75, 0.75), "mouse", dy=-1)), settle(),
             ("call", lambda s: os.environ.get("DBG") and print("DBG after wheel", s.current_app())), ("call", chk_mouse),
             mark("keys")]
    for ch, name in (("H", "h"), ("i", "i"), ("!", "1")):
        steps += [("ev", Ev("key", key=name, char=ch, mods={"shift"} if ch != "i" else ())), ("wait", 0.05),
                  ("call", lambda s, c=ch: os.environ.get("DBG") and print("DBG after key", c, s.current_app(), s.apps["cast"].server.events[-1:]))]
    steps += [("ev", Ev("key", key="enter", char="\n")), ("wait", 0.05), ("ev", Ev("key", key="backspace")), ("wait", 0.05),
              ("ev", Ev("key", key="a", mods={"ctrl"})), settle(1.2), ("call", chk_keys),
              ("call", lambda s: setattr(s.apps["cast"], "keyboard_on", True)), ("wait", 0.3),
              mark("osk"), ("call", tap_osk), ("wait", 0.3)]
    steps += [settle(1.2), ("call", chk_osk), ("call", lambda s: s.close_all_apps())]
    crashes = []
    orig = sh._crash
    sh._crash = lambda a, e: (crashes.append((a, e)), orig(a, e))
    try:
        st["script"] = Script(steps, os.path.join(work, "shots"))
        sh.run(st["script"])
    finally:
        st["stop"] = True
        for p in reversed(procs):
            p.terminate()
    check("no crash", not crashes, crashes)
    failed = [n for n, ok in results if not ok]
    print("%d passed, %d failed" % (len(results) - len(failed), len(failed)))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
