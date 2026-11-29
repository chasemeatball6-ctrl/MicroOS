"""MOS Calendar: month grid + day agenda (side by side in landscape),
events stored locally in SQLite."""
import calendar as cal
import datetime as dt

import pygame

from ..database import db
from ..launcher.appbase import App as BaseApp


class App(BaseApp):
    def __init__(self, shell, info):
        super().__init__(shell, info)
        today = dt.date.today()
        self.year, self.month = today.year, today.month
        self.day = today

    def draw(self, ui, rect):
        t = ui.t
        title = dt.date(self.year, self.month, 1).strftime("%B %Y")
        content, act = self.header(ui, rect, title, [("prev", "back"), ("today", "calendar"), ("next", "forward"), ("add", "plus")])
        if act == "prev":
            self._shift(-1)
        elif act == "next":
            self._shift(1)
        elif act == "today":
            d = dt.date.today()
            self.year, self.month, self.day = d.year, d.month, d
        elif act == "add":
            self._add()
        land = content.w > content.h * 1.2
        if land:
            gw = int(content.w * 0.55)
            grid = pygame.Rect(content.x + ui.dp(6), content.y, gw - ui.dp(6), content.h)
            agenda = pygame.Rect(content.x + gw + ui.dp(6), content.y, content.w - gw - ui.dp(12), content.h)
        else:
            gh = int(min(content.h * 0.55, content.w * 0.95))
            grid = pygame.Rect(content.x + ui.dp(6), content.y, content.w - ui.dp(12), gh)
            agenda = pygame.Rect(content.x + ui.dp(6), content.y + gh + ui.dp(4), content.w - ui.dp(12), content.h - gh - ui.dp(4))
        # swipe area UNDER the day cells (registered first) so tapping a day selects it; a
        # horizontal swipe that starts anywhere on the grid (also on a day) changes the month
        ui.region("cal:swipe", grid, drag=True)
        self._grid(ui, grid)
        self._agenda(ui, agenda)
        if ui.released and ui.moved and ui.drag_axis == "x" and grid.collidepoint(ui.press_x, ui.press_y) \
                and abs(ui.px - ui.press_x) > ui.dp(40):
            self._shift(-1 if ui.px > ui.press_x else 1)

    def _shift(self, d):
        m = self.month + d
        y = self.year + (m - 1) // 12
        self.month = (m - 1) % 12 + 1
        self.year = y

    def _grid(self, ui, r):
        t = ui.t
        weeks = cal.monthcalendar(self.year, self.month)
        cw = r.w / 7.0
        ch = r.h / float(len(weeks) + 1)
        for i, d in enumerate(["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]):
            ui.label(d[0] if cw < ui.dp(40) else d, int(r.x + cw * (i + 0.5)), int(r.y + ch / 2), 11, t["text3"], anchor="c")
        start = "%04d-%02d-01" % (self.year, self.month)
        end = "%04d-%02d-31" % (self.year, self.month)
        has = {e["day"] for e in db.q("SELECT day FROM events WHERE day BETWEEN ? AND ?", (start, end))}
        today = dt.date.today()
        for wi, wk in enumerate(weeks):
            for di, day in enumerate(wk):
                if not day:
                    continue
                c = pygame.Rect(int(r.x + di * cw), int(r.y + (wi + 1) * ch), int(cw), int(ch))
                date = dt.date(self.year, self.month, day)
                rid = "cal:d:%d" % day
                ui.region(rid, c, focusable=True)
                rad = int(min(cw, ch) * 0.42)
                if date == self.day:
                    pygame.draw.circle(ui.surf, t["accent"], c.center, rad)
                elif date == today:
                    pygame.draw.circle(ui.surf, t["accent"], c.center, rad, max(1, ui.dp(2)))
                ui.label(str(day), c.centerx, c.centery, 13, (255, 255, 255) if date == self.day else t["text"], anchor="c")
                if date.isoformat() in has:
                    pygame.draw.circle(ui.surf, t["accent2"], (c.centerx, c.centery + rad - ui.dp(2)), ui.dp(2))
                if ui.clicked(rid):
                    self.day = date
                elif ui.long_pressed(rid):
                    self.day = date
                    self._add()

    def _agenda(self, ui, r):
        t = ui.t
        ui.label(self.day.strftime("%A %d %B"), r.x + ui.dp(6), r.y + ui.dp(6), 13, t["text2"], True)
        evs = db.q("SELECT * FROM events WHERE day=? ORDER BY time", (self.day.isoformat(),))
        lr = pygame.Rect(r.x, r.y + ui.dp(28), r.w, r.h - ui.dp(28))
        if not evs:
            ui.label("No events · long-press a day or tap + to add", lr.centerx, lr.y + ui.dp(20), 11, t["text3"], anchor="c",
                     maxw=lr.w)
            return
        rh = ui.dp(50)
        off = ui.scroll_begin("cal:ag", lr, len(evs) * rh)
        for i, e in enumerate(evs):
            rr = pygame.Rect(lr.x, lr.y + i * rh - off, lr.w, rh - ui.dp(4))
            if ui.row("cal:e:%d" % e["id"], rr, e["title"], e["time"] or "All day", "calendar", trailing=None):
                eid = e["id"]
                self.shell.menu((ui.px, ui.py), [("Rename", "edit", lambda: self.shell.prompt("Title", e["title"],
                                                  lambda v: db.x("UPDATE events SET title=? WHERE id=?", (v, eid)))),
                                                 ("Delete", "trash", lambda: db.x("DELETE FROM events WHERE id=?", (eid,)))], e["title"])
        ui.scroll_end("cal:ag", len(evs) * rh)

    def _add(self):
        day = self.day.isoformat()

        def save_title(title):
            if not title.strip():
                return
            self.shell.prompt("Time (HH:MM, empty = all day)", "", lambda tm: db.x(
                "INSERT INTO events(day, time, title) VALUES(?,?,?)", (day, tm.strip()[:5], title.strip())))
        self.shell.prompt("New event on %s" % self.day.strftime("%d %b"), "", save_title, placeholder="Title")
