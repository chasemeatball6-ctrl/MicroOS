"""MOS Settings (Part 13 / Part 18).

Two-pane (categories | page) on wide screens, single pane with a page stack
on narrow ones.  Only controls the hardware actually supports are enabled;
where a feature is missing the closest practical alternative is offered
(e.g. software dimming when the panel has no backlight control).
"""
import os
import time

import pygame

from .. import PRODUCT, SHORT, VERSION, VERSION_NAME, DEVELOPER, TAGLINE
from ..core import util, priv, paths
from ..hardware import info
from ..launcher.appbase import App as BaseApp
from ..launcher import wallpaper, screens
from ..launcher.dialogs import Choice, Confirm, Prompt, Alert
from ..themes.palette import ACCENTS, WALLPAPERS, mix
from ..version import HISTORY
from .form import Form
from .calibration import CalibrationScreen

CATEGORIES = [
    ("appearance", "Appearance", "palette", "Theme, accent colour, icons, text"),
    ("wallpaper", "Wallpapers", "image", "Home and lock screen background"),
    ("themes", "Themes", "moon", "Ready-made looks"),
    ("display", "Display", "display", "Brightness, scaling, timeout"),
    ("rotation", "Rotation", "rotate", "Orientation and rotation lock"),
    ("touch", "Touchscreen", "touch", "Calibration and gestures"),
    ("mouse", "Mouse", "mouse", "Pointer speed and size"),
    ("keyboard", "Keyboard", "keyboard", "On-screen keyboard"),
    ("camera", "Camera", "camera", "Access and defaults"),
    ("sound", "Sound", "volume", "Volume and system sounds"),
    ("network", "Network", "wifi", "Wi-Fi, hostname, SSH"),
    ("bluetooth", "Bluetooth", "bluetooth", "Devices and pairing"),
    ("storage", "Storage", "storage", "SD card and USB drives"),
    ("apps", "Applications", "appmanager", "Installed apps, startup apps"),
    ("notifications", "Notifications", "bell", "Do not disturb, history"),
    ("privacy", "Privacy", "eye", "Camera access, clear history"),
    ("security", "Security", "lock", "PIN, password, remote access"),
    ("power", "Power", "power", "Power saving, power button"),
    ("accessibility", "Accessibility", "access", "Large text, contrast, magnifier"),
    ("updates", "Updates", "update", "MicroOS updates"),
    ("backup", "Backup", "backup", "Back up and restore"),
    ("recovery", "Recovery", "recovery", "Reset and repair"),
    ("system", "System", "info", "Name, language, time, setup"),
    ("about", "About MicroOS", "deviceinfo", VERSION_NAME),
    ("developer", "Developer options", "code", "Debugging tools"),
]
CAT = {c[0]: c for c in CATEGORIES}

SEARCH_INDEX = [(c[0], c[1], (c[1] + " " + c[3]).lower()) for c in CATEGORIES] + [
    ("display", "Brightness", "brightness dim screen light"),
    ("display", "Screen timeout", "timeout sleep screen off screensaver"),
    ("display", "Display scaling", "scale size zoom ui bigger smaller"),
    ("appearance", "Dark mode", "dark light theme night"),
    ("appearance", "Accent colour", "accent color colour blue purple"),
    ("appearance", "Icon shape", "icons shape circle square"),
    ("rotation", "Screen rotation", "rotate portrait landscape orientation flip"),
    ("touch", "Calibrate touchscreen", "calibrate calibration touch alignment"),
    ("mouse", "Pointer speed", "pointer cursor speed size"),
    ("keyboard", "On-screen keyboard", "keyboard osk virtual typing"),
    ("security", "Screen lock PIN", "pin password lock security"),
    ("network", "Wi-Fi", "wifi wireless internet network"),
    ("network", "SSH maintenance", "ssh remote maintenance"),
    ("power", "Power button", "gpio power button shutdown switch"),
    ("power", "Power saving", "battery saver power saving"),
    ("accessibility", "Large text", "font text size large bold"),
    ("accessibility", "Magnification", "magnifier zoom magnify"),
    ("accessibility", "High contrast", "contrast high visibility"),
    ("system", "Time zone", "time zone date clock"),
    ("system", "Run setup again", "wizard setup first boot"),
    ("recovery", "Factory reset", "reset factory erase wipe"),
    ("about", "Version", "version about build mos"),
    ("notifications_history", "Notification history", "notification history"),
]

THEMES = [
    ("MOS Dark", {"theme.mode": "dark", "theme.accent": "electric", "theme.wallpaper": "builtin:aurora"}),
    ("Midnight", {"theme.mode": "dark", "theme.accent": "cyan", "theme.wallpaper": "builtin:midnight"}),
    ("Violet", {"theme.mode": "dark", "theme.accent": "purple", "theme.wallpaper": "builtin:violet"}),
    ("Electric", {"theme.mode": "dark", "theme.accent": "electric", "theme.wallpaper": "builtin:electric"}),
    ("Forest", {"theme.mode": "dark", "theme.accent": "green", "theme.wallpaper": "builtin:forest"}),
    ("Sunrise", {"theme.mode": "dark", "theme.accent": "amber", "theme.wallpaper": "builtin:sunrise"}),
    ("Paper (light)", {"theme.mode": "light", "theme.accent": "electric", "theme.wallpaper": "builtin:paper"}),
    ("High contrast", {"theme.mode": "contrast", "theme.accent": "electric", "theme.wallpaper": "builtin:charcoal"}),
]
TIMEOUTS = [(15, "15 seconds"), (30, "30 seconds"), (60, "1 minute"), (120, "2 minutes"), (300, "5 minutes"),
            (600, "10 minutes"), (1800, "30 minutes"), (0, "Never")]


class App(BaseApp):
    def __init__(self, shell, info_):
        super().__init__(shell, info_)
        self.cat = None
        self.sub = None
        self.dev_taps = 0
        self.tasks = {}
        self.cache = {}

    def open(self, intent=None):
        if intent and intent.get("page"):
            p = intent["page"]
            if p == "notifications_history":
                self.cat, self.sub = "notifications", "history"
            else:
                self.cat, self.sub = p, None
            self.shell.ui.scroll_reset("set:page")

    def back(self):
        if self.sub:
            self.sub = None
            return True
        if self.cat and not self.shell.metrics.two_pane:
            self.cat = None
            return True
        return False

    def draw(self, ui, rect):
        t = ui.t
        two = ui.m.two_pane
        if two and self.cat is None:
            self.cat = "appearance"
        title = CAT[self.cat][1] if (self.cat and not two) else "Settings"
        if self.sub == "history":
            title = "Notification history"
        content, act = self.header(ui, rect, title, actions=[("search", "search")])
        if act == "search":
            self.shell.go_home()
            self.shell.home.open_drawer(search=True)
        if two:
            lw = int(content.w * 0.36)
            left = pygame.Rect(content.x, content.y, lw, content.h)
            right = pygame.Rect(content.x + lw, content.y, content.w - lw, content.h)
            self.draw_list(ui, left, compact=True)
            pygame.draw.line(ui.surf, t["divider"], (right.x, right.y), (right.x, right.bottom))
            ui.label(CAT[self.cat][1] if self.sub != "history" else "Notification history", right.x + ui.dp(16),
                     right.y + ui.dp(8), 16, t["text"], True)
            self.draw_page(ui, pygame.Rect(right.x + ui.dp(4), right.y + ui.dp(34), right.w - ui.dp(8), right.h - ui.dp(34)))
        elif self.cat is None:
            self.draw_list(ui, content)
        else:
            self.draw_page(ui, content)

    def draw_list(self, ui, rect, compact=False):
        f = Form(ui, rect, "set:cats")
        dev = self.settings["dev.enabled"]
        for key, name, icon, sub in CATEGORIES:
            if key == "developer" and not dev:
                continue
            sel = compact and key == self.cat
            if sel:
                r = pygame.Rect(f.x, f.y, f.w, ui.dp(46))
                pygame.draw.rect(ui.surf, ui.t["accent_soft"], r, border_radius=ui.dp(10))
            if f.row(name, None if compact else sub, icon, None if compact else "chevron", h=ui.dp(46) if compact else None):
                self.cat = key
                self.sub = None
                ui.scroll_reset("set:page")
        f.finish()

    def draw_page(self, ui, rect):
        f = Form(ui, rect, "set:page")
        try:
            if self.sub == "history":
                self.p_history(ui, f)
            else:
                getattr(self, "p_" + self.cat)(ui, f)
        finally:
            f.finish()

    def task(self, key, fn, *a):
        tk = self.tasks.get(key)
        if tk is None:
            tk = self.tasks[key] = util.Task(fn, *a)
        return tk

    def choose(self, title, options, key, on_pick=None):
        s = self.settings

        def pick(v):
            s.set(key, v)
            if on_pick:
                on_pick(v)
        self.shell.dialog(Choice(title, options, s[key], pick))

    # ------------------------------------------------------------------ pages
    def p_appearance(self, ui, f):
        s = self.settings
        f.section("Theme")
        mode = f.segmented(None, [("dark", "Dark"), ("light", "Light"), ("contrast", "High contrast")], s["theme.mode"])
        if mode != s["theme.mode"]:
            s.set("theme.mode", mode)
        f.section("Accent colour")

        def swatches(r):
            sz = ui.dp(34)
            x = r.x + ui.dp(10)
            y = r.y + ui.dp(4)
            for key, (name, col) in ACCENTS.items():
                if x + sz > r.right:
                    x = r.x + ui.dp(10)
                    y += sz + ui.dp(8)
                cr = pygame.Rect(x, y, sz, sz)
                ui.region("set:acc:" + key, cr, focusable=True)
                pygame.draw.circle(ui.surf, col, cr.center, sz // 2)
                if s["theme.accent"] == key:
                    ui.icon("check", cr.center, 18, (255, 255, 255))
                if ui.clicked("set:acc:" + key):
                    s.set("theme.accent", key)
                x += sz + ui.dp(10)
        per_row = max(1, int((f.w - ui.dp(10)) // ui.dp(44)))
        rows = (len(ACCENTS) + per_row - 1) // per_row
        f.custom(rows * ui.dp(42) + ui.dp(6), swatches)
        f.section("Icons")
        shape = f.segmented(None, [("squircle", "Rounded"), ("circle", "Circle"), ("square", "Square"), ("teardrop", "Drop")],
                            s["theme.icon_shape"])
        if shape != s["theme.icon_shape"]:
            s.set("theme.icon_shape", shape)
        f.text("Custom icons: put a PNG named <app-id>.png in ~/.config/microos/icons (for example camera.png).")
        f.section("Status and navigation bars")
        f.toggle(s, "clock.24h", "24-hour clock", icon="clock")
        f.toggle(s, "statusbar.seconds", "Show seconds in status bar")
        f.toggle(s, "statusbar.battery_percent", "Show battery percentage")
        nav = f.segmented("Navigation", [("buttons", "3 buttons"), ("gestures", "Gestures")], s["nav.mode"])
        if nav != s["nav.mode"]:
            s.set("nav.mode", nav)
        f.toggle(s, "nav.edge_gestures", "Swipe from screen edge to go back")
        f.section("Lock screen")
        f.toggle(s, "lock.show_notifications", "Show notifications on lock screen")
        f.section("Animations")
        f.toggle(s, "anim.enabled", "Animations", "Turn off to save CPU")
        v, rel = f.slider("Animation speed", (s["anim.speed"] - 0.5) / 1.5, fmt=lambda v: "%.1fx" % (0.5 + v * 1.5))
        if rel:
            s.set("anim.speed", round(0.5 + v * 1.5, 2))
        if f.button("Restore default appearance", "outline"):
            self.shell.confirm("Restore defaults?", "Theme, accent, icons, wallpaper and animation settings are reset.",
                               "Restore", lambda: [s.reset(p) for p in ("theme.", "anim.", "statusbar.", "nav.")])

    def p_wallpaper(self, ui, f):
        s = self.settings
        items = wallpaper.list_all()
        cols = 3 if f.w < ui.dp(420) else 4
        W, H = self.shell.canvas.get_size()
        tw = (f.w - ui.dp(8) * (cols + 1)) // cols
        th = int(tw * H / float(W)) if W else tw
        th = min(th, int(tw * 1.8))
        rows = (len(items) + cols - 1) // cols

        def grid(r):
            for i, (key, name) in enumerate(items):
                x = r.x + ui.dp(8) + (i % cols) * (tw + ui.dp(8))
                y = r.y + (i // cols) * (th + ui.dp(26))
                cr = pygame.Rect(x, y, tw, th)
                ck = ("wp", key, tw, th)
                img = self.cache.get(ck)
                if img is None:
                    img = self.cache[ck] = wallpaper.thumbnail(key, (tw, th))
                ui.region("set:wp:%d" % i, cr, focusable=True)
                ui.surf.blit(img, cr)
                sel = s["theme.wallpaper"] == key
                pygame.draw.rect(ui.surf, ui.t["accent"] if sel else ui.t["divider"], cr, ui.dp(3) if sel else 1,
                                 border_radius=ui.dp(8))
                ui.label(name, cr.centerx, cr.bottom + ui.dp(4), 11, ui.t["text2"], anchor="mt", maxw=tw)
                if ui.clicked("set:wp:%d" % i):
                    s.set("theme.wallpaper", key)
        f.custom(rows * (th + ui.dp(26)), grid)
        f.text("Add your own: copy images to Pictures/Wallpapers, or open a photo in Gallery and choose "
               "“Set as wallpaper”.")

    def p_themes(self, ui, f):
        s = self.settings
        for name, vals in THEMES:
            active = all(s[k] == v for k, v in vals.items())
            if f.row(name, vals["theme.mode"].title() + " · " + ACCENTS[vals["theme.accent"]][0], "palette",
                     "check", active, icon_color=ACCENTS[vals["theme.accent"]][1]):
                for k, v in vals.items():
                    s.set(k, v)

    def p_display(self, ui, f):
        s = self.settings
        sh = self.shell
        pm = sh.power
        f.section("Brightness")
        v, rel = f.slider("Brightness", s["display.brightness"] / 100.0, "sun", fmt=lambda v: "%d%%" % (v * 100))
        if ui.active and ui.down and v != s["display.brightness"] / 100.0:
            pm.set_brightness(int(v * 100))
        if not pm.has_backlight:
            f.text("This display has no adjustable backlight, so MicroOS dims the image in software instead "
                   "(closest practical alternative).")
        f.section("Screen")
        to = s["display.timeout"]
        if f.row("Screen timeout", dict(TIMEOUTS).get(to, "%ds" % to), "timer"):
            self.choose("Screen timeout", TIMEOUTS, "display.timeout")
        if f.row("When idle", {"off": "Turn screen off", "clock": "Show clock screensaver"}[s["display.screensaver"]], "display"):
            self.choose("When idle", [("off", "Turn screen off"), ("clock", "Show clock screensaver")], "display.screensaver")
        f.section("Size")
        sc = f.segmented("Display scaling", [(0.85, "Small"), (1.0, "Default"), (1.15, "Large"), (1.3, "Larger")],
                         s["display.scale"])
        if sc != s["display.scale"]:
            s.set("display.scale", sc)
        fs = f.segmented("Text size", [(0.9, "Small"), (1.0, "Default"), (1.2, "Large"), (1.4, "Huge")], s["theme.font_scale"])
        if fs != s["theme.font_scale"]:
            s.set("theme.font_scale", fs)
        f.section("Screen resolution")
        from . import resolution as res
        cur = res.configured()
        if f.row("Screen resolution", "Set by you: %s" % cur if cur else "Automatic (from the screen)", "display"):
            self.shell.dialog(Choice("Screen resolution (HDMI)", res.OPTIONS, cur or "auto", lambda v: res.choose(self.shell, v)))
        f.text("For HDMI screens. After restarting MicroOS asks you to keep the new resolution; if you don't answer "
               "within 20 seconds (for example because the screen stays black) it goes back automatically. "
               "1280 × 720 is the smoothest large size for the Pi Zero 2 W.")
        f.section("Detected display")
        m = sh.metrics
        f.info("Resolution", "%d × %d" % sh.backend.size)
        f.info("Layout", "%s, %s" % ("Portrait" if m.portrait else "Landscape", m.size_class))
        f.info("UI scale", "%.2f (%d × %d dp)" % (m.scale, m.wdp, m.hdp))
        f.info("Output", sh.backend.name + (" " + sh.backend.info.get("driver", "") if hasattr(sh.backend, "info") else ""))
        if f.row("Re-detect display", "Use after changing screens or HDMI mode", "refresh"):
            new = sh.backend.poll_resize()
            sh.apply_geometry()
            sh.toast("Display: %d × %d" % sh.backend.size)
        f.text("HDMI resolution and SPI/DSI panel drivers are configured in config.txt on the boot partition; "
               "see docs/hardware.md. MicroOS adapts automatically to whatever mode the panel reports.")

    def p_rotation(self, ui, f):
        s = self.settings
        for deg, name in [(0, "0° (normal)"), (90, "90° clockwise"), (180, "180° (upside down)"), (270, "270° clockwise")]:
            if f.row(name, None, "rotate", "radio", s["display.rotation"] == deg):
                s.set("display.rotation", deg)
        f.section("Options")
        f.toggle(s, "display.rotation_lock", "Rotation lock",
                 "Blocks the quick-settings rotate tile and Ctrl+Alt+R so the screen is not rotated by accident")
        f.toggle(s, "touch.follow_rotation", "Rotate touch input with the screen",
                 "Keep on for touch panels attached to the display")
        f.text("Raspberry Pi Zero 2 W has no orientation sensor, so rotation is manual: use this page, the "
               "quick-settings tile, or Ctrl+Alt+R on a keyboard. Touch and mouse stay aligned in every orientation.")

    def p_touch(self, ui, f):
        s = self.settings
        kinds = self.shell.input.kinds_present()
        f.info("Touchscreen", "Detected" if ("touch" in kinds or "abspointer" in kinds) else "Not detected")
        if f.row("Calibrate touchscreen", "Touch 5 targets to align touch with the display", "touch"):
            self.shell.dialog(CalibrationScreen(self.shell))
        if f.row("Reset calibration", None, "refresh"):
            s.set("touch.calibration", [1.0, 0.0, 0.0, 0.0, 1.0, 0.0])
            self.toast("Calibration reset")
        f.section("Panel orientation fixes")
        f.toggle(s, "touch.swap_xy", "Swap X and Y axes")
        f.toggle(s, "touch.invert_x", "Invert X axis")
        f.toggle(s, "touch.invert_y", "Invert Y axis")
        f.section("Gestures")
        v, rel = f.slider("Long-press delay", (s["touch.long_press_ms"] - 300) / 700.0, fmt=lambda v: "%d ms" % (300 + v * 700))
        if rel:
            s.set("touch.long_press_ms", int(300 + v * 700))
        v, rel = f.slider("Double-tap speed", (s["touch.double_tap_ms"] - 200) / 400.0, fmt=lambda v: "%d ms" % (200 + v * 400))
        if rel:
            s.set("touch.double_tap_ms", int(200 + v * 400))
        f.toggle(s, "dev.show_touches", "Show touches")
        f.section("Test area")

        def test(r):
            ui.region("set:touchtest", r, drag=True)
            pygame.draw.rect(ui.surf, ui.t["surface2"], r, border_radius=ui.dp(12))
            ui.label("Tap, double-tap, long-press or drag here", r.centerx, r.y + ui.dp(14), 11, ui.t["text3"], anchor="c")
            g = self.cache.get("gesture", "")
            if ui.active == "set:touchtest" or ui.hot == "set:touchtest":
                if ui.double_clicked("set:touchtest"):
                    g = "Double tap"
                elif ui.clicked("set:touchtest"):
                    g = "Tap"
                elif ui.long_pressed("set:touchtest"):
                    g = "Long press"
                elif ui.dragging("set:touchtest"):
                    g = "Drag %+d, %+d" % (ui.px - ui.press_x, ui.py - ui.press_y)
                    pygame.draw.circle(ui.surf, ui.t["accent"], (ui.px, ui.py), ui.dp(12))
                elif ui.wheel_y:
                    g = "Scroll %+d" % ui.wheel_y
                elif ui.pinch != 1.0:
                    g = "Pinch %.2f" % ui.pinch
            self.cache["gesture"] = g
            ui.label(g, r.centerx, r.centery + ui.dp(8), 16, ui.t["accent"], True, anchor="c")
        f.custom(ui.dp(130), test)

    def p_mouse(self, ui, f):
        s = self.settings
        kinds = self.shell.input.kinds_present()
        f.info("Mouse", "Connected" if "mouse" in kinds else "Not connected")
        v, rel = f.slider("Pointer speed", (s["mouse.speed"] - 0.3) / 2.7, "mouse", fmt=lambda v: "%.1fx" % (0.3 + v * 2.7))
        if ui.down or rel:
            s.set("mouse.speed", round(0.3 + v * 2.7, 2), defer=True)
        v, rel = f.slider("Pointer size", (s["mouse.pointer_size"] - 0.6) / 1.9, fmt=lambda v: "%.1fx" % (0.6 + v * 1.9))
        if ui.down or rel:
            s.set("mouse.pointer_size", round(0.6 + v * 1.9, 2), defer=True)
        f.toggle(s, "mouse.left_handed", "Left-handed (swap buttons)")
        f.toggle(s, "mouse.natural_scroll", "Natural scrolling")
        f.text("Left click = tap, right click = long-press / context menu, wheel = scroll, middle click = back. "
               "Touch and mouse work at the same time.")

    def p_keyboard(self, ui, f):
        s = self.settings
        mode = f.segmented("On-screen keyboard", [("auto", "Automatic"), ("always", "Always"), ("never", "Never")],
                           s["keyboard.osk"])
        if mode != s["keyboard.osk"]:
            s.set("keyboard.osk", mode)
        f.text("Automatic shows the on-screen keyboard when you tap a text field by touch, and hides it while a "
               "USB keyboard is being used.")
        f.toggle(s, "keyboard.sound", "Key click sound")
        f.info("Physical keyboard layout", "US (QWERTY)")
        f.section("Try it")
        val = self.cache.get("kbtest", "")
        val, _ = f.field(val, "Type here")
        self.cache["kbtest"] = val
        f.section("Shortcuts")
        f.text("Esc back · Super/Win home · Tab / arrows move focus · Enter activate · PgUp/PgDn scroll · "
               "Print screenshot · Ctrl+Alt+R rotate · F12 power menu (simulator)")

    def p_camera(self, ui, f):
        s = self.settings
        f.toggle(s, "camera.allowed", "Allow camera access", "Camera and QR Scanner need this")
        cams = info.cameras()
        f.info("Cameras found", len(cams))
        for dev, name in cams:
            f.row(name, dev, "camera", None, enabled=False)
        if f.row("Default resolution", s["camera.resolution"], "camera"):
            self.choose("Default resolution", [(r, r) for r in ("320x240", "640x480", "800x600", "1280x720", "1920x1080")],
                        "camera.resolution")
        f.toggle(s, "camera.mirror", "Mirror preview")
        rot = f.segmented("Preview rotation", [(0, "0°"), (90, "90°"), (180, "180°"), (270, "270°")], s["camera.preview_rotation"])
        if rot != s["camera.preview_rotation"]:
            s.set("camera.preview_rotation", rot)
        if f.row("Open Camera", None, "camera"):
            self.shell.launch("camera")

    def p_sound(self, ui, f):
        s = self.settings
        snd = self.shell.sound
        if snd.available is None:
            snd.detect()
        if snd.available:
            v, rel = f.slider("Volume", s["sound.volume"] / 100.0, "volume", fmt=lambda v: "%d%%" % (v * 100))
            if rel:
                snd.set_volume(int(v * 100))
            f.info("Output", snd.control)
        else:
            f.text("No audio output found. The Pi Zero 2 W has no headphone jack: use an HDMI display with "
                   "speakers, a USB audio adapter or an I2S DAC.")
        f.toggle(s, "sound.notifications", "Notification sounds")
        f.toggle(s, "sound.startup", "Startup sound", "Off by default")
        f.toggle(s, "keyboard.sound", "Keyboard sounds")
        if f.button("Play test sound", icon="play"):
            snd.notify()

    def p_network(self, ui, f):
        s = self.settings
        from ..network import wifi, internet
        t = ui.t
        f.section("Internet")
        net = self.task("netstatus", internet.status)
        if net.done:
            conn = (net.result or {}).get("connected") or []
            if conn:
                for dev, typ, state, name in conn:
                    f.row("Connected via %s" % ("Wi-Fi" if typ == "wifi" else "Ethernet"), name or dev,
                          "wifi" if typ == "wifi" else "link", "check", True)
            else:
                f.row("Not connected", "Join a Wi-Fi network, or plug in a USB Ethernet adapter", "wifi_off", None)
        else:
            f.custom(ui.dp(40), lambda r: ui.spinner(r.center, 10))
        test = self.tasks.get("nettest")
        if test is not None and not test.done:
            f.custom(ui.dp(44), lambda r: (ui.spinner((r.x + ui.dp(24), r.centery), 9),
                                           ui.label("Testing the connection…", r.x + ui.dp(44), r.centery, 13, t["text2"], anchor="ml")))
        elif f.button("Test internet", "filled", icon="globe_s"):
            self.tasks["nettest"] = util.Task(internet.test)
        if test is not None and test.done:
            ok, steps = test.result or (False, [("Test", False, test.error or "failed")])
            for name, good, detail in steps:
                f.row(name, detail, "check" if good else "error", None, icon_color=t["ok"] if good else t["danger"])
            f.text("You're online." if ok else "Not online - the red step above shows where the problem is.",
                   color=t["ok"] if ok else t["danger"])
        if f.row("Refresh status", None, "refresh"):
            self.tasks.pop("netstatus", None)
            self.tasks.pop("wifistatus", None)
            self.tasks.pop("nettest", None)
        f.section("Wi-Fi")
        st = self.task("wifistatus", wifi.status)
        if f.row("Wi-Fi", (st.result or {}).get("ssid") or ("Checking…" if not st.done else "Not connected"), "wifi"):
            self.shell.launch("wifi")
        f.section("This device")
        f.info("Hostname", info.hostname())
        for iface, ip in info.ip_addresses():
            f.info(iface, ip)
        if f.row("Rename device", s["device.name"], "edit"):
            self.shell.prompt("Device name", s["device.name"], self._rename)
        f.section("Services")
        if f.row("File sharing", "Share files over HTTP on port %d" % s["net.file_sharing_port"], "filesharing", "toggle",
                 s["net.file_sharing"]):
            from ..applications import filesharing_server as fss
            (fss.stop if s["net.file_sharing"] else fss.start)(self.shell)
        if f.toggle(s, "net.ssh", "SSH maintenance mode", "Allow remote login as user mos. Change the default password first!"):
            rc, out, err = priv.call("ssh", "on" if s["net.ssh"] else "off")
            if rc != 0:
                self.toast("Could not change SSH: " + (err or out).strip()[:80])
        f.text("Headless Wi-Fi setup: before the first boot, create microos-wifi.txt on the SD card's bootfs "
               "drive with SSID=, PASSWORD= and COUNTRY= lines (see microos-wifi.txt.example there). Raspberry Pi "
               "Imager's own Wi-Fi settings are not used by MicroOS.")
        if f.row("Refresh", None, "refresh"):
            self.tasks.pop("wifistatus", None)

    def _rename(self, v):
        name = "".join(c for c in v.strip().lower().replace(" ", "-") if c.isalnum() or c == "-")[:32]
        if not name:
            return
        self.settings.set("device.name", name)
        rc, out, err = priv.call("set-hostname", name)
        self.toast("Renamed to %s" % name if rc == 0 else "Saved; hostname not changed: %s" % (err or out).strip()[:60])

    def p_bluetooth(self, ui, f):
        if not info.bluetooth_present():
            f.text("No Bluetooth controller found.")
        if f.row("Bluetooth devices", "Pair keyboards, mice, speakers", "bluetooth"):
            self.shell.launch("bluetooth")

    def p_storage(self, ui, f):
        from ..storage import storage
        u = storage.usage("/")
        def bar(r):
            frac = u["used"] / float(u["total"]) if u["total"] else 0
            ui.label("%s used of %s" % (util.human_size(u["used"]), util.human_size(u["total"])), r.x + ui.dp(12), r.y + ui.dp(4), 13,
                     ui.t["text"])
            ui.progress(pygame.Rect(r.x + ui.dp(12), r.y + ui.dp(28), r.w - ui.dp(24), ui.dp(8)), frac,
                        ui.t["danger"] if frac > 0.9 else ui.t["accent"])
        f.custom(ui.dp(46), bar)
        if f.row("Storage manager", "Usage by folder, USB drives, clean up", "storage"):
            self.shell.launch("storage")
        if f.row("Files", None, "folder"):
            self.shell.launch("files")

    def p_apps(self, ui, f):
        s = self.settings
        if f.row("App Manager", "All apps, permissions, packages", "appmanager"):
            self.shell.launch("appmanager")
        f.section("Startup apps")
        f.text("Apps started in the background after boot (disabled in safe mode).")
        start = list(s["startup.apps"] or [])
        for aid in ("clock", "filesharing", "sysmon", "music", "notes"):
            a = self.shell.apps_info.get(aid)
            if not a:
                continue
            if f.row(a.name, None, None, "toggle", aid in start, app_icon=ui.icons.app_icon(a.id, a.glyph, ui.dp(30))):
                if aid in start:
                    start.remove(aid)
                else:
                    start.append(aid)
                s.set("startup.apps", start)
        f.section("Hidden apps")
        hidden = list(s["apps.hidden"] or [])
        if not hidden:
            f.text("No hidden apps.")
        for aid in hidden:
            a = self.shell.apps_info.get(aid)
            if a and f.row(a.name, "Tap to unhide", None, "chevron", app_icon=ui.icons.app_icon(a.id, a.glyph, ui.dp(30))):
                hidden.remove(aid)
                s.set("apps.hidden", hidden)
        if f.row("Reset home screen layout", None, "refresh"):
            self.shell.confirm("Reset home screen?", "Pages, folders, widgets and dock return to the default layout.",
                               "Reset", self.shell.home.reset)

    def p_notifications(self, ui, f):
        s = self.settings
        f.toggle(s, "notify.dnd", "Do not disturb", "Silence banners and sounds except urgent ones", "dnd")
        f.toggle(s, "sound.notifications", "Notification sounds", icon="volume")
        f.toggle(s, "lock.show_notifications", "Show on lock screen", icon="lock")
        if f.row("Notification history", "Last %d days" % s["notify.history_days"], "bell"):
            self.sub = "history"
            ui.scroll_reset("set:page")
        f.section("Allow notifications from")
        muted = set(s.get("notify.muted_apps", []) or [])
        for a in self.shell.visible_apps():
            if f.row(a.name, None, None, "toggle", a.id not in muted, app_icon=ui.icons.app_icon(a.id, a.glyph, ui.dp(30))):
                if a.id in muted:
                    muted.discard(a.id)
                else:
                    muted.add(a.id)
                s.set("notify.muted_apps", sorted(muted))

    def p_history(self, ui, f):
        hist = self.cache.get("hist")
        if hist is None or ui.pressed:
            hist = self.cache["hist"] = self.shell.notifications.history(150)
        if not hist:
            f.text("No notifications yet.")
        for n in hist:
            a = self.shell.apps_info.get(n["app"])
            f.row(n["title"], "%s · %s %s" % (time.strftime("%d %b %H:%M", time.localtime(n["ts"])), a.name if a else n["app"],
                                              ("· " + n["body"]) if n["body"] else ""),
                  a.glyph if a else "bell", None)

    def p_privacy(self, ui, f):
        s = self.settings
        f.toggle(s, "camera.allowed", "Camera access", "Apps that use the camera", "camera")
        f.section("Clear data")
        if f.row("Clear clipboard history", None, "clipboard"):
            from ..database import db
            db.x("DELETE FROM clipboard WHERE pinned=0")
            self.toast("Clipboard history cleared")
        if f.row("Clear notification history", None, "bell"):
            from ..database import db
            db.x("DELETE FROM notifications")
            self.toast("Notification history cleared")
        if f.row("Clear thumbnails and caches", None, "trash"):
            from ..storage import storage
            n = storage.clear_cache()
            self.toast("Freed %s" % util.human_size(n))
        if f.row("Forget weather location", s["weather.city"] or "Not set", "weather"):
            for k in ("weather.city", "weather.lat", "weather.lon"):
                s.set(k, None if k != "weather.city" else "")
        f.text("MicroOS has no telemetry and makes no network requests on its own. Weather, Browser, Downloads "
               "and update checks connect only when you use them.")

    def p_security(self, ui, f):
        s = self.settings
        has = bool(s["lock.pin"])
        if f.row("Change PIN" if has else "Set PIN", "Lock screen PIN", "lock"):
            self._set_pin()
        if has and f.row("Remove PIN", None, "unlock", danger=True):
            self._verify_pin(lambda: (s.set("lock.pin", ""), self.toast("PIN removed")))
        f.section("System account")
        f.text("The Linux user 'mos' is used for SSH maintenance. Its default password is 'microos'.")
        if f.row("Change Linux password", None, "keyboard"):
            self.shell.prompt("New password for mos", "", self._set_password, password=True, ok="Change")
        f.toggle(s, "net.ssh", "SSH maintenance mode", icon="terminal",
                 on_change=lambda v: priv.call("ssh", "on" if v else "off"))
        f.section("Updates")
        f.text("Update packages must carry a valid signature from the MicroOS Team key and matching SHA-256 "
               "checksums before anything is installed.")

    def _set_pin(self):
        s = self.settings

        def second(p1):
            if len(p1) < 4 or not p1.isdigit():
                self.toast("PIN must be at least 4 digits")
                return
            self.shell.prompt("Confirm PIN", "", lambda p2: (s.set("lock.pin", util.hash_pin(p1)), self.toast("PIN set"))
                              if p2 == p1 else self.toast("PINs did not match"), password=True)
        go = lambda: self.shell.prompt("New PIN (4+ digits)", "", second, password=True)
        if s["lock.pin"]:
            self._verify_pin(go)
        else:
            go()

    def _verify_pin(self, then):
        self.shell.prompt("Current PIN", "", lambda p: then() if util.check_pin(p, self.settings["lock.pin"])
                          else self.toast("Wrong PIN"), password=True)

    def _set_password(self, pw):
        if len(pw) < 6:
            self.toast("Use at least 6 characters")
            return
        rc, out, err = priv.call("set-password", input=pw + "\n")
        self.toast("Password changed" if rc == 0 else "Failed: %s" % (err or out).strip()[:80])

    def p_power(self, ui, f):
        s = self.settings
        pm = self.shell.power
        bat = pm.battery()
        if bat:
            f.info("Battery", "%d%%%s" % (bat[0], " (charging)" if bat[1] else ""))
        else:
            f.text("No battery monitor detected. Battery level appears automatically if your UPS/battery board "
                   "provides a Linux power_supply driver.")
        f.toggle(s, "power.saver", "Power saving", "Lower frame rate, no animations, powersave CPU governor", "leaf",
                 on_change=pm.set_saver)
        if f.row("Low-memory mode", {"auto": "Automatic", "on": "Always on", "off": "Off"}[s["power.low_memory_mode"]], "monitor"):
            self.choose("Low-memory mode", [("auto", "Automatic (below 60 MB free)"), ("on", "Always on"), ("off", "Off")],
                        "power.low_memory_mode")
        to = s["display.timeout"]
        if f.row("Screen timeout", dict(TIMEOUTS).get(to, str(to)), "timer"):
            self.choose("Screen timeout", TIMEOUTS, "display.timeout")
        f.section("Power button")
        if f.toggle(s, "power.gpio_button", "GPIO power button (GPIO3, pin 5)",
                    "Momentary button between pin 5 and GND. Takes effect after restart.", "power"):
            rc, out, err = priv.call("gpio-button", "on" if s["power.gpio_button"] else "off")
            if rc != 0:
                self.toast("Could not update config.txt: %s" % (err or out).strip()[:80])
        if f.row("Short press action", {"menu": "Power menu", "screen": "Screen on/off", "sleep": "Screen off"}[s["power.button_short"]]):
            self.choose("Short press", [("menu", "Power menu"), ("screen", "Screen on/off")], "power.button_short")
        f.text("Hold the button 3 s for a safe shutdown. Press it again while the Pi is halted to power back "
               "on. Software cannot switch on a Pi whose power supply is disconnected - see the hardware guide "
               "for the physical switch option.")
        f.section("Now")
        i = f.buttons([("Restart", "tonal"), ("Shut down", "danger")])
        if i == 0:
            self.shell.dialog(Confirm("Restart?", "", "Restart", lambda: pm.shutdown("reboot")))
        elif i == 1:
            self.shell.dialog(Confirm("Shut down?", "", "Shut down", lambda: pm.shutdown("poweroff"), danger=True))

    def p_accessibility(self, ui, f):
        s = self.settings
        fs = f.segmented("Text size", [(1.0, "Default"), (1.2, "Large"), (1.4, "Huge")], s["theme.font_scale"])
        if fs != s["theme.font_scale"]:
            s.set("theme.font_scale", fs)
        f.toggle(s, "theme.bold_text", "Bold text", icon="text_size")
        hc = s["theme.mode"] == "contrast"
        if f.row("High contrast", None, "contrast", "toggle", hc):
            s.set("theme.mode", "dark" if hc else "contrast")
        f.toggle(s, "display.magnifier", "Magnifier", "A 2x lens follows your finger or pointer", "magnify")
        sc = f.segmented("Display scaling", [(1.0, "Default"), (1.15, "Large"), (1.3, "Larger")], s["display.scale"])
        if sc != s["display.scale"]:
            s.set("display.scale", sc)
        if f.row("Reduce motion", None, "eye", "toggle", not s["anim.enabled"]):
            s.set("anim.enabled", not s["anim.enabled"])
        v, rel = f.slider("Pointer size", (s["mouse.pointer_size"] - 0.6) / 1.9, fmt=lambda v: "%.1fx" % (0.6 + v * 1.9))
        if rel:
            s.set("mouse.pointer_size", round(0.6 + v * 1.9, 2))
        v, rel = f.slider("Long-press delay", (s["touch.long_press_ms"] - 300) / 700.0, fmt=lambda v: "%d ms" % (300 + v * 700))
        if rel:
            s.set("touch.long_press_ms", int(300 + v * 700))
        f.toggle(s, "dev.show_touches", "Show touches")
        f.text("Everything can also be operated with a USB keyboard: Tab/arrow keys move the highlighted "
               "control, Enter activates it, Esc goes back.")

    def p_updates(self, ui, f):
        s = self.settings
        f.info("Installed", VERSION_NAME + " (" + VERSION + ")")
        if f.row("Update Center", "Check, install, history, rollback", "update"):
            self.shell.launch("updates")
        f.toggle(s, "update.auto_check", "Check automatically", "Once a day while Wi-Fi is connected")
        if f.row("Update server", s["update.server"] or "Not configured", "link"):
            self.shell.prompt("Update index URL", s["update.server"], lambda v: s.set("update.server", v.strip()),
                              placeholder="https://…/microos/index.json")

    def p_backup(self, ui, f):
        s = self.settings
        if f.row("Backup app", "Create or restore backups", "backup"):
            self.shell.launch("backup")
        f.toggle(s, "backup.auto", "Automatic weekly backup", "Settings, home layout, notes, contacts")
        last = s["backup.last"]
        f.info("Last backup", time.strftime("%d %b %Y %H:%M", time.localtime(last)) if last else "Never")

    def p_recovery(self, ui, f):
        sh = self.shell
        s = self.settings
        if f.row("Recovery tools", "Diagnostics, logs, repair", "recovery"):
            sh.launch("recovery")
        f.section("Reset")
        if f.row("Restore default settings", "Keeps your files, apps and setup", "refresh"):
            sh.confirm("Restore default settings?", "All MicroOS settings return to defaults. Files are kept.", "Restore",
                       lambda: (s.reset(""), self.toast("Settings restored")))
        if f.row("Restore default theme", None, "palette"):
            for p in ("theme.", "anim."):
                s.reset(p)
        if f.row("Reset home screen layout", None, "grid"):
            sh.confirm("Reset home screen?", "", "Reset", sh.home.reset)
        if f.row("Factory reset", "Erase all user data and settings", "trash", danger=True):
            sh.confirm("Factory reset?", "Deletes ALL files, settings, Wi-Fi networks and apps you added, then restarts "
                       "into the setup wizard. This cannot be undone.", "Erase everything", self._factory, danger=True)
        f.section("Restart into")
        i = f.buttons([("Safe mode", "tonal"), ("Recovery", "tonal")])
        if i == 0:
            sh.power.shutdown("safe")
        elif i == 1:
            sh.power.shutdown("recovery")

    def _factory(self):
        rc, out, err = priv.call("factory-reset", timeout=120)
        if rc != 0:
            self.shell.dialog(Alert("Factory reset failed", (err or out).strip()[:200]))
        else:
            self.shell.power.shutdown("reboot")

    def p_system(self, ui, f):
        s = self.settings
        if f.row("Device name", s["device.name"], "edit"):
            self.shell.prompt("Device name", s["device.name"], self._rename)
        from ..launcher.wizard import LANGS, timezones
        if f.row("Language", dict(LANGS).get(s["device.language"], s["device.language"]), "globe_s"):
            self.choose("Language", LANGS, "device.language")
        if f.row("Time zone", s["device.timezone"], "clock"):
            zones = timezones()
            self.shell.dialog(Choice("Time zone", [(z, z.replace("_", " ")) for z in zones], s["device.timezone"], self._tz))
        f.toggle(s, "clock.24h", "24-hour time", icon="timer")
        f.info("Date and time", time.strftime("%d %b %Y %H:%M"))
        f.text("Time is set automatically from the network (NTP) when Wi-Fi is connected. The Pi has no "
               "real-time clock battery, so the time is approximate until then.")
        if f.row("Set date and time manually", None, "calendar"):
            self.shell.prompt("Date and time", time.strftime("%Y-%m-%d %H:%M"), self._set_time, placeholder="YYYY-MM-DD HH:MM")
        if f.row("Run setup wizard again", None, "restart"):
            self.shell.start_wizard()
        if f.row("Restart MicroOS interface", "Restarts only the interface, not Linux", "refresh"):
            self.shell.running = False
        f.section("Profiles")
        f.info("Active profile", s["profile.current"])
        f.text("MOS 1.0 has a single user profile; multiple profiles are planned.")

    def _tz(self, z):
        self.settings.set("device.timezone", z)
        os.environ["TZ"] = z
        time.tzset()
        priv.call("set-timezone", z)

    def _set_time(self, v):
        try:
            time.strptime(v.strip(), "%Y-%m-%d %H:%M")
        except ValueError:
            self.toast("Use the format YYYY-MM-DD HH:MM")
            return
        rc, out, err = priv.call("set-time", v.strip())
        self.toast("Time set" if rc == 0 else "Failed: " + (err or out).strip()[:60])

    def p_about(self, ui, f):
        def head(r):
            lg = screens.logo(ui.dp(64))
            ui.surf.blit(lg, lg.get_rect(center=(r.centerx, r.y + ui.dp(38))))
            ui.label(PRODUCT, r.centerx, r.y + ui.dp(76), 18, ui.t["text"], True, anchor="mt")
            ui.label(TAGLINE, r.centerx, r.y + ui.dp(100), 10, ui.t["text2"], anchor="mt")
        f.custom(ui.dp(122), head)
        if f.row("Version", "%s (%s)" % (VERSION_NAME, VERSION), "info", None):
            self.dev_taps += 1
            if self.dev_taps >= 7 and not self.settings["dev.enabled"]:
                self.settings.set("dev.enabled", True)
                self.toast("Developer options enabled")
            elif 3 <= self.dev_taps < 7 and not self.settings["dev.enabled"]:
                self.toast("%d more taps to enable developer options" % (7 - self.dev_taps))
        f.info("Short name", SHORT)
        f.info("Developer", DEVELOPER)
        f.info("Device", info.model())
        f.info("Base system", info.os_release())
        f.info("Kernel", info.kernel())
        m = info.meminfo()
        f.info("Memory", util.human_size(m["total"]))
        f.section("Version history")
        for ver, date, title, notes in HISTORY:
            f.row("%s · %s" % (ver, date), title, "update", None, enabled=False)
            for n in notes:
                f.text("• " + n)
        if f.row("Device information", None, "deviceinfo"):
            self.shell.launch("deviceinfo")
        f.text("MicroOS is an independent project. It is inspired by smartphone interfaces but is not "
               "Android and is not affiliated with Google or Raspberry Pi Ltd.")

    def p_developer(self, ui, f):
        s = self.settings
        f.toggle(s, "dev.enabled", "Developer options")
        f.toggle(s, "dev.show_fps", "Show frame time")
        f.toggle(s, "dev.show_touches", "Show touches")
        if f.row("Display backend", s["display.backend"], "display"):
            self.choose("Display backend (restart required)", [("auto", "Automatic"), ("fb", "Framebuffer"),
                                                               ("kmsdrm", "SDL KMS/DRM")], "display.backend")
        if f.row("Terminal", None, "terminal"):
            self.shell.launch("terminal")
        if f.row("System logs", None, "list"):
            self.shell.launch("recovery", {"page": "logs"})
        if f.row("System monitor", None, "monitor"):
            self.shell.launch("sysmon")
        f.toggle(s, "net.ssh", "SSH", on_change=lambda v: priv.call("ssh", "on" if v else "off"))
        f.info("Process RSS", util.human_size(info.own_rss()))
        f.info("Running apps", ", ".join(self.shell.apps) or "none")
        if f.row("Reload app list", "Discover newly installed .mosapp packages", "refresh"):
            from ..applications import registry
            self.shell.apps_info = {a.id: a for a in registry.discover()}
