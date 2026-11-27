"""Base class for MicroOS applications.

Apps are plain Python modules loaded lazily on first launch (Part 10 /
Part 20) and unloaded when closed or when memory runs low.  Each app gets
a content rectangle every frame and lays itself out for it, so it adapts to
any resolution, orientation and on-screen-keyboard state.
"""
import pygame


class App:
    fullscreen = False      # hide status + navigation bars
    keep_alive = True       # may stay in recents while backgrounded
    uses_camera = False

    def __init__(self, shell, info):
        self.shell = shell
        self.info = info
        self.settings = shell.settings
        self.pages = []      # in-app navigation stack
        self.error = None

    @property
    def ui(self):
        return self.shell.ui

    # lifecycle ---------------------------------------------------------
    def open(self, intent=None):
        pass

    def pause(self):
        pass

    def resume(self):
        pass

    def close(self):
        pass

    def back(self):
        """Return True if handled inside the app."""
        if self.pages:
            self.pages.pop()
            return True
        return False

    def push(self, page):
        self.pages.append(page)

    @property
    def page(self):
        return self.pages[-1] if self.pages else None

    # drawing -------------------------------------------------------------
    def draw(self, ui, rect):
        ui.empty(rect, "info", self.info.name)

    def header(self, ui, rect, title=None, actions=(), back=True, subtitle=None, transparent=False):
        """Standard app bar. actions: list of (id, icon). Returns (content_rect, clicked_action)."""
        t = ui.t
        h = ui.dp(40 if ui.m.compact else 48)
        bar = pygame.Rect(rect.x, rect.y, rect.w, h)
        if not transparent:
            pygame.draw.rect(ui.surf, t["bg"], bar)
        x = rect.x + ui.dp(6)
        if back:
            if ui.icon_button(self.info.id + ":back", (x + ui.dp(18), bar.centery), "back", 36):
                self.shell.back()
            x += ui.dp(40)
        else:
            x += ui.dp(8)
        clicked = None
        ax = rect.right - ui.dp(4)
        for aid, icon in reversed(list(actions)):
            ax -= ui.dp(38)
            if ui.icon_button(self.info.id + ":a:" + aid, (ax + ui.dp(19), bar.centery), icon, 36):
                clicked = aid
        title = title if title is not None else self.info.name
        maxw = ax - x - ui.dp(4)
        if subtitle:
            ui.label(title, x, bar.centery, 16 if not ui.m.compact else 14, t["text"], True, anchor="bl", maxw=maxw)
            ui.label(subtitle, x, bar.centery, 11, t["text2"], anchor="tl", maxw=maxw)
        else:
            ui.label(title, x, bar.centery, 17 if not ui.m.compact else 15, t["text"], True, anchor="ml", maxw=maxw)
        content = pygame.Rect(rect.x, rect.y + h, rect.w, rect.h - h)
        return content, clicked

    def toast(self, msg):
        self.shell.toast(msg)

    def notify(self, title, body="", priority=1):
        self.shell.notifications.post(self.info.id, title, body, priority)
