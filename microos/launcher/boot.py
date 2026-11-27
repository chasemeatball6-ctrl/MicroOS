"""MicroOS boot animation and hardware initialisation (Part 5).

The animation runs while real initialisation steps execute in a background
thread; each step's label is shown under the loading bar.  Kept short and
cheap: a logo that scales in, a sweeping progress bar, a few text lines.
"""
import math
import time

import pygame

from .. import BOOT_TEXT, TAGLINE, INIT_TEXT, VERSION_NAME
from ..core import util, log
from ..hardware import info
from ..themes.palette import radial_glow, BRAND_BLUE, BRAND_PURPLE, BRAND_BLACK, mix
from . import screens

L = log.get("boot")


class BootSequence:
    MIN_TIME = 2.6

    def __init__(self, shell):
        self.shell = shell
        self.steps = [
            ("Detecting display", self._display),
            ("Initializing touchscreen", self._touch),
            ("Scanning USB devices", self._usb),
            ("Checking cameras", self._camera),
            ("Starting MicroOS services", self._services),
            ("Loading interface", self._interface),
        ]
        self.idx = 0
        self.label = INIT_TEXT
        self.t0 = None
        self.done = False
        self.report = {}

    def start(self):
        self.t0 = time.monotonic()
        if self.shell.settings["anim.enabled"] is False or self.shell.mode_arg == "recovery":
            self.MIN_TIME = 0.8
        util.bg(self._run)

    def _run(self):
        for i, (label, fn) in enumerate(self.steps):
            self.idx = i
            self.label = label
            util.wake()
            try:
                fn()
            except Exception:
                L.exception("boot step %s failed", label)
        self.idx = len(self.steps)
        self.done = True
        util.wake()

    def _display(self):
        m = self.shell.metrics
        self.report["display"] = "%s via %s" % (m.describe(), self.shell.backend.name)

    def _touch(self):
        ev = self.shell.input.evdev
        for _ in range(10):          # devices may still be appearing while udev settles
            if ev is None:
                break
            ev.scan()
            if ev.devices:
                break
            time.sleep(0.2)
        kinds = self.shell.input.kinds_present()
        self.report["input"] = sorted(kinds)

    def _usb(self):
        self.report["usb"] = info.usb_devices()

    def _camera(self):
        self.report["cameras"] = info.cameras()

    def _services(self):
        self.shell.sound.detect()
        self.shell.notifications.prune()

    def _interface(self):
        # warm caches for the first frames
        sh = self.shell
        for a in list(sh.apps_info.values())[:12]:
            sh.icons.app_icon(a.id, a.glyph, sh.ui.dp(46), sh.settings["theme.icon_shape"])
        L.info("boot report: %s", self.report)

    def finished(self):
        return self.done and time.monotonic() - self.t0 >= self.MIN_TIME

    def draw(self, ui, screen):
        el = time.monotonic() - (self.t0 or time.monotonic())
        W, H = screen.size
        ui.surf.fill(BRAND_BLACK)
        # background glow pulse
        pulse = 0.5 + 0.5 * math.sin(el * 2.2)
        gw, gh = max(16, W // 10), max(16, H // 10)
        glow = radial_glow((gw, gh), (gw // 2, int(gh * 0.38)), min(gw, gh) * 0.6, mix(BRAND_BLUE, BRAND_PURPLE, pulse),
                           int(70 + 40 * pulse))
        ui.surf.blit(pygame.transform.smoothscale(glow, (W, H)), (0, 0))
        # logo scales in with an ease-out
        p = min(1.0, el / 0.7)
        ease = 1 - (1 - p) ** 3
        full = int(min(W, H) * 0.30)
        sz = max(8, int(full * (0.6 + 0.4 * ease)))
        lg = screens.logo(full)
        if sz != full:
            lg = pygame.transform.smoothscale(lg, (sz, sz))
        cy = int(H * 0.38)
        lg.set_alpha(int(255 * ease))
        ui.surf.blit(lg, lg.get_rect(center=(W // 2, cy)))
        # wordmark + subtitles fade in
        a = min(1.0, max(0.0, (el - 0.4) / 0.5))
        col = tuple(int(c * a) for c in (245, 246, 250))
        ui.label(BOOT_TEXT, W // 2, cy + full // 2 + ui.dp(12), 26, col, True, anchor="mt")
        ui.label(TAGLINE, W // 2, cy + full // 2 + ui.dp(46), 10, tuple(int(c * a) for c in (150, 156, 190)), anchor="mt")
        # loading bar
        bw = int(min(W * 0.5, ui.dp(220)))
        bar = pygame.Rect(W // 2 - bw // 2, H - ui.dp(54), bw, ui.dp(4))
        pygame.draw.rect(ui.surf, (36, 36, 52), bar, border_radius=bar.h)
        prog = min(1.0, (self.idx + (0.5 if not self.done else 0)) / float(len(self.steps)))
        shown = ui.anim("boot:prog", prog, 6)
        fill = pygame.Rect(bar.x, bar.y, max(bar.h, int(bw * shown)), bar.h)
        pygame.draw.rect(ui.surf, BRAND_BLUE, fill, border_radius=bar.h)
        # sweeping highlight
        sx = bar.x + int(((el * 0.8) % 1.0) * fill.w)
        pygame.draw.circle(ui.surf, (200, 220, 255), (sx, bar.centery), bar.h)
        ui.label(INIT_TEXT, W // 2, bar.y - ui.dp(10), 10, (120, 126, 150), True, anchor="mb")
        ui.label(self.label, W // 2, bar.bottom + ui.dp(10), 10, (110, 116, 140), anchor="mt")
        ui.label(VERSION_NAME, W - ui.dp(8), H - ui.dp(6), 9, (80, 84, 104), anchor="br")
        ui.request_anim()
