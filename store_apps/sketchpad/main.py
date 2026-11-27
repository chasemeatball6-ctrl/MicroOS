"""Sketchpad - finger / mouse drawing, saved as PNG in Pictures."""
import os
import time

import pygame

from microos.core import paths
from microos.launcher.appbase import App as BaseApp

COLORS = [(20, 20, 24), (255, 255, 255), (239, 68, 68), (245, 158, 11), (250, 204, 21), (34, 197, 94),
          (47, 123, 255), (139, 92, 246), (236, 72, 153)]
SIZES = [3, 7, 14, 28]


class App(BaseApp):
    def __init__(self, shell, info):
        super().__init__(shell, info)
        self.canvas = None
        self.color = COLORS[6]
        self.size = 7
        self.undo = []
        self.last = None

    def draw(self, ui, rect):
        t = ui.t
        content, act = self.header(ui, rect, "Sketchpad", [("undo", "back"), ("clear", "trash"), ("save", "download")])
        tools_h = ui.dp(46)
        area = pygame.Rect(content.x + ui.dp(6), content.y, content.w - ui.dp(12), content.h - tools_h - ui.dp(4))
        if self.canvas is None or self.canvas.get_size() != area.size:
            old = self.canvas
            self.canvas = pygame.Surface(area.size)
            self.canvas.fill((250, 250, 248))
            if old:
                self.canvas.blit(old, (0, 0))
        if act == "undo" and self.undo:
            self.canvas = self.undo.pop()
        elif act == "clear":
            self.undo.append(self.canvas.copy())
            self.canvas.fill((250, 250, 248))
        elif act == "save":
            os.makedirs(paths.USER_DIRS["Pictures"], exist_ok=True)
            p = os.path.join(paths.USER_DIRS["Pictures"], time.strftime("Sketch_%Y%m%d_%H%M%S.png"))
            pygame.image.save(self.canvas, p)
            self.toast("Saved to Pictures")
        ui.region("sk:area", area, drag=True)
        if ui.active == "sk:area" and (ui.down or ui.released):
            p = (ui.px - area.x, ui.py - area.y)
            if ui.pressed or self.last is None:
                self.undo.append(self.canvas.copy())
                del self.undo[:-15]
                self.last = p
            pygame.draw.line(self.canvas, self.color, self.last, p, self.size)
            pygame.draw.circle(self.canvas, self.color, p, self.size // 2)
            self.last = p
            if ui.released:
                self.last = None
        ui.surf.blit(self.canvas, area)
        pygame.draw.rect(ui.surf, t["divider"], area, 1)
        # tools
        bar = pygame.Rect(content.x, area.bottom + ui.dp(4), content.w, tools_h)
        x = bar.x + ui.dp(10)
        r = ui.dp(13)
        for i, c in enumerate(COLORS):
            cx = x + r
            if cx + r > bar.right - ui.dp(4 * 34):
                break
            rid = "sk:c:%d" % i
            ui.region(rid, pygame.Rect(cx - r, bar.centery - r, 2 * r, 2 * r), focusable=True)
            pygame.draw.circle(ui.surf, c, (cx, bar.centery), r)
            pygame.draw.circle(ui.surf, t["text3"], (cx, bar.centery), r, 1)
            if c == self.color:
                pygame.draw.circle(ui.surf, t["accent"], (cx, bar.centery), r + ui.dp(3), max(2, ui.dp(2)))
            if ui.clicked(rid):
                self.color = c
            x += 2 * r + ui.dp(8)
        x = bar.right - ui.dp(4 * 34) - ui.dp(6)
        for sz in SIZES:
            rid = "sk:s:%d" % sz
            cr = pygame.Rect(x, bar.centery - ui.dp(15), ui.dp(30), ui.dp(30))
            ui.region(rid, cr, focusable=True)
            if sz == self.size:
                pygame.draw.rect(ui.surf, t["accent_soft"], cr, border_radius=ui.dp(8))
            pygame.draw.circle(ui.surf, t["text"], cr.center, max(2, min(cr.w // 2 - 2, sz // 2 + 1)))
            if ui.clicked(rid):
                self.size = sz
            x += ui.dp(34)
