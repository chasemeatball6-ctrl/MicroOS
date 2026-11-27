"""Modal dialogs, context menus and toasts shared by the whole OS."""
import pygame

from ..themes.palette import mix


class Dialog:
    closed = False

    def close(self):
        self.closed = True

    def card_rect(self, ui, screen, h):
        w = min(screen.w - ui.dp(32), ui.dp(380))
        r = pygame.Rect(0, 0, w, min(h, screen.h - ui.dp(24)))
        r.center = screen.center
        return r

    def scrim(self, ui, screen, dismiss=True):
        ui.rect(screen, ui.t["scrim"])
        ui.blocker("dlg:scrim", screen)
        if dismiss and ui.clicked("dlg:scrim"):
            self.close()
        if any(k.key == "esc" for k in ui.keys):
            self.close()


class Confirm(Dialog):
    def __init__(self, title, message="", ok="OK", on_ok=None, cancel="Cancel", danger=False, on_cancel=None):
        self.title, self.message, self.ok, self.cancel = title, message, ok, cancel
        self.on_ok, self.on_cancel, self.danger = on_ok, on_cancel, danger

    def draw(self, ui, screen):
        self.scrim(ui, screen)
        t = ui.t
        inner_w = min(screen.w - ui.dp(32), ui.dp(380)) - ui.dp(40)
        mh = ui.text_height(self.message, inner_w, 13) if self.message else 0
        h = ui.dp(20 + 30 + 16 + 44 + 16) + mh
        r = self.card_rect(ui, screen, h)
        ui.blocker("dlg:card", r)
        ui.card(r, t["surface"], 20)
        ui.label(self.title, r.x + ui.dp(20), r.y + ui.dp(20), 17, t["text"], True, maxw=r.w - ui.dp(40))
        if self.message:
            ui.paragraph(self.message, pygame.Rect(r.x + ui.dp(20), r.y + ui.dp(52), inner_w, mh), 13, t["text2"])
        bw = (r.w - ui.dp(52)) // 2
        by = r.bottom - ui.dp(56)
        buttons = []
        if self.cancel:
            if ui.button("dlg:cancel", (r.x + ui.dp(20), by, bw, ui.dp(40)), self.cancel, "tonal"):
                self.close()
                if self.on_cancel:
                    self.on_cancel()
            x_ok = r.x + ui.dp(32) + bw
        else:
            bw = r.w - ui.dp(40)
            x_ok = r.x + ui.dp(20)
        if ui.button("dlg:ok", (x_ok, by, bw, ui.dp(40)), self.ok, "danger" if self.danger else "filled"):
            self.close()
            if self.on_ok:
                self.on_ok()
        for k in ui.keys:
            if k.key == "enter":
                self.close()
                if self.on_ok:
                    self.on_ok()


class Alert(Confirm):
    def __init__(self, title, message="", ok="OK"):
        super().__init__(title, message, ok, cancel=None)


class Prompt(Dialog):
    def __init__(self, title, value="", on_ok=None, placeholder="", password=False, ok="OK", message=""):
        self.title, self.value, self.on_ok = title, value, on_ok
        self.placeholder, self.password, self.ok, self.message = placeholder, password, ok, message
        self.first = True

    def draw(self, ui, screen):
        self.scrim(ui, screen, dismiss=False)
        t = ui.t
        h = ui.dp(20 + 30 + 52 + 64) + (ui.dp(24) if self.message else 0)
        # sit above the virtual keyboard
        r = self.card_rect(ui, screen, h)
        r.y = max(screen.y + ui.dp(12), min(r.y, screen.bottom - h - ui.dp(8)))
        ui.blocker("dlg:card", r)
        ui.card(r, t["surface"], 20)
        ui.label(self.title, r.x + ui.dp(20), r.y + ui.dp(18), 17, t["text"], True, maxw=r.w - ui.dp(40))
        y = r.y + ui.dp(50)
        if self.message:
            ui.label(self.message, r.x + ui.dp(20), y, 12, t["text2"], maxw=r.w - ui.dp(40))
            y += ui.dp(24)
        if self.first:
            ui.focus = "dlg:field"
            self.first = False
        self.value, sub = ui.text_field("dlg:field", (r.x + ui.dp(20), y, r.w - ui.dp(40), ui.dp(40)), self.value,
                                        self.placeholder, self.password)
        bw = (r.w - ui.dp(52)) // 2
        by = r.bottom - ui.dp(56)
        if ui.button("dlg:cancel", (r.x + ui.dp(20), by, bw, ui.dp(40)), "Cancel", "tonal") or \
                any(k.key == "esc" for k in ui.keys):
            ui.focus = None
            self.close()
        if ui.button("dlg:ok", (r.x + ui.dp(32) + bw, by, bw, ui.dp(40)), self.ok) or sub:
            ui.focus = None
            self.close()
            if self.on_ok:
                self.on_ok(self.value)


class Choice(Dialog):
    def __init__(self, title, options, selected=None, on_pick=None):
        """options: list of (value, label)."""
        self.title, self.options, self.selected, self.on_pick = title, options, selected, on_pick

    def draw(self, ui, screen):
        self.scrim(ui, screen)
        t = ui.t
        rh = ui.dp(44)
        h = ui.dp(64) + rh * len(self.options) + ui.dp(12)
        r = self.card_rect(ui, screen, h)
        ui.blocker("dlg:card", r)
        ui.card(r, t["surface"], 20)
        ui.label(self.title, r.x + ui.dp(20), r.y + ui.dp(18), 17, t["text"], True, maxw=r.w - ui.dp(40))
        lr = pygame.Rect(r.x + ui.dp(8), r.y + ui.dp(56), r.w - ui.dp(16), r.h - ui.dp(64))
        off = ui.scroll_begin("dlg:choice", lr, rh * len(self.options))
        for i, (val, lab) in enumerate(self.options):
            rr = pygame.Rect(lr.x, lr.y + i * rh - off, lr.w, rh)
            if ui.row("dlg:opt:%d" % i, rr, str(lab), trailing="radio", value=(val == self.selected)):
                self.selected = val
                self.close()
                if self.on_pick:
                    self.on_pick(val)
        ui.scroll_end("dlg:choice", rh * len(self.options))


class Menu(Dialog):
    """Context menu at a position. items: list of (label, icon, callback) or None for a divider."""

    def __init__(self, pos, items, title=None):
        self.pos, self.items, self.title = pos, [i for i in items if i is not False], title

    def draw(self, ui, screen):
        ui.blocker("menu:scrim", screen)
        if ui.clicked("menu:scrim") or (ui.pressed and ui.active == "menu:scrim") or any(k.key == "esc" for k in ui.keys):
            self.close()
            return
        t = ui.t
        rh = ui.dp(40)
        w = ui.dp(200)
        for it in self.items:
            if it:
                w = max(w, ui.text.width(it[0], ui.sp(14)) + ui.dp(64))
        w = min(w, screen.w - ui.dp(16))
        h = sum(rh if it else ui.dp(9) for it in self.items) + ui.dp(8) + (ui.dp(30) if self.title else 0)
        h = min(h, screen.h - ui.dp(16))
        x = min(max(screen.x + ui.dp(8), self.pos[0]), screen.right - w - ui.dp(8))
        y = min(max(screen.y + ui.dp(8), self.pos[1]), screen.bottom - h - ui.dp(8))
        r = pygame.Rect(x, y, w, h)
        ui.rect(r.move(0, ui.dp(3)), (0, 0, 0, 70), ui.dp(14))
        ui.blocker("menu:card", r)
        ui.card(r, t["surface2"], 14)
        yy = r.y + ui.dp(4)
        if self.title:
            ui.label(self.title, r.x + ui.dp(16), yy + ui.dp(15), 12, t["text2"], True, anchor="ml", maxw=r.w - ui.dp(24))
            yy += ui.dp(30)
        for i, it in enumerate(self.items):
            if not it:
                ui.divider(r.x + ui.dp(8), yy + ui.dp(4), r.w - ui.dp(16))
                yy += ui.dp(9)
                continue
            label, icon, cb = it
            rr = pygame.Rect(r.x + ui.dp(4), yy, r.w - ui.dp(8), rh)
            mid = "menu:%d" % i
            ui.region(mid, rr, focusable=True)
            if ui.is_pressed(mid) or ui.is_hot(mid):
                pygame.draw.rect(ui.surf, t["surface3"], rr, border_radius=ui.dp(10))
            tx = rr.x + ui.dp(12)
            if icon:
                ui.icon(icon, (tx + ui.dp(10), rr.centery), 18, t["text2"])
                tx += ui.dp(32)
            ui.label(label, tx, rr.centery, 14, t["text"], anchor="ml", maxw=rr.right - tx - ui.dp(8))
            if ui.clicked(mid):
                self.close()
                if cb:
                    cb()
            yy += rh


class Custom(Dialog):
    """Dialog whose body is drawn by a callback: fn(ui, card_rect, dialog) -> None."""

    def __init__(self, title, fn, height_dp=260, dismiss=True):
        self.title, self.fn, self.height_dp, self.dismiss = title, fn, height_dp, dismiss

    def draw(self, ui, screen):
        self.scrim(ui, screen, self.dismiss)
        r = self.card_rect(ui, screen, ui.dp(self.height_dp))
        ui.blocker("dlg:card", r)
        ui.card(r, ui.t["surface"], 20)
        ui.label(self.title, r.x + ui.dp(20), r.y + ui.dp(18), 17, ui.t["text"], True, maxw=r.w - ui.dp(40))
        body = pygame.Rect(r.x + ui.dp(16), r.y + ui.dp(50), r.w - ui.dp(32), r.h - ui.dp(60))
        self.fn(ui, body, self)


class Toasts:
    def __init__(self):
        self.items = []

    def add(self, msg, secs=2.5):
        import time
        self.items.append([msg, time.monotonic() + secs])
        self.items = self.items[-3:]

    def draw(self, ui, screen):
        now = ui.now
        self.items = [i for i in self.items if i[1] > now]
        y = screen.bottom - ui.dp(16)
        for msg, until in reversed(self.items):
            w = min(screen.w - ui.dp(40), ui.text.width(msg, ui.sp(13)) + ui.dp(32))
            lines = ui.text.wrap(msg, ui.sp(13), w - ui.dp(32))
            h = ui.dp(16) + len(lines) * (ui.text.height(ui.sp(13)) + 2)
            r = pygame.Rect(0, 0, w, h)
            r.midbottom = (screen.centerx, y)
            pygame.draw.rect(ui.surf, mix(ui.t["surface3"], ui.t["bg"], 0.1), r, border_radius=ui.dp(14))
            ui.paragraph(msg, pygame.Rect(r.x + ui.dp(16), r.y + ui.dp(8), w - ui.dp(32), h), 13, ui.t["text"])
            y = r.y - ui.dp(8)
            ui.request_tick(until)
