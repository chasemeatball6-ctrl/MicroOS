"""Multi-line text editing widget (Notes, Text Editor, Terminal input)."""
import pygame


class TextArea:
    def __init__(self, text=""):
        self.text = text
        self.cur = len(text)
        self.version = 0
        self._wrap_key = None
        self._lines = []
        self.dirty = False
        self.undo_stack = []

    def set(self, text):
        self.text = text
        self.cur = min(self.cur, len(text))
        self.version += 1

    def _wrap(self, ui, width, size_px, mono):
        key = (self.version, width, size_px, mono)
        if key == self._wrap_key:
            return self._lines
        f = ui.text.font(size_px, False, mono)
        lines = []
        pos = 0
        for para in self.text.split("\n"):
            start = pos
            if not para:
                lines.append((start, start))
            else:
                i = 0
                n = len(para)
                while i < n:
                    # find max chars that fit
                    lo, hi = i + 1, n
                    if f.size(para[i:n])[0] <= width:
                        j = n
                    else:
                        while lo < hi:
                            mid = (lo + hi + 1) // 2
                            if f.size(para[i:mid])[0] <= width:
                                lo = mid
                            else:
                                hi = mid - 1
                        j = lo
                        sp = para.rfind(" ", i, j)
                        if sp > i:
                            j = sp + 1
                    lines.append((start + i, start + j))
                    i = j
            pos += len(para) + 1
        self._lines = lines
        self._wrap_key = key
        return lines

    def _line_of(self, lines, idx):
        for n, (a, b) in enumerate(lines):
            nxt = lines[n + 1][0] if n + 1 < len(lines) else None
            if a <= idx and (idx < b or (idx == b and (nxt is None or nxt > b))):
                return n
        return len(lines) - 1

    def insert(self, s):
        self.text = self.text[:self.cur] + s + self.text[self.cur:]
        self.cur += len(s)
        self.version += 1
        self.dirty = True

    def draw(self, ui, aid, rect, size=14, mono=False, readonly=False, placeholder=""):
        t = ui.t
        size_px = ui.sp(size)
        pad = ui.dp(10)
        inner_w = rect.w - 2 * pad
        lines = self._wrap(ui, inner_w, size_px, mono)
        lh = ui.text.height(size_px, False, mono) + ui.dp(2)
        content = len(lines) * lh + 2 * pad
        focused = ui.focus == aid
        changed = False
        if focused:
            ui.focus_seen = True
            if not readonly:
                for k in ui.keys:
                    changed |= self._key(k, lines)
                    lines = self._wrap(ui, inner_w, size_px, mono)
                ui.keys = []
                ui.consumed_keys = True
        off = ui.scroll_begin(aid + ":s", rect, content)
        ui.region(aid, rect)
        if not readonly:
            ui.text_inputs.append((aid, pygame.Rect(rect), "area", self))
        if ui.clicked(aid) or (ui.tapped and ui.active == aid + ":s"):
            ui.focus = aid
            ui.reveal_pending = None
            # place cursor at tap position
            ln = int((ui.py - rect.y - pad + off) // lh)
            ln = max(0, min(len(lines) - 1, ln))
            a, b = lines[ln]
            f = ui.text.font(size_px, False, mono)
            x = ui.px - rect.x - pad
            idx = a
            while idx < b and f.size(self.text[a:idx + 1])[0] <= x:
                idx += 1
            self.cur = idx
        y = rect.y + pad - off
        if not self.text and placeholder and not focused:
            ui.label(placeholder, rect.x + pad, y, size, t["text3"], mono=mono)
        cl = self._line_of(lines, self.cur)
        for n, (a, b) in enumerate(lines):
            if y + lh >= rect.y and y <= rect.bottom:
                s = self.text[a:b].rstrip("\n")
                if s:
                    ui.surf.blit(ui.text.render(s, size_px, t["text"], False, mono), (rect.x + pad, y))
                if focused and n == cl and int(ui.now * 2) % 2 == 0 and not readonly:
                    cx = rect.x + pad + ui.text.font(size_px, False, mono).size(self.text[a:self.cur])[0]
                    pygame.draw.line(ui.surf, t["accent"], (cx, y), (cx, y + lh - ui.dp(2)), max(1, ui.dp(2)))
            y += lh
        if focused and not readonly:
            ui.request_tick(ui.now + 0.5)
            # keep cursor visible
            cy = cl * lh + pad
            st = ui.state[aid + ":s"]
            if changed:
                if cy - st["off"] > rect.h - lh - pad:
                    st["off"] = cy - rect.h + lh + pad
                elif cy - st["off"] < 0:
                    st["off"] = max(0, cy - pad)
        ui.scroll_end(aid + ":s", content)
        return changed

    def _key(self, k, lines):
        key = k.key
        t = self.text
        if key == "backspace":
            if self.cur > 0:
                self.text = t[:self.cur - 1] + t[self.cur:]
                self.cur -= 1
            else:
                return False
        elif key == "delete":
            if self.cur < len(t):
                self.text = t[:self.cur] + t[self.cur + 1:]
            else:
                return False
        elif key == "left":
            self.cur = max(0, self.cur - 1)
            return False
        elif key == "right":
            self.cur = min(len(t), self.cur + 1)
            return False
        elif key in ("up", "down"):
            ln = self._line_of(lines, self.cur)
            col = self.cur - lines[ln][0]
            ln2 = ln + (-1 if key == "up" else 1)
            if 0 <= ln2 < len(lines):
                a, b = lines[ln2]
                self.cur = min(a + col, b if ln2 == len(lines) - 1 else max(a, b - (1 if t[b - 1:b] in ("\n", " ") and b > a else 0)))
            return True
        elif key == "home":
            self.cur = lines[self._line_of(lines, self.cur)][0]
            return False
        elif key == "end":
            a, b = lines[self._line_of(lines, self.cur)]
            self.cur = b if b == len(t) or t[b - 1:b] != "\n" else b - 1
            return False
        elif key == "v" and "ctrl" in k.mods:
            from ..core import clipboard
            clip = clipboard.paste()
            self.text = t[:self.cur] + clip + t[self.cur:]
            self.cur += len(clip)
        elif key == "c" and "ctrl" in k.mods:
            from ..core import clipboard
            clipboard.copy(self.text)
            return False
        elif key == "tab":
            self.text = t[:self.cur] + "    " + t[self.cur:]
            self.cur += 4
        elif k.char:
            self.text = t[:self.cur] + k.char + t[self.cur:]
            self.cur += len(k.char)
        else:
            return False
        self.version += 1
        self.dirty = True
        return True
