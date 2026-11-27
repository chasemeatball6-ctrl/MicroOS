"""Navigation bar (3 buttons or gesture handle) and edge gestures.

Gestures (Part 2 / Part 8):
  swipe up from the bottom handle       -> home
  swipe up and hold                     -> recent apps
  swipe in from the left or right edge  -> back
  pull down from the status bar         -> notification shade
"""
import pygame

from ..themes.palette import mix


def draw(shell, ui, r, transparent=False):
    t = ui.t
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
