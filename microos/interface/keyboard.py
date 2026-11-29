"""MicroOS virtual (on-screen) keyboard (Part 2 / Part 8 / Part 19).

Appears automatically when a text field gets focus and the user is using
touch (or always / never, see Settings > Keyboard).  Keys are injected into
the normal input stream, so text fields do not know whether a physical or
virtual keyboard is used.  Layout adapts: compact rows on small screens,
wider keys and a number row on large ones.
"""
import pygame

from ..core.input import Ev
from ..themes.palette import mix

LETTERS = ["qwertyuiop", "asdfghjkl", "zxcvbnm"]
SYMBOLS = ["1234567890", "@#$_&-+()/", "*\"':;!?"]
SYMBOLS2 = ["~`|•√π÷×¶∆", "£€¥^°={}\\", "%©®™✓[]"]


class VirtualKeyboard:
    def __init__(self, shell):
        self.shell = shell
        self.shift = False
        self.caps = False
        self.page = 0  # 0 letters, 1 symbols, 2 more symbols
        self.visible_amount = 0.0

    def height(self, ui):
        m = ui.m
        rows = 5 if (not m.compact and m.portrait) else 4
        key_h = ui.dp(38 if m.portrait else 30)
        if m.compact:
            key_h = ui.dp(26 if m.landscape else 30)
        return rows * key_h + ui.dp(8)

    def draw(self, ui, rect):
        before = (self.page, self.shift, self.caps)
        self._draw(ui, rect)
        if (self.page, self.shift, self.caps) != before:
            ui.request_anim()       # keys of the new page / case must show at once, not at the next touch

    def _draw(self, ui, rect):
        t = ui.t
        ui.blocker("osk:bg", rect)
        pygame.draw.rect(ui.surf, mix(t["surface"], t["bg"], 0.3), rect)
        m = ui.m
        number_row = not m.compact and m.portrait
        rows = []
        if self.page == 0:
            if number_row:
                rows.append(list("1234567890"))
            rows += [list(r) for r in LETTERS]
        else:
            src = SYMBOLS if self.page == 1 else SYMBOLS2
            rows += [list(r) for r in src]
        nrows = len(rows) + 1
        kh = (rect.h - ui.dp(8)) // nrows
        gap = ui.dp(3)
        y = rect.y + ui.dp(4)
        for ri, row in enumerate(rows):
            last_letter_row = ri == len(rows) - 1
            n = len(row) + (3 if last_letter_row else 0)
            kw = (rect.w - gap) / 10.0
            total = len(row) * kw + (3 * kw if last_letter_row else 0)
            x = rect.x + (rect.w - total) / 2.0
            if last_letter_row:
                lab = "⇧" if self.page == 0 else ("=\\<" if self.page == 1 else "?123")
                if self._key(ui, "osk:shift", pygame.Rect(int(x), y, int(kw * 1.5) - gap, kh - gap), lab,
                             special=True, active=self.shift or self.caps):
                    if self.page == 0:
                        if self.shift and not self.caps:
                            self.caps = True
                        elif self.caps:
                            self.caps = self.shift = False
                        else:
                            self.shift = True
                    else:
                        self.page = 2 if self.page == 1 else 1
                x += kw * 1.5
            for ch in row:
                shown = ch.upper() if (self.shift or self.caps) and self.page == 0 else ch
                if self._key(ui, "osk:k:" + ch, pygame.Rect(int(x), y, int(kw) - gap, kh - gap), shown):
                    self._emit(ui, ch if shown == ch else shown, ch)
                    if self.shift and not self.caps:
                        self.shift = False
                x += kw
            if last_letter_row:
                if self._key(ui, "osk:bksp", pygame.Rect(int(x), y, int(kw * 1.5) - gap, kh - gap), "⌫", special=True, repeat=True):
                    self.shell.input.post(Ev("key", src="osk", key="backspace"))
            y += kh
        # bottom row
        x = rect.x + gap
        w = rect.w - 2 * gap
        spec = [("osk:page", "ABC" if self.page else "?123", 0.15), ("osk:comma", ",", 0.1), ("osk:space", "space", 0.45),
                ("osk:dot", ".", 0.1), ("osk:enter", "⏎", 0.2)]
        for kid, lab, frac in spec:
            kr = pygame.Rect(int(x), y, int(w * frac) - gap, kh - gap)
            if self._key(ui, kid, kr, lab, special=kid in ("osk:page", "osk:enter")):
                if kid == "osk:page":
                    self.page = 0 if self.page else 1
                elif kid == "osk:space":
                    self.shell.input.post(Ev("key", src="osk", key="space", char=" "))
                elif kid == "osk:enter":
                    self.shell.input.post(Ev("key", src="osk", key="enter", char="\n"))
                elif kid == "osk:comma":
                    self.shell.input.post(Ev("key", src="osk", key="comma", char=","))
                elif kid == "osk:dot":
                    self.shell.input.post(Ev("key", src="osk", key="dot", char="."))
            x += w * frac
        # hide keyboard button
        if ui.icon_button("osk:hide", (rect.right - ui.dp(18), rect.y - ui.dp(16)), "down", 28, bg=t["surface2"]):
            ui.focus = None

    def _emit(self, ui, char, base):
        self.shell.input.post(Ev("key", src="osk", key=base, char=char))
        if self.shell.settings["keyboard.sound"]:
            self.shell.sound.click()

    def _key(self, ui, kid, r, label, special=False, active=False, repeat=False):
        t = ui.t
        ui.region(kid, r)
        pressed = ui.is_pressed(kid)
        bg = t["surface3"] if special else t["surface2"]
        if active:
            bg = t["accent"]
        if pressed:
            bg = mix(bg, t["accent"], 0.5)
        pygame.draw.rect(ui.surf, bg, r, border_radius=ui.dp(6))
        size = 15 if len(label) == 1 else 11
        ui.label(label, r.centerx, r.centery, size, t["text"] if not active else (255, 255, 255), anchor="c", maxw=r.w - 2)
        if pressed and len(label) == 1 and not special:
            # key preview bubble above the finger
            br = pygame.Rect(0, 0, r.w + ui.dp(8), r.h + ui.dp(8))
            br.midbottom = (r.centerx, r.y - ui.dp(2))
            pygame.draw.rect(ui.surf, t["accent"], br, border_radius=ui.dp(8))
            ui.label(label, br.centerx, br.centery, 18, (255, 255, 255), True, anchor="c")
        if repeat and pressed and ui.now - ui.press_t > 0.5:
            ui.request_tick(ui.now + 0.08)
            last = ui.state.get(kid + ":rep", 0)
            if ui.now - last > 0.08:
                ui.state[kid + ":rep"] = ui.now
                return True
        return ui.clicked(kid)
