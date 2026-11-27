"""Lock screen with optional PIN (Part 2 / Part 19).

Swipe up (touch), click / Enter (mouse, keyboard) to unlock.  With a PIN
set, a PIN pad appears; after 5 wrong attempts input is paused for 30 s.
"""
import time

import pygame

from ..core import util
from ..themes.palette import mix
from . import wallpaper
from .statusbar import clock_text


class LockScreen:
    def __init__(self, shell):
        self.shell = shell
        self.reset()

    def reset(self):
        self.pin = ""
        self.pad = False
        self.fails = 0
        self.blocked_until = 0
        self.shake = 0.0

    def draw(self, ui, screen):
        sh = self.shell
        t = ui.t
        ui.surf.blit(wallpaper.get(sh), (0, 0))
        ui.rect(screen, (0, 0, 0, 90))
        has_pin = bool(sh.settings["lock.pin"])
        if self.pad and has_pin:
            self._pinpad(ui, screen)
            return
        landscape = ui.m.landscape and (ui.m.hdp < 400 or ui.m.tablet)
        big = 72 if ui.m.tablet else 54 if ui.m.size_class == "large" else 44 if not ui.m.compact else 34
        cx = screen.centerx if not landscape else screen.w // 3
        cy = int(screen.h * (0.3 if not landscape else 0.4))
        ui.label(clock_text(sh.settings), cx, cy, big, (255, 255, 255), True, anchor="c")
        ui.label(time.strftime("%A, %d %B"), cx, cy + ui.dp(big * 0.75), 14, (225, 228, 240), anchor="c")
        # notifications preview
        if sh.settings["lock.show_notifications"]:
            items = [n for n in sh.notifications.items if not n.persistent][:3]
            if landscape:
                nx, ny, nw = screen.w // 2 + ui.dp(10), ui.dp(40), screen.w // 2 - ui.dp(30)
            else:
                nx, ny, nw = ui.dp(16), cy + ui.dp(big * 0.75) + ui.dp(30), screen.w - ui.dp(32)
            for n in items:
                r = pygame.Rect(nx, ny, nw, ui.dp(46))
                if r.bottom > screen.h - ui.dp(90):
                    break
                ui.rect(r, (*t["surface"], 170), ui.dp(14))
                ui.label(n.title, r.x + ui.dp(12), r.y + ui.dp(8), 12, t["text"], True, maxw=r.w - ui.dp(24))
                if n.body:
                    ui.label(n.body, r.x + ui.dp(12), r.y + ui.dp(26), 11, t["text2"], maxw=r.w - ui.dp(24))
                ny += ui.dp(52)
        # unlock affordance
        hint_y = screen.bottom - ui.dp(36)
        ui.icon("up", (screen.centerx, hint_y - ui.dp(18)), 22, (230, 232, 240))
        ui.label("Swipe up or tap to unlock" if not has_pin else "Swipe up to enter PIN", screen.centerx, hint_y, 12,
                 (230, 232, 240), anchor="c")
        ui.region("lock:bg", screen, drag=True)
        lift = 0
        if ui.active == "lock:bg" and ui.down and ui.moved:
            lift = max(0, ui.press_y - ui.py)
        go = False
        if ui.active == "lock:bg" and ui.released and ui.moved and (ui.press_y - ui.py > ui.dp(60) or ui.vy < -600):
            go = True
        if ui.clicked("lock:bg"):
            go = True
        for k in list(ui.keys):
            if k.key in ("enter", "space", "up"):
                go = True
                ui.keys.remove(k)
        if lift:
            ui.rect(pygame.Rect(0, screen.h - lift, screen.w, lift), (*t["accent"], 60))
        if go:
            if has_pin:
                self.pad = True
                self.pin = ""
            else:
                sh.unlock()

    def _pinpad(self, ui, screen):
        sh = self.shell
        t = ui.t
        blocked = time.monotonic() < self.blocked_until
        landscape = ui.m.landscape
        if landscape:
            info_r = pygame.Rect(0, 0, screen.w // 2, screen.h)
            pad_r = pygame.Rect(screen.w // 2, ui.dp(10), screen.w // 2 - ui.dp(10), screen.h - ui.dp(20))
        else:
            info_r = pygame.Rect(0, 0, screen.w, int(screen.h * 0.32))
            pad_r = pygame.Rect(ui.dp(16), info_r.bottom, screen.w - ui.dp(32), screen.h - info_r.bottom - ui.dp(12))
        ui.blocker("pin:bg", screen)
        ui.icon("lock", (info_r.centerx, info_r.centery - ui.dp(30)), 26, (255, 255, 255))
        msg = "Enter PIN" if not blocked else "Try again in %ds" % int(self.blocked_until - time.monotonic() + 1)
        ui.label(msg, info_r.centerx, info_r.centery, 15, (255, 255, 255), True, anchor="c")
        if blocked:
            ui.request_tick(ui.now + 1)
        # dots
        shake = 0
        if self.shake > 0:
            self.shake = max(0.0, self.shake - ui.dt * 3)
            shake = int(ui.dp(8) * (self.shake * 6 % 2 - 1))
            ui.request_anim()
        n = max(4, len(self.pin))
        dx = ui.dp(18)
        x0 = info_r.centerx - (n - 1) * dx // 2 + shake
        for i in range(n):
            filled = i < len(self.pin)
            pygame.draw.circle(ui.surf, (255, 255, 255), (x0 + i * dx, info_r.centery + ui.dp(30)), ui.dp(5),
                               0 if filled else max(1, ui.dp(1)))
        keys = ["1", "2", "3", "4", "5", "6", "7", "8", "9", "back", "0", "ok"]
        kw = pad_r.w / 3.0
        kh = min(pad_r.h / 4.0, ui.dp(64))
        y0 = pad_r.y + (pad_r.h - kh * 4) / 2
        size = min(kw, kh) * 0.86
        for i, k in enumerate(keys):
            c = (int(pad_r.x + kw * (i % 3) + kw / 2), int(y0 + kh * (i // 3) + kh / 2))
            r = pygame.Rect(0, 0, size, size)
            r.center = c
            rid = "pin:" + k
            ui.region(rid, r, focusable=True)
            col = (*mix(t["surface2"], (255, 255, 255), 0.1), 170 if not ui.is_pressed(rid) else 255)
            ui.rect(r, col, int(size // 2))
            if k == "back":
                ui.icon("back", c, 20, (255, 255, 255))
            elif k == "ok":
                ui.icon("check", c, 22, t["accent"])
            else:
                ui.label(k, c[0], c[1], 22, (255, 255, 255), anchor="c")
            if ui.clicked(rid) and not blocked:
                self._press(k)
        for k in list(ui.keys):
            if blocked:
                break
            if k.char and k.char.isdigit():
                self._press(k.char)
            elif k.key == "backspace":
                self._press("back")
            elif k.key == "enter":
                self._press("ok")
            elif k.key == "esc":
                self.pad = False
            ui.keys.remove(k) if k in ui.keys else None
        if ui.button("pin:cancel", (info_r.centerx - ui.dp(50), info_r.bottom - ui.dp(44), ui.dp(100), ui.dp(34)), "Cancel", "text",
                     color=(255, 255, 255)):
            self.pad = False

    def _press(self, k):
        if k == "back":
            self.pin = self.pin[:-1]
        elif k == "ok":
            self._check()
        elif len(self.pin) < 12:
            self.pin += k
            if len(self.pin) >= 4 and util.check_pin(self.pin, self.shell.settings["lock.pin"]):
                self._check()

    def _check(self):
        if util.check_pin(self.pin, self.shell.settings["lock.pin"]):
            self.reset()
            self.shell.unlock()
        else:
            self.fails += 1
            self.pin = ""
            self.shake = 1.0
            if self.fails >= 5:
                self.blocked_until = time.monotonic() + 30
                self.fails = 0
