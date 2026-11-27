"""Scrollable form builder used by Settings and other apps to lay out rows
consistently (same spacing, typography and controls everywhere)."""
import pygame


class Form:
    def __init__(self, ui, rect, sid, pad=None):
        self.ui = ui
        self.rect = rect
        self.sid = sid
        self.pad = ui.dp(8) if pad is None else pad
        self.off = ui.scroll_begin(sid, rect)
        self.y = rect.y + self.pad - self.off
        self.n = 0
        self.x = rect.x + self.pad
        self.w = rect.w - 2 * self.pad
        maxw = ui.dp(760)
        if self.w > maxw:           # tablets / big monitors: keep lines readable, centre the column
            self.x = rect.x + (rect.w - maxw) // 2
            self.w = maxw

    def _id(self, tag):
        self.n += 1
        return "%s:%s:%d" % (self.sid, tag, self.n)

    def take(self, h):
        r = pygame.Rect(self.x, self.y, self.w, h)
        self.y += h
        return r

    def visible(self, r):
        return r.bottom >= self.rect.y and r.y <= self.rect.bottom

    def gap(self, h=8):
        self.y += self.ui.dp(h)

    def section(self, label):
        r = self.take(self.ui.dp(30))
        if self.visible(r):
            self.ui.section(r, label)

    def row(self, title, subtitle=None, icon=None, trailing="chevron", value=None, danger=False, enabled=True,
            icon_color=None, app_icon=None, h=None):
        ui = self.ui
        r = self.take(h or ui.dp(54 if subtitle else 46))
        rid = self._id("row")
        if not self.visible(r):
            return False
        return ui.row(rid, r, title, subtitle, icon, icon_color, trailing, value, danger, enabled, app_icon)

    def toggle(self, settings, key, title, subtitle=None, icon=None, on_change=None, enabled=True):
        val = bool(settings[key])
        if self.row(title, subtitle, icon, "toggle", val, enabled=enabled):
            settings.set(key, not val)
            if on_change:
                on_change(not val)
            return True
        return False

    def info(self, title, value):
        return self.row(title, None, None, str(value), enabled=False)

    def slider(self, title, value, icon=None, enabled=True, fmt=None):
        ui = self.ui
        r = self.take(ui.dp(62))
        sid = self._id("sl")
        if not self.visible(r):
            return value, False
        label = title + ("  " + fmt(value) if fmt else "")
        ui.label(label, r.x + ui.dp(12), r.y + ui.dp(6), 13, ui.t["text"] if enabled else ui.t["text3"])
        v = ui.slider(sid, pygame.Rect(r.x + ui.dp(4), r.y + ui.dp(24), r.w - ui.dp(8), ui.dp(36)), value, enabled, icon)
        released = ui.active == sid and ui.released
        return v, released

    def segmented(self, title, options, value):
        ui = self.ui
        r = self.take(ui.dp(70 if title else 46))
        sid = self._id("seg")
        if not self.visible(r):
            return value
        y = r.y
        if title:
            ui.label(title, r.x + ui.dp(12), r.y + ui.dp(6), 13, ui.t["text"])
            y += ui.dp(26)
        return ui.segmented(sid, pygame.Rect(r.x + ui.dp(8), y, r.w - ui.dp(16), ui.dp(38)), options, value)

    def button(self, label, style="tonal", icon=None, enabled=True):
        ui = self.ui
        r = self.take(ui.dp(52))
        bid = self._id("btn")
        if not self.visible(r):
            return False
        return ui.button(bid, pygame.Rect(r.x + ui.dp(8), r.y + ui.dp(6), r.w - ui.dp(16), ui.dp(40)), label, style, icon, enabled)

    def buttons(self, items):
        """items: list of (label, style). Returns index clicked or None."""
        ui = self.ui
        r = self.take(ui.dp(52))
        clicked = None
        n = len(items)
        w = (r.w - ui.dp(16) - (n - 1) * ui.dp(8)) / float(n)
        for i, (label, style) in enumerate(items):
            bid = self._id("btns")
            if self.visible(r):
                br = pygame.Rect(int(r.x + ui.dp(8) + i * (w + ui.dp(8))), r.y + ui.dp(6), int(w), ui.dp(40))
                if ui.button(bid, br, label, style):
                    clicked = i
        return clicked

    def text(self, s, size=12, color=None):
        ui = self.ui
        h = ui.text_height(s, self.w - ui.dp(24), size) + ui.dp(8)
        r = self.take(h)
        if self.visible(r):
            ui.paragraph(s, pygame.Rect(r.x + ui.dp(12), r.y + ui.dp(4), r.w - ui.dp(24), h), size, color or ui.t["text2"])

    def field(self, value, placeholder="", password=False):
        ui = self.ui
        r = self.take(ui.dp(52))
        fid = self._id("field")
        return ui.text_field(fid, pygame.Rect(r.x + ui.dp(8), r.y + ui.dp(4), r.w - ui.dp(16), ui.dp(42)), value,
                             placeholder, password)

    def custom(self, h, fn):
        r = self.take(h)
        if self.visible(r):
            fn(r)
        return r

    def finish(self):
        used = self.y + self.off - self.rect.y + self.pad
        self.ui.scroll_end(self.sid, used)
        return used
