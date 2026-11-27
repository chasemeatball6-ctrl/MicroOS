"""First-boot setup wizard (Part 7).

Pages: welcome, language, time zone, Wi-Fi, device name, orientation,
touchscreen check, camera check, theme, PIN, finish.  Everything is saved
immediately; the wizard can be re-run from Settings > System.
"""
import os
import time

import pygame

from .. import PRODUCT, TAGLINE
from ..core import util, priv
from ..hardware import info
from ..network import wifi
from ..themes.palette import ACCENTS
from . import screens

LANGS = [("en", "English"), ("es", "Español"), ("fr", "Français"), ("de", "Deutsch"), ("it", "Italiano"),
         ("pt", "Português"), ("nl", "Nederlands"), ("pl", "Polski")]
ZONES_FALLBACK = ["UTC", "Europe/London", "Europe/Berlin", "Europe/Paris", "Europe/Madrid", "America/New_York",
                  "America/Chicago", "America/Denver", "America/Los_Angeles", "America/Sao_Paulo", "Asia/Tokyo",
                  "Asia/Kolkata", "Asia/Shanghai", "Australia/Sydney", "Africa/Johannesburg"]


def timezones():
    p = "/usr/share/zoneinfo/tzdata.zi"
    zones = []
    try:
        with open("/usr/share/zoneinfo/zone1970.tab") as f:
            for ln in f:
                if ln.startswith("#"):
                    continue
                parts = ln.split("\t")
                if len(parts) >= 3:
                    zones.append(parts[2].strip())
    except OSError:
        pass
    return ["UTC"] + sorted(set(zones)) if zones else ZONES_FALLBACK


class Wizard:
    PAGES = ["welcome", "language", "timezone", "wifi", "name", "orientation", "touch", "camera", "theme", "pin", "finish"]

    def __init__(self, shell):
        self.shell = shell
        self.i = 0
        self.zones = None
        self.zone_q = ""
        self.nets = None
        self.scan_task = None
        self.conn_task = None
        self.name = shell.settings["device.name"]
        self.pin1 = ""
        self.pin2 = ""
        self.touch_hits = 0
        self.touch_seen = False
        self.cams = None

    def back(self):
        if self.i > 0:
            self.i -= 1

    def next(self):
        if self.i < len(self.PAGES) - 1:
            self.i += 1
        self.shell.ui.focus = None

    def draw(self, ui, screen):
        sh = self.shell
        t = ui.t
        ui.surf.fill(t["bg"])
        page = self.PAGES[self.i]
        pad = ui.dp(16)
        # progress dots
        n = len(self.PAGES)
        dw = ui.dp(10)
        x0 = screen.centerx - (n - 1) * dw // 2
        for k in range(n):
            pygame.draw.circle(ui.surf, t["accent"] if k <= self.i else t["surface3"], (x0 + k * dw, ui.dp(12)), ui.dp(3))
        foot_h = ui.dp(60)
        body = pygame.Rect(pad, ui.dp(26), screen.w - 2 * pad, screen.h - ui.dp(26) - foot_h - (sh.osk.height(ui) if sh.osk_visible() else 0))
        getattr(self, "p_" + page)(ui, body)
        # footer
        fy = screen.h - foot_h + ui.dp(10) - (sh.osk.height(ui) if sh.osk_visible() else 0)
        if self.i > 0 and page != "finish":
            if ui.button("wiz:back", (pad, fy, ui.dp(72), ui.dp(40)), "Back", "text"):
                self.back()
        label = {"welcome": "Get started", "finish": "Start using MicroOS", "wifi": "Next", "pin": "Next"}.get(page, "Next")
        skip = page in ("wifi", "pin", "camera", "touch")
        narrow = screen.w < ui.dp(400)
        bw = min(screen.w - 2 * pad, ui.dp(220)) if page == "finish" else ui.dp(110 if narrow else 150)
        if ui.button("wiz:next", (screen.w - pad - bw, fy, bw, ui.dp(40)), label):
            self._commit(page)
        if skip and ui.button("wiz:skip", (screen.w - pad - bw - ui.dp(76), fy, ui.dp(72), ui.dp(40)), "Skip", "text"):
            self.next()

    def _commit(self, page):
        s = self.shell.settings
        if page == "name":
            name = "".join(c for c in self.name.strip().lower().replace(" ", "-") if c.isalnum() or c == "-")[:32] or "microos"
            s.set("device.name", name)
            util.bg(priv.call, "set-hostname", name)
        elif page == "pin":
            if self.pin1:
                if len(self.pin1) < 4 or not self.pin1.isdigit():
                    self.shell.toast("PIN must be at least 4 digits")
                    return
                if self.pin1 != self.pin2:
                    self.shell.toast("PINs do not match")
                    return
                s.set("lock.pin", util.hash_pin(self.pin1))
        elif page == "finish":
            self.shell.finish_wizard()
            return
        self.next()

    # ------------------------------------------------------------------
    def title(self, ui, body, title, sub=""):
        t = ui.t
        ui.label(title, body.x, body.y + ui.dp(6), 20 if not ui.m.compact else 17, t["text"], True, maxw=body.w)
        y = body.y + ui.dp(38)
        if sub:
            y += ui.paragraph(sub, pygame.Rect(body.x, y, body.w, ui.dp(60)), 12, t["text2"]) + ui.dp(8)
        return pygame.Rect(body.x, y, body.w, body.bottom - y)

    def p_welcome(self, ui, body):
        t = ui.t
        lsz = int(min(body.w, body.h) * 0.4)
        lg = screens.logo(lsz)
        cy = body.y + body.h * 0.38
        ui.surf.blit(lg, lg.get_rect(center=(body.centerx, int(cy))))
        ui.label("Welcome to " + PRODUCT, body.centerx, int(cy + lsz / 2 + ui.dp(14)), 20, t["text"], True, anchor="mt")
        ui.label(TAGLINE, body.centerx, int(cy + lsz / 2 + ui.dp(44)), 11, t["text2"], anchor="mt")
        ui.label("Works with touch, mouse or keyboard", body.centerx, int(cy + lsz / 2 + ui.dp(64)), 11, t["text3"], anchor="mt")

    def p_language(self, ui, body):
        s = self.shell.settings
        r = self.title(ui, body, "Language", "Interface text is English in MOS 1.0; the choice is saved for "
                                             "keyboard layout and future translations.")
        rh = ui.dp(44)
        off = ui.scroll_begin("wiz:lang", r, rh * len(LANGS))
        for k, (code, name) in enumerate(LANGS):
            if ui.row("wiz:l:" + code, pygame.Rect(r.x, r.y + k * rh - off, r.w, rh), name, trailing="radio",
                      value=s["device.language"] == code):
                s.set("device.language", code)
        ui.scroll_end("wiz:lang", rh * len(LANGS))

    def p_timezone(self, ui, body):
        s = self.shell.settings
        r = self.title(ui, body, "Time zone", "Current: %s" % s["device.timezone"])
        if self.zones is None:
            self.zones = timezones()
        self.zone_q, _ = ui.text_field("wiz:tzq", (r.x, r.y, r.w, ui.dp(40)), self.zone_q, "Search city or region")
        q = self.zone_q.lower().replace(" ", "_")
        zs = [z for z in self.zones if q in z.lower()] if q else self.zones
        lr = pygame.Rect(r.x, r.y + ui.dp(48), r.w, r.h - ui.dp(48))
        rh = ui.dp(40)
        off = ui.scroll_begin("wiz:tz", lr, rh * len(zs))
        first = max(0, off // rh)
        for k in range(first, min(len(zs), first + lr.h // rh + 2)):
            z = zs[k]
            if ui.row("wiz:z:" + z, pygame.Rect(lr.x, lr.y + k * rh - off, lr.w, rh), z.replace("_", " "), trailing="radio",
                      value=s["device.timezone"] == z):
                s.set("device.timezone", z)
                os.environ["TZ"] = z
                time.tzset()
                util.bg(priv.call, "set-timezone", z)
        ui.scroll_end("wiz:tz", rh * len(zs))

    def p_wifi(self, ui, body):
        t = ui.t
        r = self.title(ui, body, "Connect to Wi-Fi", "Optional. Needed for Weather, Browser, Downloads and updates.")
        if not info.wifi_present() or not util.have("nmcli"):
            ui.empty(r, "wifi_off", "No Wi-Fi adapter found", "You can connect later in Settings > Network.")
            return
        if self.scan_task is None:
            self.scan_task = util.Task(wifi.scan)
        if not self.scan_task.done:
            ui.spinner((r.centerx, r.y + ui.dp(40)))
            ui.label("Scanning…", r.centerx, r.y + ui.dp(70), 12, t["text2"], anchor="c")
            return
        nets = self.scan_task.result or []
        if ui.button("wiz:rescan", (r.right - ui.dp(100), r.y - ui.dp(4), ui.dp(100), ui.dp(32)), "Rescan", "text", icon="refresh"):
            self.scan_task = None
            return
        if self.conn_task and not self.conn_task.done:
            ui.spinner((r.centerx, r.y + ui.dp(60)))
            ui.label("Connecting…", r.centerx, r.y + ui.dp(90), 12, t["text2"], anchor="c")
            return
        if self.conn_task and self.conn_task.done:
            ok, msg = self.conn_task.result or (False, self.conn_task.error)
            self.shell.toast("Connected" if ok else "Could not connect: %s" % msg)
            self.conn_task = None
            self.scan_task = None
            if ok:
                self.next()
            return
        lr = pygame.Rect(r.x, r.y + ui.dp(34), r.w, r.h - ui.dp(34))
        rh = ui.dp(48)
        off = ui.scroll_begin("wiz:nets", lr, rh * len(nets))
        for k, n in enumerate(nets):
            sub = ("Connected · " if n["active"] else "") + (n["security"] or "Open")
            if ui.row("wiz:n:%d" % k, pygame.Rect(lr.x, lr.y + k * rh - off, lr.w, rh), n["ssid"], sub, icon="wifi",
                      trailing="%d%%" % n["signal"]):
                if n["security"]:
                    self.shell.prompt("Password for %s" % n["ssid"], "", lambda pw, n=n: self._connect(n["ssid"], pw),
                                      password=True, ok="Connect")
                else:
                    self._connect(n["ssid"], "")
        ui.scroll_end("wiz:nets", rh * len(nets))
        if not nets:
            ui.empty(lr, "wifi", "No networks found")

    def _connect(self, ssid, pw):
        self.conn_task = util.Task(wifi.connect, ssid, pw)

    def p_name(self, ui, body):
        r = self.title(ui, body, "Device name", "Shown on your network and when sharing files.")
        self.name, sub = ui.text_field("wiz:name", (r.x, r.y, r.w, ui.dp(44)), self.name, "microos")
        if sub:
            self._commit("name")

    def p_orientation(self, ui, body):
        s = self.shell.settings
        r = self.title(ui, body, "Screen orientation", "Choose how your screen is mounted. The layout reorganizes "
                                                      "itself immediately.")
        rot = ui.segmented("wiz:rot", (r.x, r.y, r.w, ui.dp(40)), [(0, "0°"), (90, "90°"), (180, "180°"), (270, "270°")],
                           s["display.rotation"])
        if rot != s["display.rotation"]:
            s.set("display.rotation", rot)
        m = self.shell.metrics
        ui.label("%s · %d × %d" % ("Portrait" if m.portrait else "Landscape", m.w, m.h), r.x, r.y + ui.dp(52), 13,
                 ui.t["text"], True, maxw=r.w)
        ui.label("Change it any time from quick settings or Settings > Rotation.", r.x, r.y + ui.dp(74), 11,
                 ui.t["text3"], maxw=r.w)

    def p_touch(self, ui, body):
        t = ui.t
        kinds = self.shell.input.kinds_present()
        has_touch = "touch" in kinds or "abspointer" in kinds
        sub = "Touchscreen detected." if has_touch else "No touchscreen detected - a mouse or keyboard works too."
        if "mouse" in kinds:
            sub += " Mouse detected."
        r = self.title(ui, body, "Touchscreen", sub + " Tap the target to check alignment.")
        tr = pygame.Rect(0, 0, ui.dp(70), ui.dp(70))
        tr.center = r.center
        ui.region("wiz:target", tr)
        pygame.draw.circle(ui.surf, t["accent"] if self.touch_hits else t["surface3"], tr.center, tr.w // 2)
        pygame.draw.circle(ui.surf, t["text"], tr.center, ui.dp(4))
        if ui.clicked("wiz:target"):
            self.touch_hits += 1
        if ui.tapped and ui.hot != "wiz:target" and r.collidepoint(ui.px, ui.py):
            self.touch_seen = True
        msg = "Aligned - %d tap(s) on target" % self.touch_hits if self.touch_hits else \
            ("Missed the target: run calibration from Settings > Touchscreen" if self.touch_seen else "")
        ui.label(msg, r.centerx, tr.bottom + ui.dp(16), 12, t["text2"], anchor="mt", maxw=r.w)
        if ui.button("wiz:calib", (r.centerx - ui.dp(90), r.bottom - ui.dp(44), ui.dp(180), ui.dp(38)), "Calibrate now", "tonal"):
            from ..settings.calibration import CalibrationScreen
            self.shell.dialog(CalibrationScreen(self.shell))

    def p_camera(self, ui, body):
        t = ui.t
        if self.cams is None:
            self.cams = info.cameras()
        r = self.title(ui, body, "Camera", "MicroOS uses standard USB (UVC / V4L2) webcams.")
        if self.cams:
            for k, (dev, name) in enumerate(self.cams):
                ui.row("wiz:c:%d" % k, pygame.Rect(r.x, r.y + k * ui.dp(48), r.w, ui.dp(48)), name, dev, icon="camera",
                       trailing="check", value=True)
        else:
            ui.empty(r, "camera", "No camera connected", "Plug in a USB webcam at any time - MicroOS detects it automatically.")
        if ui.button("wiz:recheck", (r.centerx - ui.dp(70), r.bottom - ui.dp(44), ui.dp(140), ui.dp(38)), "Check again", "tonal"):
            self.cams = None

    def p_theme(self, ui, body):
        s = self.shell.settings
        r = self.title(ui, body, "Choose a look")
        mode = ui.segmented("wiz:mode", (r.x, r.y, r.w, ui.dp(40)), [("dark", "Dark"), ("light", "Light")], s["theme.mode"])
        if mode != s["theme.mode"]:
            s.set("theme.mode", mode)
        ui.label("Accent colour", r.x, r.y + ui.dp(56), 13, ui.t["text2"])
        x = r.x
        y = r.y + ui.dp(80)
        sz = ui.dp(40)
        for key, (name, col) in ACCENTS.items():
            if x + sz > r.right:
                x = r.x
                y += sz + ui.dp(10)
            cr = pygame.Rect(x, y, sz, sz)
            ui.region("wiz:acc:" + key, cr, focusable=True)
            pygame.draw.circle(ui.surf, col, cr.center, sz // 2)
            if s["theme.accent"] == key:
                pygame.draw.circle(ui.surf, ui.t["text"], cr.center, sz // 2 + ui.dp(3), max(2, ui.dp(2)))
            if ui.clicked("wiz:acc:" + key):
                s.set("theme.accent", key)
            x += sz + ui.dp(10)

    def p_pin(self, ui, body):
        r = self.title(ui, body, "Device PIN (optional)", "Protects the lock screen. Leave empty for no PIN.")
        self.pin1, _ = ui.text_field("wiz:pin1", (r.x, r.y, r.w, ui.dp(44)), self.pin1, "New PIN (4+ digits)", password=True)
        self.pin2, _ = ui.text_field("wiz:pin2", (r.x, r.y + ui.dp(54), r.w, ui.dp(44)), self.pin2, "Confirm PIN", password=True)

    def p_finish(self, ui, body):
        t = ui.t
        s = self.shell.settings
        r = self.title(ui, body, "You're all set")
        lines = [("Device name", s["device.name"]), ("Time zone", s["device.timezone"]),
                 ("Orientation", "%d°" % s["display.rotation"]), ("Theme", s["theme.mode"].title()),
                 ("PIN", "Set" if s["lock.pin"] else "None")]
        for k, (a, b) in enumerate(lines):
            ui.row("wiz:f:%d" % k, pygame.Rect(r.x, r.y + k * ui.dp(40), r.w, ui.dp(40)), a, trailing=b, enabled=False)
