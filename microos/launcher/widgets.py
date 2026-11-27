"""Home screen widgets: clock, calendar, weather, storage, Wi-Fi, camera
shortcut, recent apps, search bar, system stats.  Widgets read cheap local
state only - nothing here polls the network."""
import calendar as cal
import json
import os
import time

import pygame

from ..core import paths, util
from ..hardware import info
from ..storage import storage
from ..themes.palette import mix
from .statusbar import clock_text

KINDS = {
    "clock": ("Clock", [(4, 2), (2, 2), (4, 1)]),
    "calendar": ("Calendar", [(2, 2), (4, 2)]),
    "weather": ("Weather", [(2, 1), (4, 1), (2, 2)]),
    "storage": ("Storage", [(2, 1), (4, 1)]),
    "wifi": ("Wi-Fi", [(2, 1), (4, 1)]),
    "camera": ("Camera shortcut", [(1, 1), (2, 1)]),
    "recents": ("Recent apps", [(4, 1)]),
    "search": ("Search bar", [(4, 1)]),
    "system": ("System stats", [(2, 1), (4, 1)]),
}

_cache = {"t": 0}


def _card(ui, r, alpha=150):
    t = ui.t
    base = t["surface"] if t.mode != "contrast" else (0, 0, 0)
    ui.rect(r, base + (alpha,), ui.dp(18))


def draw(shell, ui, kind, r, wid):
    t = ui.t
    fg = t["text"]
    fn = globals().get("_w_" + kind)
    if fn:
        fn(shell, ui, r, wid, fg)


def _w_clock(shell, ui, r, wid, fg):
    txt = clock_text(shell.settings)
    big = r.h > ui.dp(110) and r.w > ui.dp(200)
    size = 44 if big else (30 if r.h > ui.dp(64) else 22)
    show_date = r.w > ui.dp(150)
    th = ui.text.height(ui.sp(size), True)
    dh = ui.text.height(ui.sp(12)) if show_date else 0
    y = r.centery - (th + dh) // 2
    ui.label(txt, r.centerx, y, size, (255, 255, 255), True, anchor="mt")
    if show_date:
        ui.label(time.strftime("%A, %d %B"), r.centerx, y + th - ui.dp(2), 12, (230, 232, 240), anchor="mt",
                 maxw=r.w - ui.dp(12))
    _shadow_free_tap(shell, ui, wid, r, "clock")


def _w_calendar(shell, ui, r, wid, fg):
    _card(ui, r)
    t = ui.t
    now = time.localtime()
    ui.label(time.strftime("%B"), r.x + ui.dp(10), r.y + ui.dp(8), 12, t["accent"], True)
    weeks = cal.monthcalendar(now.tm_year, now.tm_mon)
    gx, gy = r.x + ui.dp(6), r.y + ui.dp(26)
    cw = (r.w - ui.dp(12)) / 7.0
    ch = (r.h - ui.dp(32)) / float(len(weeks) + 1)
    for i, d in enumerate("MTWTFSS"):
        ui.label(d, int(gx + cw * i + cw / 2), int(gy + ch / 2), 9, t["text3"], anchor="c")
    for wi, wk in enumerate(weeks):
        for di, day in enumerate(wk):
            if not day:
                continue
            cx, cy = int(gx + cw * di + cw / 2), int(gy + ch * (wi + 1) + ch / 2)
            if day == now.tm_mday:
                pygame.draw.circle(ui.surf, t["accent"], (cx, cy), int(min(cw, ch) / 2))
            ui.label(str(day), cx, cy, 9, (255, 255, 255) if day == now.tm_mday else t["text"], anchor="c")
    _shadow_free_tap(shell, ui, wid, r, "calendar")


def _weather_cache():
    if time.time() - _cache["t"] > 60:
        _cache["t"] = time.time()
        try:
            with open(os.path.join(paths.CACHE_DIR, "weather.json")) as f:
                _cache["w"] = json.load(f)
        except (OSError, ValueError):
            _cache["w"] = None
    return _cache.get("w")


def _w_weather(shell, ui, r, wid, fg):
    _card(ui, r)
    t = ui.t
    w = _weather_cache()
    ui.icon("weather", (r.x + ui.dp(26), r.centery), 30, t["accent"])
    x = r.x + ui.dp(50)
    if not w:
        ui.label("Weather", x, r.centery - ui.dp(2), 13, t["text"], True, anchor="bl", maxw=r.right - x - 6)
        ui.label("Tap to set location", x, r.centery + ui.dp(2), 11, t["text2"], anchor="tl", maxw=r.right - x - 6)
    else:
        cur = w.get("current", {})
        unit = "°F" if shell.settings["weather.units"] == "imperial" else "°C"
        ui.label("%s%s" % (round(cur.get("temperature", 0)), unit), x, r.centery - ui.dp(2), 20, t["text"], True, anchor="bl")
        ui.label("%s · %s" % (w.get("city", ""), w.get("desc", "")), x, r.centery + ui.dp(2), 11, t["text2"], anchor="tl",
                 maxw=r.right - x - 6)
    _shadow_free_tap(shell, ui, wid, r, "weather")


def _stats():
    if time.time() - _cache.get("st", 0) > 10:
        _cache["st"] = time.time()
        _cache["disk"] = storage.usage("/")
        _cache["mem"] = info.meminfo()
        _cache["temp"] = info.cpu_temp()
    return _cache["disk"], _cache["mem"], _cache["temp"]


def _w_storage(shell, ui, r, wid, fg):
    _card(ui, r)
    t = ui.t
    d, _, _ = _stats()
    frac = d["used"] / float(d["total"]) if d["total"] else 0
    ui.icon("sdcard", (r.x + ui.dp(22), r.centery), 22, t["accent"])
    x = r.x + ui.dp(42)
    ui.label("%s free" % util.human_size(d["free"]), x, r.y + ui.dp(10), 13, t["text"], True, maxw=r.right - x - 8)
    ui.progress(pygame.Rect(x, r.bottom - ui.dp(16), r.right - x - ui.dp(12), ui.dp(5)), frac,
                t["danger"] if frac > 0.9 else t["accent"])
    _shadow_free_tap(shell, ui, wid, r, "storage")


def _w_system(shell, ui, r, wid, fg):
    _card(ui, r)
    t = ui.t
    _, m, temp = _stats()
    x = r.x + ui.dp(12)
    used = m["used"] / float(m["total"]) if m["total"] else 0
    ui.label("RAM %d%%" % (used * 100), x, r.y + ui.dp(8), 12, t["text"], True)
    ui.label(("%.0f°C" % temp) if temp is not None else "--", r.right - ui.dp(12), r.y + ui.dp(8), 12, t["text2"], anchor="tr")
    ui.progress(pygame.Rect(x, r.bottom - ui.dp(16), r.w - ui.dp(24), ui.dp(5)), used)
    _shadow_free_tap(shell, ui, wid, r, "sysmon")


def _w_wifi(shell, ui, r, wid, fg):
    _card(ui, r)
    t = ui.t
    sig = info.wifi_signal()
    ui.icon("wifi" if sig else "wifi_off", (r.x + ui.dp(22), r.centery), 22, t["accent"] if sig else t["text3"])
    x = r.x + ui.dp(42)
    ui.label("Wi-Fi", x, r.centery - ui.dp(1), 13, t["text"], True, anchor="bl")
    ui.label(("Connected · %d%%" % sig[1]) if sig else "Not connected", x, r.centery + ui.dp(1), 11, t["text2"], anchor="tl",
             maxw=r.right - x - 6)
    _shadow_free_tap(shell, ui, wid, r, "wifi")


def _w_camera(shell, ui, r, wid, fg):
    _card(ui, r)
    t = ui.t
    pygame.draw.circle(ui.surf, t["accent"], (r.centerx if r.w < ui.dp(120) else r.x + ui.dp(30), r.centery), ui.dp(20))
    ui.icon("camera", (r.centerx if r.w < ui.dp(120) else r.x + ui.dp(30), r.centery), 22, (255, 255, 255))
    if r.w >= ui.dp(120):
        ui.label("Camera", r.x + ui.dp(58), r.centery, 14, t["text"], True, anchor="ml")
    _shadow_free_tap(shell, ui, wid, r, "camera")


def _w_recents(shell, ui, r, wid, fg):
    _card(ui, r)
    t = ui.t
    ids = [a for a in shell.recent if a in shell.apps_info][:6] or ["camera", "files", "settings", "notes"]
    n = max(1, min(len(ids), int(r.w // ui.dp(56))))
    w = r.w / float(n)
    sz = min(ui.dp(36), int(r.h * 0.6))
    for i, aid in enumerate(ids[:n]):
        a = shell.apps_info[aid]
        cx = int(r.x + w * i + w / 2)
        ir = pygame.Rect(0, 0, sz, sz)
        ir.center = (cx, r.centery)
        rid = "%s:r:%s" % (wid, aid)
        ui.region(rid, ir.inflate(ui.dp(8), ui.dp(8)), focusable=True)
        ui.surf.blit(ui.icons.app_icon(a.id, a.glyph, sz, shell.settings["theme.icon_shape"]), ir)
        if ui.clicked(rid):
            shell.launch(aid)


def _w_search(shell, ui, r, wid, fg):
    t = ui.t
    rr = pygame.Rect(r.x + ui.dp(4), r.centery - ui.dp(20), r.w - ui.dp(8), ui.dp(40))
    ui.rect(rr, t["surface"] + (215,), rr.h // 2)
    ui.icon("search", (rr.x + ui.dp(22), rr.centery), 18, t["text2"])
    ui.label("Search apps, settings, files", rr.x + ui.dp(42), rr.centery, 13, t["text2"], anchor="ml", maxw=rr.w - ui.dp(50))
    ui.region(wid + ":tap", rr, focusable=True)
    if ui.clicked(wid + ":tap"):
        shell.home.open_drawer(search=True)


def _shadow_free_tap(shell, ui, wid, r, app):
    rid = wid + ":tap"
    ui.region(rid, r, focusable=True)
    if ui.is_pressed(rid):
        ui.rect(r, (255, 255, 255, 30), ui.dp(18))
    if ui.clicked(rid):
        shell.launch(app)
