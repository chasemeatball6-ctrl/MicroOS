"""Navigation bar (3 buttons or gesture handle) and edge gestures.

Gestures (Part 2 / Part 8):
  swipe up from the bottom handle       -> home
  swipe up and hold                     -> recent apps
  swipe in from the left or right edge  -> back
  pull down from the status bar         -> notification shade
"""
import pygame

from ..themes.palette import mix


def taskbar(shell, ui, r, transparent=False):
    """Tablet taskbar: navigation keys at the left, pinned + running apps in the centre."""
    t = ui.t
    ui.rect(r, (*mix(t["bg"], t["surface"], 0.6), 235 if transparent else 255))
    pygame.draw.line(ui.surf, t["divider"], (r.x, r.y), (r.right, r.y))
    fg = t["text"]
    s = r.h / ui.m.scale * 0.8
    x = r.x + ui.dp(30)
    for bid, icon, fn in (("back", "back", shell.back), ("home", "home", shell.go_home), ("recents", "recents", shell.toggle_recents)):
        if ui.icon_button("tb:" + bid, (x, r.centery), icon, min(40, s), fg):
            fn()
        x += ui.dp(46)
    dock = [a for a in shell.home.layout["dock"] if a in shell.apps_info]
    running = [a for a in shell.recent if a in shell.apps and a not in dock][:6]
    items = ["__drawer__"] + dock + (["|"] if running else []) + running
    isz = int(min(ui.dp(38), r.h * 0.72))
    step = isz + ui.dp(14)
    width = sum(ui.dp(14) if i == "|" else step for i in items)
    x = r.centerx - width // 2
    shape = shell.settings["theme.icon_shape"]
    for aid in items:
        if aid == "|":
            pygame.draw.line(ui.surf, t["divider"], (x + ui.dp(7), r.y + ui.dp(12)), (x + ui.dp(7), r.bottom - ui.dp(12)), 2)
            x += ui.dp(14)
            continue
        ir = pygame.Rect(x + ui.dp(7), r.centery - isz // 2, isz, isz)
        rid = "tb:a:" + aid
        ui.region(rid, ir.inflate(ui.dp(8), ui.dp(8)), focusable=True)
        if ui.is_hot(rid) or ui.is_pressed(rid):
            pygame.draw.rect(ui.surf, t["surface3"], ir.inflate(ui.dp(8), ui.dp(8)), border_radius=ui.dp(12))
        if aid == "__drawer__":
            pygame.draw.rect(ui.surf, t["surface3"], ir, border_radius=int(isz * 0.3))
            ui.icon("apps", ir.center, isz / ui.m.scale * 0.5, fg)
            if ui.clicked(rid):
                shell.go_home()
                shell.home.open_drawer()
        else:
            a = shell.apps_info[aid]
            ui.surf.blit(ui.icons.app_icon(a.id, a.glyph, isz, shape), ir)
            if aid in shell.apps:
                w = ui.dp(14) if aid == shell.fg else ui.dp(5)
                pygame.draw.rect(ui.surf, t["accent"] if aid == shell.fg else t["text2"],
                                 (ir.centerx - w // 2, r.bottom - ui.dp(6), w, ui.dp(3)), border_radius=2)
            if ui.clicked(rid):
                if shell.fg == aid:
                    shell.go_home()
                else:
                    shell.launch(aid)
            elif ui.long_pressed(rid):
                items_ = [("Open", "chevron", lambda a=aid: shell.launch(a))]
                if aid in shell.apps:
                    items_.append(("Close app", "close", lambda a=aid: shell.close_app(a)))
                if aid in dock:
                    items_.append(("Unpin from taskbar", "pin", lambda a=aid: shell.home._dock_remove(a)))
                else:
                    items_.append(("Pin to taskbar", "pin", lambda a=aid: shell.home._add_dock(a)))
                shell.menu((ui.px, r.y - ui.dp(150)), items_, a.name)
        x += step


def draw(shell, ui, r, transparent=False):
    t = ui.t
    if ui.m.tablet:
        return taskbar(shell, ui, r, transparent)
    if not transparent:
        pygame.draw.rect(ui.surf, mix(t["bg"], t["surface"], 0.5), r)
    fg = t["text"] if not (transparent and t.mode != "light") else (235, 238, 245)
    if shell.settings["nav.mode"] == "gestures":
        hw = ui.dp(110 if not ui.m.compact else 80)
        hr = pygame.Rect(0, 0, hw, ui.dp(4))
        hr.center = r.center
        pygame.draw.rect(ui.surf, mix(fg, t["bg"], 0.2), hr, border_radius=hr.h)
        return
    n = 3
    w = min(r.w, ui.dp(360))
    x0 = r.centerx - w // 2
    slot = w // n
    s = r.h * 0.9 / ui.m.scale
    if ui.icon_button("nav:back", (x0 + slot // 2, r.centery), "back", min(44, s), fg):
        shell.back()
    if ui.icon_button("nav:home", (x0 + slot + slot // 2, r.centery), "home", min(44, s), fg):
        shell.go_home()
    if ui.long_pressed("nav:home"):
        shell.go_home()
        shell.home.open_drawer()
    if ui.icon_button("nav:recents", (x0 + 2 * slot + slot // 2, r.centery), "recents", min(44, s), fg):
        shell.toggle_recents()


def edge_gestures(shell, ui, screen, sb, nav):
    if shell.dialogs or shell.shade.is_open():
        return
    s = shell.settings
    gest = s["nav.mode"] == "gestures"
    app = shell.current_app()
    full = app is not None and app.fullscreen
    # bottom handle (gesture mode) or hidden bars in fullscreen apps
    if gest or full:
        h = max(nav, ui.dp(14))
        br = pygame.Rect(screen.w // 6, screen.h - h, screen.w * 2 // 3, h)
        ui.region("edge:bottom", br, drag=True)
        if ui.active == "edge:bottom":
            dy = ui.press_y - ui.py
            if ui.down and ui.moved:
                frac = max(0.0, min(1.0, dy / float(ui.dp(140))))
                ui.rect(pygame.Rect(0, int(screen.h - dy), screen.w, int(dy) + 1), (0, 0, 0, int(90 * frac)))
                if dy > ui.dp(90) and abs(ui.vy) < 80 and ui.now - ui.samples[-1][0] > 0.25:
                    ui.state["edge:recents"] = True
                ui.request_anim()
            if ui.released:
                if ui.state.pop("edge:recents", False):
                    shell.toggle_recents()
                elif dy > ui.dp(40) or ui.vy < -600:
                    shell.go_home()
                elif not ui.moved and gest:
                    shell.go_home()
    if full:
        tr = pygame.Rect(screen.w // 6, 0, screen.w * 2 // 3, ui.dp(12))
        ui.region("edge:top", tr, drag=True)
        if ui.active == "edge:top" and ui.down and ui.py - ui.press_y > ui.dp(30):
            shell.shade.begin_pull()
    if not (gest or s["nav.edge_gestures"]):
        return
    ew = ui.dp(10)
    for side in ("left", "right"):
        rr = pygame.Rect(0 if side == "left" else screen.w - ew, sb + ui.dp(20), ew, screen.h - sb - nav - ui.dp(40))
        rid = "edge:" + side
        ui.region(rid, rr, drag=True)
        if ui.active == rid:
            dx = (ui.px - ui.press_x) * (1 if side == "left" else -1)
            if ui.down and dx > 0:
                frac = min(1.0, dx / float(ui.dp(70)))
                cx = int(ui.dp(4) + frac * ui.dp(26))
                cx = cx if side == "left" else screen.w - cx
                pygame.draw.circle(ui.surf, ui.t["surface3"], (cx, ui.py), ui.dp(18))
                ui.icon("back" if side == "left" else "forward" if False else "back", (cx, ui.py), 18,
                        ui.t["accent"] if frac >= 1 else ui.t["text"])
                ui.request_anim()
            if ui.released and dx > ui.dp(60):
                shell.back()
