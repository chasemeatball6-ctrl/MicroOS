"""Notification shade + expandable quick settings panel (Part 13 / Part 14).

Only tiles for hardware/software that is actually present are shown.
"""
import time

import pygame

from ..core import util
from ..hardware import info
from ..network import wifi, bt
from ..themes.palette import mix, on_color

TIMEOUTS = [15, 30, 60, 120, 300, 600, 0]


class Shade:
    def __init__(self, shell):
        self.shell = shell
        self.target = 0.0
        self.pulling = False
        self.expanded = False
        self.hud = None
        self.hud_until = 0
        self._wifi_on = None
        self._bt_on = None
        self._probe_t = 0

    def is_open(self):
        return self.target > 0 or self.pulling or self.shell.ui.state.get("shade:amt", 0) > 0.01

    def toggle(self):
        if self.target > 0:
            self.close()
        else:
            self.open()

    def open(self):
        self.target = 1.0
        self._probe()

    def close(self):
        self.target = 0.0
        self.pulling = False

    def begin_pull(self):
        if not self.pulling:
            self.pulling = True
            self._probe()

    def show_hud(self, kind, value):
        self.hud = (kind, value)
        self.hud_until = time.monotonic() + 1.5
        self.shell.wake()

    def _probe(self):
        # Wi-Fi / Bluetooth state needs subprocesses: do it in the background, at most every 5 s
        if time.monotonic() - self._probe_t < 5:
            return
        self._probe_t = time.monotonic()

        def work():
            if info.wifi_present() and util.have("nmcli"):
                rc, out, _ = util.run(["nmcli", "-t", "radio", "wifi"], timeout=4)
                self._wifi_on = out.strip() == "enabled" if rc == 0 else None
            if info.bluetooth_present() and bt.available():
                self._bt_on = bt.powered()
            util.wake()
        util.bg(work)

    # ------------------------------------------------------------------
    def tiles(self):
        sh = self.shell
        s = sh.settings
        out = []
        if info.wifi_present():
            on = self._wifi_on if self._wifi_on is not None else s["net.wifi"]
            out.append(("wifi", "Wi-Fi", "wifi" if on else "wifi_off", on, self._t_wifi, "wifi"))
        if info.bluetooth_present():
            on = bool(self._bt_on) if self._bt_on is not None else s["net.bluetooth"]
            out.append(("bt", "Bluetooth", "bluetooth" if on else "bt_off", on, self._t_bt, "bluetooth"))
        out.append(("rotate", "Rotate %d°" % s["display.rotation"], "rotate", False, lambda: sh.rotate(90), None))
        out.append(("rlock", "Rotation lock", "rotate_lock", s["display.rotation_lock"],
                    lambda: s.set("display.rotation_lock", not s["display.rotation_lock"]), None))
        out.append(("dnd", "Do not disturb", "dnd", s["notify.dnd"], lambda: s.set("notify.dnd", not s["notify.dnd"]), None))
        out.append(("saver", "Power saving", "leaf", s["power.saver"], lambda: sh.power.set_saver(not s["power.saver"]), None))
        to = s["display.timeout"]
        out.append(("timeout", "Timeout " + (util.human_time(to) if to else "never"), "timer", False, self._t_timeout, None))
        out.append(("theme", "Dark theme", "moon", s["theme.mode"] != "light",
                    lambda: s.set("theme.mode", "light" if s["theme.mode"] != "light" else "dark"), None))
        out.append(("shot", "Screenshot", "screenshot", False, self._t_shot, None))
        out.append(("share", "File sharing", "filesharing", s["net.file_sharing"], self._t_share, "filesharing"))
        out.append(("lock", "Lock screen", "lock", False, self._t_lock, None))
        out.append(("power", "Power", "power", False, lambda: (self.close(), sh.open_power_menu()), None))
        return out

    def _t_wifi(self):
        on = not (self._wifi_on if self._wifi_on is not None else self.shell.settings["net.wifi"])
        self.shell.settings.set("net.wifi", on)
        self._wifi_on = on
        util.Task(wifi.set_enabled, on)

    def _t_bt(self):
        on = not bool(self._bt_on)
        self.shell.settings.set("net.bluetooth", on)
        self._bt_on = on
        util.Task(bt.set_power, on)

    def _t_timeout(self):
        s = self.shell.settings
        cur = s["display.timeout"]
        i = TIMEOUTS.index(cur) if cur in TIMEOUTS else 2
        s.set("display.timeout", TIMEOUTS[(i + 1) % len(TIMEOUTS)])

    def _t_shot(self):
        self.close()
        self.shell.ui.state["shade:amt"] = 0.0
        self.shell.pending_screenshot = True

    def _t_share(self):
        from ..applications import filesharing_server as fss
        s = self.shell.settings
        if s["net.file_sharing"]:
            fss.stop(self.shell)
        else:
            fss.start(self.shell)

    def _t_lock(self):
        self.close()
        self.shell.lock_now()

    # ------------------------------------------------------------------
    def draw(self, ui, screen):
        sh = self.shell
        t = ui.t
        self._draw_hud(ui, screen)
        if sh.mode not in ("main",):
            self.target = 0.0
        tablet = ui.m.tablet
        panel_h = screen.h if not tablet else min(screen.h - ui.dp(16), ui.dp(560))
        amt_key = "shade:amt"
        if self.pulling:
            if ui.down:
                amt = max(0.0, min(1.0, ui.py / float(panel_h * 0.6)))
                ui.set_anim(amt_key, amt)
            else:
                amt = ui.state.get(amt_key, 0)
                self.pulling = False
                self.target = 1.0 if (amt > 0.3 or ui.vy > 500) else 0.0
                if self.target:
                    self._probe()
        amt = ui.state.get(amt_key, 0.0) if self.pulling else ui.anim(amt_key, self.target, 16)
        if amt <= 0.005:
            return
        y0 = int(-(1 - amt) * panel_h)
        # scrim
        ui.rect(screen, (0, 0, 0, int(120 * amt)))
        if tablet:
            # tablet: a floating panel at the top right; tapping outside closes it
            pw = min(screen.w - ui.dp(24), ui.dp(420))
            panel = pygame.Rect(screen.w - pw - ui.dp(10), y0 + ui.dp(8), pw, panel_h)
            ui.blocker("shade:outside", screen)
            if ui.clicked("shade:outside"):
                self.close()
            ui.rect(panel.move(0, ui.dp(3)), (0, 0, 0, 90), ui.dp(24))
            ui.blocker("shade:panel", panel)
            ui.rect(panel, t["shade"], ui.dp(24))
        else:
            panel = pygame.Rect(0, y0, screen.w, panel_h)
            ui.blocker("shade:panel", panel)
            ui.rect(panel, t["shade"])
        if ui.dragging("shade:panel") and ui.drag_axis == "y":
            d = ui.py - ui.press_y
            if d < 0:
                ui.set_anim(amt_key, max(0.0, 1.0 + d / float(panel_h * 0.6)))
                self.target = 1.0
        if ui.released and ui.active == "shade:panel" and ui.moved and ui.py - ui.press_y < -ui.dp(60):
            self.close()
        pad = ui.dp(12)
        X = panel.x + pad          # left edge of the panel content
        R = panel.right - pad      # right edge
        y = panel.y + pad
        # header: date + clock + settings
        from .statusbar import clock_text
        ui.label(clock_text(sh.settings), X + ui.dp(4), y + ui.dp(14), 22, t["text"], True, anchor="ml")
        ui.label(time.strftime("%a %d %b"), X + ui.dp(4) + ui.text.width(clock_text(sh.settings), ui.sp(22), True) + ui.dp(10),
                 y + ui.dp(16), 13, t["text2"], anchor="ml")
        if ui.icon_button("shade:settings", (R - ui.dp(18), y + ui.dp(14)), "gear", 36):
            self.close()
            sh.launch("settings")
        if ui.icon_button("shade:expand", (R - ui.dp(58), y + ui.dp(14)), "up" if self.expanded else "down", 36):
            self.expanded = not self.expanded
        y += ui.dp(36)
        # tiles
        tiles = self.tiles()
        m = ui.m
        cols = 4 if (m.wdp < 420 or tablet) else (6 if m.wdp < 640 else 8)
        rows_all = (len(tiles) + cols - 1) // cols
        rows = rows_all if self.expanded else 1
        tw = (R - X) // cols
        th = ui.dp(62 if not m.compact else 54)
        for i, (tid, label, icon, on, fn, app) in enumerate(tiles[:rows * cols]):
            c, r = i % cols, i // cols
            cell = pygame.Rect(X + c * tw, y + r * th, tw, th)
            bub = pygame.Rect(0, 0, ui.dp(40), ui.dp(40))
            bub.midtop = (cell.centerx, cell.y + ui.dp(2))
            rid = "tile:" + tid
            ui.region(rid, cell, focusable=True)
            col = t["accent"] if on else t["surface3"]
            if ui.is_pressed(rid):
                col = mix(col, (255, 255, 255), 0.2)
            pygame.draw.rect(ui.surf, col, bub, border_radius=ui.dp(14))
            ui.icon(icon, bub.center, 20, on_color(col) if on else t["text"])
            ui.label(label, cell.centerx, bub.bottom + ui.dp(3), 10, t["text2"], anchor="mt", maxw=cell.w - ui.dp(4))
            if ui.clicked(rid):
                fn()
            elif ui.long_pressed(rid) and app:
                self.close()
                sh.launch(app)
        y += rows * th + ui.dp(4)
        # sliders
        sw = R - X
        b = ui.slider("shade:bright", pygame.Rect(X, y, sw, ui.dp(36)), sh.settings["display.brightness"] / 100.0, icon="sun")
        if ui.active == "shade:bright" and (ui.down or ui.released):
            sh.power.set_brightness(int(b * 100))
        y += ui.dp(38)
        if self.expanded:
            if sh.sound.available is None:
                sh.sound.detect()
            if sh.sound.available:
                v = ui.slider("shade:vol", pygame.Rect(X, y, sw, ui.dp(36)), sh.settings["sound.volume"] / 100.0, icon="volume")
                if ui.active == "shade:vol" and ui.released:
                    sh.sound.set_volume(int(v * 100))
                elif ui.active == "shade:vol" and ui.down:
                    sh.settings.set("sound.volume", int(v * 100), defer=True)
                y += ui.dp(38)
        ui.divider(X, y, sw)
        y += ui.dp(6)
        # notifications
        items = sh.notifications.items
        nr = pygame.Rect(X, y, sw, panel.bottom - y - ui.dp(50))
        if not items:
            ui.label("No notifications", nr.centerx, nr.y + ui.dp(30), 13, t["text3"], anchor="c")
        else:
            nh = ui.dp(58)
            off = ui.scroll_begin("shade:list", nr, len(items) * (nh + ui.dp(6)))
            for i, n in enumerate(list(items)):
                rr = pygame.Rect(nr.x, nr.y + i * (nh + ui.dp(6)) - off, nr.w, nh)
                if rr.bottom < nr.y or rr.y > nr.bottom:
                    continue
                rid = "notif:%d" % n.id
                ui.region(rid, rr, drag=True, focusable=True)
                dx = (ui.px - ui.press_x) if ui.dragging(rid) and ui.drag_axis == "x" else 0
                if ui.active == rid and ui.drag_axis == "y" and ui.moved:
                    ui.active = "shade:list"   # vertical drag scrolls the list
                cr = rr.move(dx, 0)
                pygame.draw.rect(ui.surf, t["surface2"], cr, border_radius=ui.dp(14))
                a = sh.apps_info.get(n.app)
                if a:
                    ui.surf.blit(ui.icons.app_icon(a.id, a.glyph, ui.dp(28), sh.settings["theme.icon_shape"]),
                                 (cr.x + ui.dp(10), cr.centery - ui.dp(14)))
                x = cr.x + ui.dp(48)
                ui.label(n.title, x, cr.y + ui.dp(10), 13, t["text"], True, maxw=cr.right - x - ui.dp(60))
                ui.label(time.strftime("%H:%M", time.localtime(n.ts)), cr.right - ui.dp(10), cr.y + ui.dp(10), 10, t["text3"], anchor="tr")
                if n.body:
                    ui.label(n.body, x, cr.y + ui.dp(30), 12, t["text2"], maxw=cr.right - x - ui.dp(10))
                if n.persistent:
                    ui.icon("pin", (cr.right - ui.dp(14), cr.bottom - ui.dp(14)), 12, t["text3"])
                if ui.released and ui.active == rid and abs(ui.px - ui.press_x) > ui.dp(80) and not n.persistent:
                    sh.notifications.remove(nid=n.id)
                elif ui.clicked(rid):
                    if n.action:
                        self.close()
                        n.action()
                    elif a and n.app != sh.fg:
                        self.close()
                        sh.launch(n.app)
            ui.scroll_end("shade:list", len(items) * (nh + ui.dp(6)))
        sh.notifications.unread = 0
        # footer
        fy = panel.bottom - ui.dp(44)
        if items and ui.button("shade:clear", (R - ui.dp(110), fy, ui.dp(110), ui.dp(34)), "Clear all", "tonal"):
            sh.notifications.clear()
        if ui.button("shade:history", (X, fy, ui.dp(110), ui.dp(34)), "History", "text"):
            self.close()
            sh.launch("settings", {"page": "notifications_history"})
        # handle
        hr = pygame.Rect(0, 0, ui.dp(40), ui.dp(4))
        hr.midbottom = (panel.centerx, panel.bottom - ui.dp(4))
        pygame.draw.rect(ui.surf, t["text3"], hr, border_radius=2)

    def _draw_hud(self, ui, screen):
        if not self.hud or ui.now > self.hud_until:
            self.hud = None
            return
        kind, val = self.hud
        t = ui.t
        r = pygame.Rect(0, 0, min(screen.w - ui.dp(40), ui.dp(240)), ui.dp(44))
        r.midtop = (screen.centerx, ui.dp(30))
        pygame.draw.rect(ui.surf, t["surface2"], r, border_radius=r.h // 2)
        ui.icon("volume" if kind == "volume" else "sun", (r.x + ui.dp(22), r.centery), 18, t["text"])
        ui.progress(pygame.Rect(r.x + ui.dp(44), r.centery - ui.dp(3), r.w - ui.dp(64), ui.dp(6)), val / 100.0)
        ui.request_tick(self.hud_until)
