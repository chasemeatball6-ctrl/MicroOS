"""MOS Clock: alarms, timer, stopwatch, world clock.

Alarms and timers are checked by the shell every second while MicroOS runs
(the Pi has no RTC wake-up, so alarms only ring while the device is on).
"""
import time
from datetime import datetime, timezone

import pygame

from ..core import util
from ..database import db
from ..launcher.appbase import App as BaseApp
from ..launcher.dialogs import Prompt, Alert
from ..notifications.center import HIGH

try:
    from zoneinfo import ZoneInfo
except ImportError:  # pragma: no cover
    ZoneInfo = None

WORLD = ["Europe/London", "America/New_York", "America/Los_Angeles", "Asia/Tokyo", "Australia/Sydney", "Asia/Kolkata"]


class State:
    """Timer/stopwatch state lives at module level so it survives the app being closed."""
    timer_end = None
    timer_total = 0
    timer_paused_left = None
    sw_start = None
    sw_acc = 0.0
    laps = []
    fired = set()


def tick(shell):
    """Called from the shell's periodic loop: ring alarms and timers."""
    now = time.time()
    if State.timer_end and now >= State.timer_end:
        State.timer_end = None
        shell.notifications.post("clock", "Timer finished", util.human_time(State.timer_total), HIGH)
        shell.sound.alarm()
        shell.power.screen_on_()
    hm = time.strftime("%H:%M")
    wd = str(time.localtime().tm_wday)
    try:
        alarms = db.q("SELECT * FROM alarms WHERE enabled=1 AND hhmm=?", (hm,))
    except Exception:
        alarms = []
    for a in alarms:
        key = (a["id"], time.strftime("%Y%m%d%H%M"))
        if key in State.fired:
            continue
        if a["days"] and wd not in a["days"].split(","):
            continue
        State.fired.add(key)
        if not a["days"]:
            db.x("UPDATE alarms SET enabled=0 WHERE id=?", (a["id"],))
        shell.notifications.post("clock", "Alarm %s" % a["hhmm"], a["label"] or "Alarm", HIGH)
        shell.sound.alarm()
        shell.power.screen_on_()


class App(BaseApp):
    TABS = [("alarm", "Alarm", "bell"), ("world", "World", "globe_s"), ("timer", "Timer", "timer"), ("stopwatch", "Stopwatch", "clock")]

    def __init__(self, shell, info):
        super().__init__(shell, info)
        self.tab = "alarm"
        self.timer_input = ""

    def draw(self, ui, rect):
        t = ui.t
        content, _ = self.header(ui, rect, "Clock")
        tabs_h = ui.dp(52)
        body = pygame.Rect(content.x, content.y, content.w, content.h - tabs_h)
        tabs = pygame.Rect(content.x, content.bottom - tabs_h, content.w, tabs_h)
        getattr(self, "t_" + self.tab)(ui, body)
        pygame.draw.rect(ui.surf, t["surface"], tabs)
        w = tabs.w / float(len(self.TABS))
        for i, (tid, label, icon) in enumerate(self.TABS):
            r = pygame.Rect(int(tabs.x + i * w), tabs.y, int(w), tabs.h)
            rid = "clock:tab:" + tid
            ui.region(rid, r, focusable=True)
            col = t["accent"] if self.tab == tid else t["text2"]
            ui.icon(icon, (r.centerx, r.y + ui.dp(18)), 18, col)
            ui.label(label, r.centerx, r.y + ui.dp(32), 10, col, self.tab == tid, anchor="mt")
            if ui.clicked(rid):
                self.tab = tid

    def t_alarm(self, ui, body):
        t = ui.t
        alarms = db.q("SELECT * FROM alarms ORDER BY hhmm")
        rh = ui.dp(64)
        off = ui.scroll_begin("clock:alarms", body, len(alarms) * rh + ui.dp(70))
        days = "MTWTFSS"
        for i, a in enumerate(alarms):
            r = pygame.Rect(body.x + ui.dp(8), body.y + i * rh - off + ui.dp(4), body.w - ui.dp(16), rh - ui.dp(6))
            rid = "clock:al:%d" % a["id"]
            ui.region(rid, r, focusable=True)
            pygame.draw.rect(ui.surf, t["surface"], r, border_radius=ui.dp(14))
            col = t["text"] if a["enabled"] else t["text3"]
            ui.label(a["hhmm"], r.x + ui.dp(14), r.centery - ui.dp(2), 24, col, True, anchor="ml")
            sel = set(a["days"].split(",")) if a["days"] else set()
            sub = (a["label"] or "Alarm") + " · " + ("".join(d if str(k) in sel else "·" for k, d in enumerate(days)) if sel else "Once")
            ui.label(sub, r.x + ui.dp(100), r.centery, 11, t["text2"], anchor="ml", maxw=r.w - ui.dp(170))
            nv = ui.toggle("clock:alt:%d" % a["id"], (r.right - ui.dp(54), r.centery - ui.dp(12), ui.dp(40), ui.dp(24)), bool(a["enabled"]))
            if nv != bool(a["enabled"]):
                db.x("UPDATE alarms SET enabled=? WHERE id=?", (int(nv), a["id"]))
            if ui.long_pressed(rid) or ui.clicked(rid):
                aid = a["id"]
                self.shell.menu((ui.px, ui.py), [
                    ("Change time", "clock", lambda aid=aid: self._edit_time(aid)),
                    ("Label", "edit", lambda aid=aid, a=a: self.shell.prompt("Label", a["label"] or "",
                                                                     lambda v: db.x("UPDATE alarms SET label=? WHERE id=?", (v, aid)))),
                    ("Repeat on weekdays", "repeat", lambda aid=aid: db.x("UPDATE alarms SET days='0,1,2,3,4' WHERE id=?", (aid,))),
                    ("Repeat every day", "repeat", lambda aid=aid: db.x("UPDATE alarms SET days='0,1,2,3,4,5,6' WHERE id=?", (aid,))),
                    ("Ring once", "bell", lambda aid=aid: db.x("UPDATE alarms SET days='' WHERE id=?", (aid,))),
                    ("Delete", "trash", lambda aid=aid: db.x("DELETE FROM alarms WHERE id=?", (aid,)))], a["hhmm"])
        y = body.y + len(alarms) * rh - off + ui.dp(10)
        if ui.button("clock:addalarm", (body.centerx - ui.dp(80), y, ui.dp(160), ui.dp(40)), "Add alarm", icon="plus"):
            self._edit_time(None)
        ui.scroll_end("clock:alarms", len(alarms) * rh + ui.dp(70))
        if not alarms:
            ui.label("Alarms ring while MicroOS is running.", body.centerx, y + ui.dp(60), 11, t["text3"], anchor="c")

    def _edit_time(self, aid):
        def save(v):
            v = v.strip().replace(".", ":")
            try:
                h, m = (int(x) for x in v.split(":"))
                assert 0 <= h < 24 and 0 <= m < 60
            except (ValueError, AssertionError):
                self.toast("Use HH:MM, e.g. 07:30")
                return
            hm = "%02d:%02d" % (h, m)
            if aid is None:
                db.x("INSERT INTO alarms(hhmm, label) VALUES(?, '')", (hm,))
            else:
                db.x("UPDATE alarms SET hhmm=?, enabled=1 WHERE id=?", (hm, aid))
        self.shell.prompt("Alarm time (24h)", time.strftime("%H:%M"), save, placeholder="HH:MM")

    def t_world(self, ui, body):
        t = ui.t
        rh = ui.dp(58)
        utc = datetime.now(timezone.utc)
        off = ui.scroll_begin("clock:world", body, rh * (len(WORLD) + 1))
        local = time.strftime("%H:%M")
        r = pygame.Rect(body.x + ui.dp(8), body.y - off, body.w - ui.dp(16), rh)
        ui.label("Local", r.x + ui.dp(10), r.centery, 14, t["text"], True, anchor="ml")
        ui.label(local, r.right - ui.dp(10), r.centery, 22, t["accent"], True, anchor="mr")
        for i, z in enumerate(WORLD):
            r = pygame.Rect(body.x + ui.dp(8), body.y + (i + 1) * rh - off, body.w - ui.dp(16), rh)
            try:
                lt = utc.astimezone(ZoneInfo(z)) if ZoneInfo else utc
                s = lt.strftime("%H:%M")
                d = lt.strftime("%a")
            except Exception:
                s, d = "--:--", ""
            ui.divider(r.x, r.y, r.w)
            ui.label(z.split("/")[-1].replace("_", " "), r.x + ui.dp(10), r.centery - ui.dp(1), 14, t["text"], anchor="bl")
            ui.label(d, r.x + ui.dp(10), r.centery + ui.dp(1), 11, t["text2"], anchor="tl")
            ui.label(s, r.right - ui.dp(10), r.centery, 22, t["text"], anchor="mr")
        ui.scroll_end("clock:world", rh * (len(WORLD) + 1))
        ui.request_tick(ui.now + 30)

    def t_timer(self, ui, body):
        t = ui.t
        now = time.time()
        running = State.timer_end is not None
        left = (State.timer_end - now) if running else (State.timer_paused_left or 0)
        cy = body.y + body.h * 0.35
        rad = int(min(body.w, body.h) * 0.28)
        pygame.draw.circle(ui.surf, t["surface2"], (body.centerx, int(cy)), rad, max(3, ui.dp(6)))
        if State.timer_total and (running or State.timer_paused_left):
            import math
            frac = max(0.0, left / float(State.timer_total))
            rr = pygame.Rect(0, 0, 2 * rad, 2 * rad)
            rr.center = (body.centerx, int(cy))
            pygame.draw.arc(ui.surf, t["accent"], rr, math.pi / 2, math.pi / 2 + 2 * math.pi * frac, max(3, ui.dp(6)))
        if running or State.timer_paused_left:
            txt = "%02d:%02d" % (int(left) // 60, int(left) % 60)
            if left >= 3600:
                txt = "%d:%02d:%02d" % (int(left) // 3600, int(left) % 3600 // 60, int(left) % 60)
        else:
            digits = self.timer_input.rjust(6, "0")[-6:]
            txt = "%s:%s:%s" % (digits[0:2], digits[2:4], digits[4:6])
        ui.label(txt, body.centerx, int(cy), 28, t["text"], True, anchor="c")
        if running:
            ui.request_tick(ui.now + 0.25)
            y = body.y + body.h * 0.72
            if ui.button("clock:tpause", (body.centerx - ui.dp(130), y, ui.dp(120), ui.dp(42)), "Pause", "tonal"):
                State.timer_paused_left = left
                State.timer_end = None
            if ui.button("clock:tcancel", (body.centerx + ui.dp(10), y, ui.dp(120), ui.dp(42)), "Cancel", "outline"):
                State.timer_end = None
                State.timer_paused_left = None
            return
        if State.timer_paused_left:
            y = body.y + body.h * 0.72
            if ui.button("clock:tres", (body.centerx - ui.dp(130), y, ui.dp(120), ui.dp(42)), "Resume"):
                State.timer_end = now + State.timer_paused_left
                State.timer_paused_left = None
            if ui.button("clock:tcancel2", (body.centerx + ui.dp(10), y, ui.dp(120), ui.dp(42)), "Cancel", "outline"):
                State.timer_paused_left = None
            return
        # keypad
        pad = pygame.Rect(body.centerx - ui.dp(120), int(cy + rad + ui.dp(10)), ui.dp(240), body.bottom - int(cy + rad + ui.dp(14)))
        keys = ["1", "2", "3", "4", "5", "6", "7", "8", "9", "⌫", "0", "▶"]
        kw, kh = pad.w / 3.0, pad.h / 4.0
        for i, k in enumerate(keys):
            kr = pygame.Rect(int(pad.x + (i % 3) * kw) + 2, int(pad.y + (i // 3) * kh) + 2, int(kw) - 4, int(kh) - 4)
            if ui.button("clock:tk:%d" % i, kr, k, "filled" if k == "▶" else "outline"):
                if k == "⌫":
                    self.timer_input = self.timer_input[:-1]
                elif k == "▶":
                    d = self.timer_input.rjust(6, "0")[-6:]
                    secs = int(d[0:2]) * 3600 + int(d[2:4]) * 60 + int(d[4:6])
                    if secs:
                        State.timer_total = secs
                        State.timer_end = now + secs
                        self.timer_input = ""
                elif len(self.timer_input) < 6:
                    self.timer_input += k
        for k in ui.keys:
            if k.char and k.char.isdigit() and len(self.timer_input) < 6:
                self.timer_input += k.char

    def t_stopwatch(self, ui, body):
        t = ui.t
        el = State.sw_acc + ((time.monotonic() - State.sw_start) if State.sw_start else 0)
        txt = "%02d:%02d.%02d" % (int(el) // 60, int(el) % 60, int(el * 100) % 100)
        cy = body.y + ui.dp(60)
        ui.label(txt, body.centerx, cy, 36, t["text"], True, anchor="c")
        if State.sw_start:
            ui.request_tick(ui.now + 0.05)
        y = cy + ui.dp(40)
        running = State.sw_start is not None
        if ui.button("clock:sw1", (body.centerx - ui.dp(130), y, ui.dp(120), ui.dp(42)), "Stop" if running else "Start",
                     "danger" if running else "filled"):
            if running:
                State.sw_acc = el
                State.sw_start = None
            else:
                State.sw_start = time.monotonic()
        if ui.button("clock:sw2", (body.centerx + ui.dp(10), y, ui.dp(120), ui.dp(42)), "Lap" if running else "Reset", "tonal"):
            if running:
                State.laps.insert(0, el)
            else:
                State.sw_acc = 0.0
                State.laps = []
        lr = pygame.Rect(body.x + ui.dp(16), y + ui.dp(54), body.w - ui.dp(32), body.bottom - y - ui.dp(58))
        rh = ui.dp(30)
        off = ui.scroll_begin("clock:laps", lr, len(State.laps) * rh)
        for i, lp in enumerate(State.laps):
            yy = lr.y + i * rh - off
            ui.label("Lap %d" % (len(State.laps) - i), lr.x, yy + rh // 2, 13, t["text2"], anchor="ml")
            ui.label("%02d:%02d.%02d" % (int(lp) // 60, int(lp) % 60, int(lp * 100) % 100), lr.right, yy + rh // 2, 13, t["text"],
                     anchor="mr")
        ui.scroll_end("clock:laps", len(State.laps) * rh)
