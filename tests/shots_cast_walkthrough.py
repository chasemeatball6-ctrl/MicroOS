"""Screen Cast walkthrough pictures - real pipeline, not mock-ups.

* A virtual X display (Xvfb) is "the PC". A small generic desktop (wallpaper,
  icons, a Notes window, taskbar) runs on it and writes its own screen to a
  JPEG several times a second.
* The PC browser page is the real cast page from the Pi, opened in Chromium
  (Playwright). Its screen picker is stubbed, because a headless browser has
  no screen to share.
* Those JPEG frames are POSTed to the Pi exactly like the browser page does.
* The real Linux control helper is downloaded from the Pi (curl | python3 -)
  and drives the "PC" with xdotool.
* Touch / keyboard input goes into MicroOS (simulator), so what the pictures
  show on the PC really travelled Pi -> helper -> PC -> frame -> Pi.

The Pi address shown on the Pi screen is an example (192.168.1.42). The
browser opens the Pi as https://microos.local:8443 (the image's mDNS name).
"""
import json
import os
import shutil
import ssl
import subprocess
import sys
import threading
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from sim import make_shell, Script, tap, swipe  # noqa

OUT = os.environ.get("MOS_SHOTS", "/tmp/mos-shots/cast-walkthrough")
DISPLAY = ":78"
PW, PH = 1920, 1080
EXAMPLE = "https://192.168.1.42:8443"
CTX = ssl._create_unverified_context()
BASE = "https://127.0.0.1:8443"

DESKTOP = r'''
import os, sys, time
os.environ["SDL_VIDEODRIVER"] = "x11"
import pygame
pygame.init()
W, H = %d, %d
out = sys.argv[1]
s = pygame.display.set_mode((W, H), pygame.NOFRAME)
pygame.mouse.set_visible(False)
pygame.key.start_text_input()
F = lambda n, b=False: pygame.font.SysFont("dejavusans", n, bold=b)
f18, f22, f28, f40 = F(18), F(22), F(28, True), F(40, True)
text = ""
win = pygame.Rect(560, 170, 820, 560)
drag = None
menu = None
ripples = []
scroll = 0
lines = ["Shopping list", "- milk", "- bread", "- coffee", "", "Ideas", "- build a Pi tablet", "- cast the PC to it",
         "", "Notes from Tuesday", "- call back about the order", "- pick up the parcel", "", "End of list"]
icons = [("Documents", (70, 120, 200)), ("Pictures", (60, 160, 110)), ("Music", (190, 80, 150)), ("Recycle", (110, 110, 120))]
last = 0
def grad():
    g = pygame.Surface((W, H))
    for y in range(H):
        k = y / H
        g.fill((int(18 + 30 * k), int(70 + 40 * k), int(110 + 50 * k)), (0, y, W, 1))
    return g
bg = grad()
while True:
    for e in pygame.event.get():
        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            ripples.append((e.pos, time.time()))
            menu = None
            if pygame.Rect(win.x, win.y, win.w, 56).collidepoint(e.pos):
                drag = (e.pos[0] - win.x, e.pos[1] - win.y)
        elif e.type == pygame.MOUSEBUTTONUP and e.button == 1:
            drag = None
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 3:
            menu = e.pos
            ripples.append((e.pos, time.time()))
        elif e.type == pygame.MOUSEMOTION and drag:
            win.topleft = (e.pos[0] - drag[0], e.pos[1] - drag[1])
        elif e.type == pygame.MOUSEWHEEL:
            scroll = max(0, min(len(lines) - 6, scroll - e.y))
        elif e.type == pygame.TEXTINPUT:
            text += e.text
        elif e.type == pygame.KEYDOWN:
            if e.key == pygame.K_BACKSPACE:
                text = text[:-1]
            elif e.key == pygame.K_RETURN:
                text += "\n"
    s.blit(bg, (0, 0))
    for i, (name, col) in enumerate(icons):
        x, y = 60, 60 + i * 150
        pygame.draw.rect(s, col, (x, y, 90, 80), border_radius=12)
        s.blit(f18.render(name, True, (255, 255, 255)), (x + 45 - f18.size(name)[0] // 2, y + 90))
    # notes window
    pygame.draw.rect(s, (0, 0, 0), win.move(6, 8), border_radius=14)
    pygame.draw.rect(s, (250, 250, 252), win, border_radius=14)
    pygame.draw.rect(s, (225, 228, 236), (win.x, win.y, win.w, 56), border_top_left_radius=14, border_top_right_radius=14)
    s.blit(f22.render("Notes", True, (30, 30, 40)), (win.x + 20, win.y + 15))
    for j, c in enumerate(((230, 80, 80), (230, 180, 60), (80, 190, 90))):
        pygame.draw.circle(s, c, (win.right - 30 - j * 30, win.y + 28), 9)
    y = win.y + 76
    for ln in lines[scroll:scroll + 6]:
        s.blit(f22.render(ln, True, (60, 60, 75)), (win.x + 24, y)); y += 34
    pygame.draw.line(s, (220, 220, 228), (win.x + 20, y + 6), (win.right - 20, y + 6), 2)
    y += 20
    for ln in (text + ("|" if int(time.time() * 2) %% 2 else " ")).split("\n")[-5:]:
        s.blit(f28.render(ln, True, (20, 60, 200)), (win.x + 24, y)); y += 40
    # taskbar
    pygame.draw.rect(s, (16, 18, 26), (0, H - 64, W, 64))
    pygame.draw.circle(s, (60, 130, 255), (40, H - 32), 18)
    s.blit(f22.render(time.strftime("%%H:%%M"), True, (230, 230, 240)), (W - 100, H - 46))
    pygame.draw.rect(s, (50, 54, 70), (90, H - 54, 160, 44), border_radius=8)
    s.blit(f18.render("Notes", True, (230, 230, 240)), (140, H - 42))
    if menu:
        mr = pygame.Rect(menu[0], menu[1], 260, 4 * 46 + 12)
        pygame.draw.rect(s, (0, 0, 0), mr.move(4, 6), border_radius=10)
        pygame.draw.rect(s, (245, 246, 250), mr, border_radius=10)
        for k, it in enumerate(("Open", "Copy", "Paste", "Properties")):
            s.blit(f22.render(it, True, (30, 30, 40)), (mr.x + 20, mr.y + 12 + k * 46))
    now = time.time()
    ripples = [(p, t0) for p, t0 in ripples if now - t0 < 0.8]
    for p, t0 in ripples:
        pygame.draw.circle(s, (255, 210, 40), p, int(20 + 50 * (now - t0)), 4)
    mx, my = pygame.mouse.get_pos()
    pts = [(mx, my), (mx, my + 34), (mx + 9, my + 26), (mx + 16, my + 40), (mx + 22, my + 37), (mx + 15, my + 24), (mx + 26, my + 24)]
    pygame.draw.polygon(s, (255, 255, 255), pts)
    pygame.draw.polygon(s, (0, 0, 0), pts, 2)
    pygame.display.flip()
    if now - last > 0.12:
        last = now
        pygame.image.save(s, out + ".tmp.jpg")
        os.replace(out + ".tmp.jpg", out)
    pygame.time.wait(15)
''' % (PW, PH)

BROWSER_JS = r'''
const { chromium } = require('playwright');
(async () => {
  const [pin, desk, out] = process.argv.slice(2);
  const b = await chromium.launch();
  const ctx = await b.newContext({ ignoreHTTPSErrors: true, viewport: { width: 1280, height: 900 }, deviceScaleFactor: 1.5 });
  const p = await ctx.newPage();
  const img = 'data:image/jpeg;base64,' + require('fs').readFileSync(desk).toString('base64');
  await p.addInitScript((img) => {
    // headless Chromium has no screen to share: stand in for the "Entire screen" choice with the PC desktop picture
    navigator.mediaDevices.getDisplayMedia = async () => {
      const c = document.createElement('canvas'); c.width = 1920; c.height = 1080;
      const x = c.getContext('2d'); const im = new Image(); im.src = img;
      setInterval(() => { if (im.complete) x.drawImage(im, 0, 0); }, 60);
      return c.captureStream(15);
    };
  }, img);
  await p.goto('https://127.0.0.1:8443/');
  await p.waitForTimeout(500);
  await p.fill('#pin', pin);
  await p.screenshot({ path: out + '/pc_1_enter_code.png' });
  await p.click('#go');
  await p.waitForTimeout(3500);
  await p.screenshot({ path: out + '/pc_2_casting.png', fullPage: true });
  console.log('status:', await p.textContent('#s'));
  await p.click('#stop').catch(() => {});
  await p.waitForTimeout(600);
  await b.close();
})().catch(e => { console.error('ERR', e.message); process.exit(1); });
'''


def caption(src, dst, step, title, sub=""):
    import pygame
    img = pygame.image.load(src)
    w, h = img.get_size()
    band = max(110, w // 14)
    out = pygame.Surface((w, h + band))
    out.fill((10, 10, 16))
    out.blit(img, (0, band))
    pygame.font.init()
    big = pygame.font.SysFont("dejavusans", max(26, band // 3), bold=True)
    small = pygame.font.SysFont("dejavusans", max(18, band // 5))
    pygame.draw.circle(out, (47, 123, 255), (band // 2, band // 2), band // 3)
    n = big.render(str(step), True, (255, 255, 255))
    out.blit(n, n.get_rect(center=(band // 2, band // 2)))
    out.blit(big.render(title, True, (240, 242, 250)), (band, band // 2 - big.get_height() + 4))
    if sub:
        out.blit(small.render(sub, True, (150, 160, 185)), (band, band // 2 + 8))
    pygame.image.save(out, dst)


def main():
    import pygame
    for tool in ("Xvfb", "xdotool", "node"):
        if not shutil.which(tool):
            sys.exit("needs %s" % tool)
    work = os.path.join(OUT, "raw")
    os.makedirs(work, exist_ok=True)
    env = dict(os.environ, DISPLAY=DISPLAY)
    env.pop("SDL_VIDEODRIVER", None)
    procs = [subprocess.Popen(["Xvfb", DISPLAY, "-screen", "0", "%dx%dx24" % (PW, PH), "-nolisten", "tcp"],
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)]
    time.sleep(1)
    desk_py = os.path.join(work, "desktop.py")
    frame = os.path.join(work, "pc_screen.jpg")
    open(desk_py, "w").write(DESKTOP)
    procs.append(subprocess.Popen([sys.executable, desk_py, frame], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
    subprocess.run(["xdotool", "mousemove", "1500", "820"], env=env)
    t0 = time.time()
    while not os.path.exists(frame) and time.time() - t0 < 10:
        time.sleep(0.1)

    size = (1920, 1080)
    sh, home = make_shell(size)
    from microos.core.input import Ev
    from microos.store import catalog
    from microos.hardware import info as hwinfo
    hwinfo.hostname = lambda: "microos"
    hwinfo.ip_addresses = lambda: [("wlan0", "192.168.1.42")]   # example Wi-Fi address for the pictures
    st = {"stop": False, "shots": []}

    def shot(name, step, title, sub=""):
        def f(s):
            s.frame(None)
            raw = os.path.join(work, name + ".png")
            pygame.image.save(s.backend.frame, raw)
            st["shots"].append((raw, step, title, sub))
        return ("call", f)

    def install(s):
        catalog.install_folder(os.path.join(catalog.catalog_dir(), "cast"))
        s.reload_apps()

    def patch_addr(s):
        s.apps["cast"].addresses = lambda: [EXAMPLE, "https://microos.local:8443"]

    def browser(s):
        pin = s.apps["cast"].server.pin
        js = os.path.join(work, "browser.js")
        open(js, "w").write(BROWSER_JS)
        r = subprocess.run(["node", js, pin, frame, work], capture_output=True, text=True, timeout=120,
                           cwd=work, env=dict(os.environ, NODE_PATH=subprocess.run(["npm", "root", "-g"], capture_output=True,
                                                                                    text=True).stdout.strip()))
        print("browser:", r.stdout.strip(), r.stderr.strip()[-300:])
        st["shots"].append((os.path.join(work, "pc_1_enter_code.png"), 3, "On the PC: open the address in Chrome or Edge, type the code",
                            "Use the address on your Pi (this test PC used 127.0.0.1). On the certificate warning click Advanced > Continue once."))
        st["shots"].append((os.path.join(work, "pc_2_casting.png"), 4, "Click Share screen, pick Entire screen",
                            "The page now shows a one-line command to let the Pi control this PC (optional)."))

    def pump_start(s):
        pin = s.apps["cast"].server.pin

        def pump():
            while not st["stop"]:
                try:
                    data = open(frame, "rb").read()
                    urllib.request.urlopen(urllib.request.Request(BASE + "/frame?pin=" + pin, data=data, method="POST"),
                                           context=CTX, timeout=10).read()
                except Exception:
                    pass
                time.sleep(0.1)
        threading.Thread(target=pump, daemon=True).start()

    def helper_start(s):
        pin = s.apps["cast"].server.pin
        procs.append(subprocess.Popen("curl -sk '%s/control.py?pin=%s' | %s -" % (BASE, pin, sys.executable), shell=True,
                                      env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))

    def rect_of(s, rid):
        return next((rc for r, rc, _ in s.ui.prev_regions if r == rid), None)

    def tap_rid(rid):
        def f(s):
            r = rect_of(s, rid)
            if r is None:
                print("missing", rid)
                return
            st["script"].steps[0:0] = tap(r.centerx, r.centery)
        return ("call", f)

    def type_osk(text):
        def f(s):
            ins = []
            for ch in text:
                rid = {" ": "osk:space", "!": None}.get(ch, "osk:k:" + ch.lower())
                if ch.isupper():
                    ins.append(("call", lambda s2: setattr(s2.osk, "shift", True)))
                if rid:
                    ins.append(("tapr", rid))
            out = []
            for it in ins:
                if it[0] == "tapr":
                    out.append(tap_rid(it[1]))
                    out.append(("wait", 0.06))
                else:
                    out.append(it)
            st["script"].steps[0:0] = out
        return ("call", f)

    # Pi screen 1920x1080 shows the PC 1920x1080 1:1
    def pi(fx, fy):
        return int(fx * PW), int(fy * PH)

    def wait_frame(s):
        return s.apps["cast"].server.frame is not None

    def wait_helper(s):
        return s.apps["cast"].server.helper_active()

    steps = [("until", lambda s: s.mode == "lock", 10), ("call", lambda s: s.unlock()), ("call", install), ("wait", 0.5),
             shot("01_home", 1, "Open Screen Cast on MicroOS", "Install it once from the App Store (it's free, no setup on the Pi)."),
             ("call", lambda s: s.launch("cast")), ("call", patch_addr), ("wait", 0.6),
             shot("02_waiting", 2, "MicroOS shows an address and a 4-digit code", "Example address shown - yours is on your Pi's screen."),
             ("call", lambda s: s.apps["cast"]._how_dialog()), ("wait", 0.3),
             shot("02b_how", 2, "Tap 'Control your PC from the Pi' for help any time", "Optional: everything below also works without control (view only)."),
             ("call", lambda s: s.dialogs.clear()),
             ("call", browser), ("call", pump_start), ("until", wait_frame, 15), ("wait", 1.0),
             shot("05_casting", 5, "Your PC appears on MicroOS", "View only so far. The small tab at the top opens the controls."),
             ("call", helper_start), ("until", wait_helper, 20), ("wait", 0.8)]
    steps += [tap_rid("cast:handle"), ("wait", 0.4),
             shot("06_toolbar", 6, "Ran the command on the PC? The tab now says 'Controlling PC'",
                  "Toolbar: Keyboard, Right-click, Scroll mode, Stop, Exit.")]
    # tap: click the Notes window title, then show ripple
    steps += [("call", lambda s: setattr(s.apps["cast"], "controls_until", 0)), ("wait", 0.2)]
    steps += [("ev", Ev("down", *pi(0.55, 0.42), "touch")), ("ev", Ev("up", *pi(0.55, 0.42), "touch")), ("wait", 0.25),
              shot("07_tap", 7, "Tap = left click", "The ring on MicroOS shows where you tapped; the PC clicks the same spot.")]
    steps += swipe(*pi(0.33, 0.185), *pi(0.42, 0.30), steps=16) + [("wait", 0.8),
             shot("08_drag", 8, "Drag = click and drag", "Here the Notes window was dragged by its title bar with a finger.")]
    steps += [("ev", Ev("down", *pi(0.62, 0.62), "touch")), ("wait", 0.8), ("ev", Ev("up", *pi(0.62, 0.62), "touch")),
              ("wait", 0.8), shot("09_hold", 9, "Hold = right click", "The PC opened its right-click menu where the finger was held.")]
    steps += [("ev", Ev("down", *pi(0.75, 0.2), "touch")), ("ev", Ev("up", *pi(0.75, 0.2), "touch")), ("wait", 0.8)]
    steps += [tap_rid("cast:handle"), ("wait", 0.4), tap_rid("cast:b:kbd"), ("wait", 0.6),
             type_osk("Hello from MicroOS"), ("wait", 1.2),
             shot("10_keyboard", 10, "Keyboard = type on the PC", "The on-screen keyboard (or a USB keyboard on the Pi) types into the PC.")]
    steps += [tap_rid("osk:hide"), ("wait", 0.2), ("call", lambda s: setattr(s.apps["cast"], "keyboard_on", False)),
              ("call", lambda s: setattr(s.apps["cast"], "scroll_mode", True)), ("call", lambda s: setattr(s.apps["cast"], "controls_until", s.ui.now + 8))]
    steps += swipe(*pi(0.6, 0.6), *pi(0.6, 0.35), steps=14) + [("wait", 0.8),
             shot("11_scroll", 11, "Scroll mode = drag to scroll", "Turn it on in the toolbar; a mouse wheel on the Pi scrolls too."),
             ("call", lambda s: setattr(s.apps["cast"], "scroll_mode", False))]
    st["script"] = Script(steps)
    try:
        sh.run(st["script"])
    finally:
        st["stop"] = True
        for p in reversed(procs):
            p.terminate()
    pygame.font.init()
    for raw, step, title, sub in st["shots"]:
        if os.path.exists(raw):
            caption(raw, os.path.join(OUT, os.path.basename(raw)), step, title, sub)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
