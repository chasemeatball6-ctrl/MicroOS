"""Software mouse pointer (Part 8).

On the device the pointer is drawn by MicroOS itself, in logical
coordinates, so it is always aligned with the rotated UI, can be resized,
and hides automatically while the touchscreen is used.
"""
import time

import pygame


class Pointer:
    def __init__(self, settings):
        self.settings = settings
        self.pos = (100, 100)
        self.visible = False
        self.last_move = 0.0
        self._fx = 100.0
        self._fy = 100.0

    def clamp(self, size):
        self._fx = min(max(self._fx, 0), size[0] - 1)
        self._fy = min(max(self._fy, 0), size[1] - 1)
        self.pos = (int(self._fx), int(self._fy))

    def move_rel(self, dx, dy, size):
        speed = float(self.settings["mouse.speed"] or 1.0)
        mag = (dx * dx + dy * dy) ** 0.5
        accel = 1.0 + min(mag / 12.0, 1.5)   # gentle acceleration
        self._fx += dx * speed * accel
        self._fy += dy * speed * accel
        self.clamp(size)
        self.show()

    def set(self, x, y):
        self._fx, self._fy = float(x), float(y)
        self.pos = (int(x), int(y))
        self.show()

    def show(self):
        self.visible = True
        self.last_move = time.monotonic()

    def hide(self):
        self.visible = False

    def draw(self, surf, scale, accent):
        if not self.visible:
            return
        s = scale * float(self.settings["mouse.pointer_size"] or 1.0)
        x, y = self.pos
        pts = [(0, 0), (0, 17), (4.5, 13), (8, 20), (11, 19), (7.5, 12), (13, 12)]
        poly = [(x + px * s, y + py * s) for px, py in pts]
        pygame.draw.polygon(surf, (10, 10, 14), [(px + 1, py + 1) for px, py in poly])
        pygame.draw.polygon(surf, (250, 250, 255), poly)
        pygame.draw.polygon(surf, accent, poly, max(1, int(s)))
