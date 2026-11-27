"""Recent apps / app switcher.  Cards scroll horizontally in landscape and
vertically in portrait; swipe a card away (or tap X) to close the app."""
import pygame

from ..themes.palette import mix


class Recents:
    def __init__(self, shell):
        self.shell = shell
        self.open = False

    def draw(self, ui, rect):
        sh = self.shell
        t = ui.t
        ui.rect(rect, (*t["bg"], 235))
        ui.blocker("recents:bg", rect)
        ids = [a for a in sh.recent if a in sh.apps]
        if ui.clicked("recents:bg"):
            self.open = False
            return
        if not ids:
            ui.empty(rect, "recents", "No recent apps")
            return
        horizontal = ui.m.landscape
        pad = ui.dp(12)
        if horizontal:
            cw = int(min(rect.w * 0.42, ui.dp(260)))
            chh = rect.h - ui.dp(90)
            step = cw + pad
            area = pygame.Rect(rect.x, rect.y + ui.dp(10), rect.w, chh + ui.dp(36))
            total = len(ids) * step + pad
            off = ui.scroll_begin("recents:list", area, total, axis="x")
        else:
            cw = rect.w - ui.dp(48)
            chh = int(min(rect.h * 0.42, ui.dp(240)))
            step = chh + ui.dp(44)
            area = pygame.Rect(rect.x, rect.y + ui.dp(8), rect.w, rect.h - ui.dp(70))
            total = len(ids) * step + pad
            off = ui.scroll_begin("recents:list", area, total)
        for i, aid in enumerate(ids):
            a = sh.apps_info[aid]
            if horizontal:
                card = pygame.Rect(area.x + pad + i * step - off, area.y + ui.dp(30), cw, chh)
            else:
                card = pygame.Rect(area.x + ui.dp(24), area.y + ui.dp(34) + i * step - off, cw, chh)
            rid = "recents:c:" + aid
            ui.region(rid, card, drag=True, focusable=True)
            dx = 0
            if ui.active == rid and ui.moved:
                ax = "y" if horizontal else "x"
                if ui.drag_axis != ax:
                    ui.active = "recents:list"
                else:
                    dx = (ui.py - ui.press_y) if horizontal else (ui.px - ui.press_x)
            cr = card.move(0, dx) if horizontal else card.move(dx, 0)
            # header: icon + name
            ui.surf.blit(ui.icons.app_icon(a.id, a.glyph, ui.dp(24), sh.settings["theme.icon_shape"]),
                         (cr.x, cr.y - ui.dp(28)))
            ui.label(a.name, cr.x + ui.dp(30), cr.y - ui.dp(16), 13, t["text"], True, anchor="ml", maxw=cr.w - ui.dp(70))
            pygame.draw.rect(ui.surf, t["surface"], cr, border_radius=ui.dp(14))
            th = sh.thumbs.get(aid)
            if th:
                tw, thh = th.get_size()
                s = min(cr.w / float(tw), cr.h / float(thh))
                img = pygame.transform.smoothscale(th, (max(1, int(tw * s)), max(1, int(thh * s))))
                ui.push_clip(cr)
                ui.surf.blit(img, img.get_rect(center=cr.center))
                ui.pop_clip()
            else:
                ui.icon(a.glyph, cr.center, 40, t["text3"])
            pygame.draw.rect(ui.surf, t["divider"], cr, 1, border_radius=ui.dp(14))
            if ui.icon_button("recents:x:" + aid, (cr.right - ui.dp(14), cr.y - ui.dp(16)), "close", 30):
                sh.close_app(aid)
                continue
            if ui.released and ui.active == rid and abs(dx) > ui.dp(80):
                sh.close_app(aid)
            elif ui.clicked(rid):
                self.open = False
                sh.launch(aid)
        ui.scroll_end("recents:list", total)
        if ui.button("recents:clear", (rect.centerx - ui.dp(60), rect.bottom - ui.dp(50), ui.dp(120), ui.dp(38)),
                     "Clear all", "tonal", icon="close"):
            sh.close_all_apps()
            self.open = False
