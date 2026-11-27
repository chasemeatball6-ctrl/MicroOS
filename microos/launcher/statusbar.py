"""Status bar and heads-up notification banner."""
import time

import pygame

from ..hardware import info
from ..themes.palette import mix


def clock_text(settings, seconds=False):
    fmt = "%H:%M" if settings["clock.24h"] else "%I:%M"
    if seconds:
        fmt += ":%S"
    s = time.strftime(fmt)
    if not settings["clock.24h"]:
        s = s.lstrip("0") + time.strftime(" %p")
    return s


def draw(shell, ui, r, transparent=False):
    if r.h <= 0:
        return
    t = ui.t
    s = shell.settings
    if not transparent:
        pygame.draw.rect(ui.surf, t["bg"], r)
    fg = t["text"] if not transparent else (240, 242, 248)
    if transparent and t.mode == "light" and shell.mode == "main":
        fg = (20, 20, 28)
    sz = 12 if ui.m.compact else 13
    secs = s["statusbar.seconds"]
    ui.label(clock_text(s, secs), r.x + ui.dp(10), r.centery, sz, fg, True, anchor="ml")
    if secs:
        ui.request_tick(int(ui.now) + 1.0)
    # left: notification app glyphs
    x = r.x + ui.dp(10) + ui.text.width(clock_text(s, secs), ui.sp(sz), True) + ui.dp(8)
    shown = 0
    seen = set()
    for n in shell.notifications.items:
        if n.app in seen or shown >= 3:
            continue
        seen.add(n.app)
        a = shell.apps_info.get(n.app)
        if a:
            ui.icon(a.glyph, (x + ui.dp(7), r.centery), 13, mix(fg, t["bg"], 0.25))
            x += ui.dp(17)
            shown += 1
    # right side indicators
    xr = r.right - ui.dp(10)
    bat = shell.power.battery()
    if bat is not None:
        pct, charging = bat
        bw, bh = ui.dp(20), ui.dp(10)
        br = pygame.Rect(xr - bw, r.centery - bh // 2, bw, bh)
        pygame.draw.rect(ui.surf, fg, br, max(1, ui.dp(1)), border_radius=ui.dp(2))
        fill = br.inflate(-ui.dp(4), -ui.dp(4))
        fill.w = max(1, int(fill.w * pct / 100.0))
        pygame.draw.rect(ui.surf, t["danger"] if pct < 15 else fg, fill)
        xr = br.x - ui.dp(4)
        if s["statusbar.battery_percent"]:
            lr = ui.label("%d%%" % pct, xr, r.centery, 11, fg, anchor="mr")
            xr = lr.x - ui.dp(4)
        if charging:
            ui.icon("bolt", (xr - ui.dp(6), r.centery), 12, fg)
            xr -= ui.dp(14)
    if s["power.saver"]:
        ui.icon("leaf", (xr - ui.dp(7), r.centery), 13, fg)
        xr -= ui.dp(17)
    if s["notify.dnd"]:
        ui.icon("dnd", (xr - ui.dp(7), r.centery), 13, fg)
        xr -= ui.dp(17)
    if s["net.bluetooth"] and info.bluetooth_present():
        ui.icon("bluetooth", (xr - ui.dp(7), r.centery), 13, fg)
        xr -= ui.dp(17)
    sig = info.wifi_signal()
    if sig:
        _wifi_bars(ui, (xr - ui.dp(8), r.centery), sig[1], fg)
        xr -= ui.dp(20)
    elif info.wifi_present() and s["net.wifi"]:
        ui.icon("wifi_off", (xr - ui.dp(8), r.centery), 14, mix(fg, t["bg"], 0.5))
        xr -= ui.dp(20)
    if any(getattr(a, "camera_active", False) for a in shell.apps.values()):
        pygame.draw.circle(ui.surf, t["ok"], (xr - ui.dp(5), r.centery), ui.dp(4))
        xr -= ui.dp(14)
    if shell.frame_hooks:
        pygame.draw.circle(ui.surf, t["danger"], (xr - ui.dp(5), r.centery), ui.dp(4))
        xr -= ui.dp(14)
    # whole bar opens the shade (tap or pull down)
    if shell.mode == "main":
        ui.region("statusbar", r, drag=True)
        if ui.clicked("statusbar"):
            shell.shade.toggle()
        elif ui.dragging("statusbar") and ui.drag_axis == "y" and ui.py - ui.press_y > ui.dp(16):
            shell.shade.begin_pull()


def _wifi_bars(ui, c, q, color):
    n = 1 + int(q / 26)
    for i in range(4):
        h = ui.dp(3 + i * 2.5)
        x = c[0] - ui.dp(7) + i * ui.dp(4)
        rr = pygame.Rect(x, c[1] + ui.dp(5) - h, ui.dp(3), h)
        col = color if i < n else mix(color, (0, 0, 0), 0.6)
        pygame.draw.rect(ui.surf, col, rr, border_radius=1)


def banner(shell, ui, screen):
    nc = shell.notifications
    n = nc.banner
    if not n or shell.shade.is_open() or shell.mode not in ("main",):
        return
    if ui.now > nc.banner_until:
        nc.banner = None
        return
    t = ui.t
    w = min(screen.w - ui.dp(16), ui.dp(420))
    h = ui.dp(60)
    slide = ui.anim("banner:y", 1.0, 10)
    if slide < 0.05:
        ui.set_anim("banner:y", 0.0)
    r = pygame.Rect(0, 0, w, h)
    r.midtop = (screen.centerx, int(ui.dp(6) - (1 - slide) * h))
    ui.rect(r.move(0, ui.dp(2)), (0, 0, 0, 80), ui.dp(16))
    ui.region("banner", r)
    pygame.draw.rect(ui.surf, t["surface2"], r, border_radius=ui.dp(16))
    a = shell.apps_info.get(n.app)
    if a:
        ui.surf.blit(ui.icons.app_icon(a.id, a.glyph, ui.dp(32), shell.settings["theme.icon_shape"]),
                     (r.x + ui.dp(12), r.centery - ui.dp(16)))
    x = r.x + ui.dp(54)
    ui.label(n.title, x, r.y + ui.dp(12), 14, t["text"], True, maxw=r.right - x - ui.dp(12))
    if n.body:
        ui.label(n.body, x, r.y + ui.dp(32), 12, t["text2"], maxw=r.right - x - ui.dp(12))
    if ui.clicked("banner"):
        nc.banner = None
        if n.action:
            n.action()
    elif ui.dragging("banner") and ui.py < ui.press_y - ui.dp(10):
        nc.banner = None
    ui.request_tick(nc.banner_until)
