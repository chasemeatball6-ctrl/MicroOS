"""Font loading, cached text rendering and wrapping."""
import os
from collections import OrderedDict

import pygame

FONT_DIRS = ["/usr/share/fonts/truetype/dejavu", "/usr/share/fonts/TTF", "/usr/share/fonts/dejavu"]
FILES = {
    (False, False): "DejaVuSans.ttf", (True, False): "DejaVuSans-Bold.ttf",
    (False, True): "DejaVuSansMono.ttf", (True, True): "DejaVuSansMono-Bold.ttf",
}


def _find(name):
    for d in FONT_DIRS:
        p = os.path.join(d, name)
        if os.path.exists(p):
            return p
    return None


class Text:
    def __init__(self):
        self.fonts = {}
        self.cache = OrderedDict()
        self.max_cache = 700
        self.bold_all = False

    def font(self, size, bold=False, mono=False):
        bold = bold or self.bold_all
        key = (size, bold, mono)
        f = self.fonts.get(key)
        if f is None:
            path = _find(FILES[(bold, mono)])
            f = pygame.font.Font(path, size) if path else pygame.font.Font(None, int(size * 1.3))
            self.fonts[key] = f
        return f

    def render(self, s, size, color, bold=False, mono=False):
        key = (s, size, tuple(color), bold, mono)
        surf = self.cache.get(key)
        if surf is None:
            surf = self.font(size, bold, mono).render(s, True, color)
            self.cache[key] = surf
            if len(self.cache) > self.max_cache:
                self.cache.popitem(last=False)
        else:
            self.cache.move_to_end(key)
        return surf

    def width(self, s, size, bold=False, mono=False):
        return self.font(size, bold, mono).size(s)[0]

    def height(self, size, bold=False, mono=False):
        return self.font(size, bold, mono).get_linesize()

    def ellipsize(self, s, size, maxw, bold=False, mono=False):
        f = self.font(size, bold, mono)
        if f.size(s)[0] <= maxw:
            return s
        lo, hi = 0, len(s)
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if f.size(s[:mid] + "…")[0] <= maxw:
                lo = mid
            else:
                hi = mid - 1
        return s[:lo] + "…"

    def wrap(self, s, size, maxw, bold=False, mono=False, max_lines=None):
        f = self.font(size, bold, mono)
        lines = []
        for para in s.split("\n"):
            if not para:
                lines.append("")
                continue
            cur = ""
            for word in para.split(" "):
                cand = word if not cur else cur + " " + word
                if f.size(cand)[0] <= maxw:
                    cur = cand
                    continue
                if cur:
                    lines.append(cur)
                # break very long words
                while f.size(word)[0] > maxw and len(word) > 1:
                    i = len(word)
                    while i > 1 and f.size(word[:i])[0] > maxw:
                        i -= 1
                    lines.append(word[:i])
                    word = word[i:]
                cur = word
            lines.append(cur)
            if max_lines and len(lines) >= max_lines:
                break
        if max_lines and len(lines) > max_lines:
            lines = lines[:max_lines]
            lines[-1] = self.ellipsize(lines[-1] + "…", size, maxw, bold, mono)
        return lines
