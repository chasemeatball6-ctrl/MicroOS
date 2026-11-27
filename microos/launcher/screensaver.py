"""Clock screensaver: a dim clock that moves every minute (avoids burn-in),
redrawn once per minute only."""
import random
import time

from .statusbar import clock_text


class Screensaver:
    def __init__(self, shell, prev_mode):
        self.shell = shell
        self.prev = prev_mode
        self.pos = None
        self.minute = None

    def draw(self, ui, screen):
        ui.surf.fill((0, 0, 0))
        m = time.localtime().tm_min
        if m != self.minute or self.pos is None:
            self.minute = m
            self.pos = (random.randint(screen.w // 4, screen.w * 3 // 4), random.randint(screen.h // 4, screen.h * 3 // 4))
        ui.label(clock_text(self.shell.settings), self.pos[0], self.pos[1], 36, (120, 126, 150), True, anchor="c")
        ui.label(time.strftime("%a %d %b"), self.pos[0], self.pos[1] + ui.dp(30), 12, (80, 84, 100), anchor="c")
