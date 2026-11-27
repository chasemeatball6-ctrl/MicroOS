"""MOS Gallery: offline photo browser with cached thumbnails, full-screen
viewer, swipe between photos, double-tap / pinch / wheel zoom, pan,
rotate, delete, set as wallpaper, details."""
import hashlib
import os
import threading
import time

import pygame

from ..core import paths, util
from ..launcher.appbase import App as BaseApp
from ..launcher.dialogs import Confirm, Alert

EXT = (".png", ".jpg", ".jpeg", ".bmp", ".gif", ".webp")
VEXT = (".mp4", ".mkv", ".avi", ".webm", ".mov")


def thumb_path(path, size):
    try:
        st = os.stat(path)
    except OSError:
        return None
    h = hashlib.sha1(("%s|%d|%d|%d" % (path, st.st_mtime, st.st_size, size)).encode()).hexdigest()[:20]
    return os.path.join(paths.CACHE_DIR, "thumbs", h + ".png")


class App(BaseApp):
    def __init__(self, shell, info):
        super().__init__(shell, info)
        self.items = []
        self.album = "All"
        self.view = None      # index in viewer
        self.thumbs = {}
        self.pending = set()
        self.lock = threading.Lock()
        self.full = None
        self.full_path = None
        self.loading = None
        self.zoom = 1.0
        self.pan = [0, 0]
        self.rot = 0
        self.scan_task = None

    def open(self, intent=None):
        self.scan_task = util.Task(self._scan)
        if intent and intent.get("open"):
            self._open_after_scan = intent["open"]

    def resume(self):
        self.scan_task = util.Task(self._scan)

    def close(self):
        self.thumbs.clear()
        self.full = None

    def _scan(self):
        out = []
        roots = [paths.USER_DIRS["Pictures"], paths.USER_DIRS["Downloads"], paths.USER_DIRS["Videos"]]
        for root in roots:
            for dp, dirs, files in os.walk(root, onerror=lambda e: None):
                dirs[:] = [d for d in dirs if not d.startswith(".")]
                for f in files:
                    fl = f.lower()
                    if fl.endswith(EXT) or fl.endswith(VEXT):
                        p = os.path.join(dp, f)
                        try:
                            out.append((p, os.path.getmtime(p), os.path.basename(dp)))
                        except OSError:
                            pass
        out.sort(key=lambda x: -x[1])
        return out

    def back(self):
        if self.view is not None:
            self.view = None
            self.full = None
            return True
        return False

    def albums(self):
        names = ["All"]
        for _, _, a in self.items:
            if a not in names:
                names.append(a)
        return names

    def visible(self):
        return [i for i in self.items if self.album == "All" or i[2] == self.album]

    # thumbnails -------------------------------------------------------------
    def thumb(self, path, size):
        key = (path, size)
        if key in self.thumbs:
            return self.thumbs[key]
        if key not in self.pending and len(self.pending) < 64:
            self.pending.add(key)
            util.bg(self._make_thumb, path, size)
        return None

    def _make_thumb(self, path, size):
        try:
            if path.lower().endswith(VEXT):
                img = None
            else:
                tp = thumb_path(path, size)
                if tp and os.path.exists(tp):
                    img = pygame.image.load(tp)
                else:
                    src = pygame.image.load(path)
                    iw, ih = src.get_size()
                    s = size / float(min(iw, ih))
                    img = pygame.transform.smoothscale(src, (max(1, int(iw * s)), max(1, int(ih * s))))
                    del src
                    if tp:
                        os.makedirs(os.path.dirname(tp), exist_ok=True)
                        pygame.image.save(img, tp)
        except (pygame.error, OSError, MemoryError):
            img = None
        with self.lock:
            if len(self.thumbs) > 150:
                self.thumbs.clear()
            self.thumbs[(path, size)] = img if img is not None else False
            self.pending.discard((path, size))
        util.wake()

    # drawing ------------------------------------------------------------------
    def draw(self, ui, rect):
        if self.scan_task and self.scan_task.done:
            self.items = self.scan_task.result or []
            self.scan_task = None
            op = getattr(self, "_open_after_scan", None)
            if op:
                self._open_after_scan = None
                vis = self.visible()
                for i, it in enumerate(vis):
                    if it[0] == op:
                        self._show(i)
                        break
        if self.view is not None:
            self.draw_viewer(ui, rect)
            return
        t = ui.t
        content, act = self.header(ui, rect, "Gallery", [("refresh", "refresh")])
        if act == "refresh":
            self.scan_task = util.Task(self._scan)
        if self.scan_task:
            ui.spinner(content.center)
            return
        # album chips
        albums = self.albums()
        x = content.x + ui.dp(8)
        ch = ui.dp(30)
        tot = sum(ui.chip_width(a) + ui.dp(6) for a in albums)
        off = ui.scroll_begin("gal:albums", pygame.Rect(content.x + ui.dp(8), content.y, content.w - ui.dp(16), ch), tot, "x")
        for a in albums:
            w = ui.chip_width(a)
            if ui.chip("gal:al:" + a, (x - off, content.y, w, ch), a, self.album == a):
                self.album = a
            x += w + ui.dp(6)
        ui.scroll_end("gal:albums", tot)
        area = pygame.Rect(content.x + ui.dp(4), content.y + ch + ui.dp(6), content.w - ui.dp(8), content.h - ch - ui.dp(6))
        vis = self.visible()
        if not vis:
            ui.empty(area, "gallery", "No photos yet", "Photos from Camera and screenshots appear here.")
            return
        cols = max(3, int(area.w // ui.dp(100)))
        cell = area.w // cols
        rows = (len(vis) + cols - 1) // cols
        off = ui.scroll_begin("gal:grid", area, rows * cell)
        first = max(0, off // cell * cols)
        for i in range(first, min(len(vis), first + (area.h // cell + 2) * cols)):
            path = vis[i][0]
            r = pygame.Rect(area.x + (i % cols) * cell, area.y + (i // cols) * cell - off, cell - ui.dp(3), cell - ui.dp(3))
            rid = "gal:i:%d" % i
            ui.region(rid, r, focusable=True)
            th = self.thumb(path, cell)
            pygame.draw.rect(ui.surf, t["surface2"], r)
            if th:
                ui.push_clip(r.clip(area))
                ui.surf.blit(th, th.get_rect(center=r.center))
                ui.pop_clip()
            elif path.lower().endswith(VEXT):
                ui.icon("play", r.center, 26, t["text2"])
            if ui.clicked(rid):
                if path.lower().endswith(VEXT):
                    self.shell.launch("video", {"open": path})
                else:
                    self._show(i)
            elif ui.long_pressed(rid):
                self._menu(path, (ui.px, ui.py))
        ui.scroll_end("gal:grid", rows * cell)
        if self.pending:
            ui.request_tick(ui.now + 0.2)

    def _show(self, i):
        self.view = i
        self.zoom = 1.0
        self.pan = [0, 0]
        self.rot = 0
        self.full = None
        self.full_path = None

    def _load_full(self, path, size):
        def run():
            img = pygame.image.load(path)
            iw, ih = img.get_size()
            # keep at most ~2x the screen to bound memory
            s = min(1.0, 2.0 * max(size) / float(max(iw, ih)))
            if s < 1.0:
                img = pygame.transform.smoothscale(img, (int(iw * s), int(ih * s)))
            return img
        self.loading = util.Task(run)
        self.full_path = path

    def draw_viewer(self, ui, rect):
        t = ui.t
        vis = self.visible()
        if not vis:
            self.view = None
            return
        self.view = max(0, min(self.view, len(vis) - 1))
        path = vis[self.view][0]
        ui.surf.fill((0, 0, 0), rect)
        if self.full_path != path:
            self._load_full(path, rect.size)
        if self.loading and self.loading.done:
            self.full = self.loading.result
            if self.loading.error:
                self.full = False
            self.loading = None
        area = rect
        ui.region("gal:view", area, drag=True)
        # gestures
        if ui.double_clicked("gal:view"):
            self.zoom = 1.0 if self.zoom > 1.0 else 2.5
            self.pan = [0, 0]
        if ui.pinch != 1.0:
            self.zoom = max(1.0, min(6.0, self.zoom * ui.pinch))
        if ui.wheel_y and ui.hot == "gal:view":
            self.zoom = max(1.0, min(6.0, self.zoom * (1.25 if ui.wheel_y > 0 else 0.8)))
        if ui.dragging("gal:view"):
            if self.zoom > 1.0:
                self.pan[0] += ui.dx
                self.pan[1] += ui.dy
        if ui.released and ui.active == "gal:view" and ui.moved and self.zoom == 1.0 and ui.drag_axis == "x":
            d = ui.px - ui.press_x
            if d < -ui.dp(50) and self.view < len(vis) - 1:
                self._show(self.view + 1)
                return
            if d > ui.dp(50) and self.view > 0:
                self._show(self.view - 1)
                return
        for k in list(ui.keys):
            if k.key == "right" and self.view < len(vis) - 1:
                self._show(self.view + 1)
            elif k.key == "left" and self.view > 0:
                self._show(self.view - 1)
        if self.full:
            img = self.full
            if self.rot:
                img = pygame.transform.rotate(img, -self.rot)
            iw, ih = img.get_size()
            s = min(area.w / float(iw), area.h / float(ih)) * self.zoom
            tw, th_ = max(1, int(iw * s)), max(1, int(ih * s))
            key = (id(self.full), self.rot, tw, th_)
            if getattr(self, "_scaled_key", None) != key:
                self._scaled = pygame.transform.smoothscale(img, (tw, th_)) if self.zoom <= 2.5 else pygame.transform.scale(img, (tw, th_))
                self._scaled_key = key
            mx = max(0, (tw - area.w) // 2)
            my = max(0, (th_ - area.h) // 2)
            self.pan[0] = max(-mx, min(mx, self.pan[0]))
            self.pan[1] = max(-my, min(my, self.pan[1]))
            r = self._scaled.get_rect(center=(area.centerx + self.pan[0], area.centery + self.pan[1]))
            ui.push_clip(area)
            ui.surf.blit(self._scaled, r)
            ui.pop_clip()
        elif self.full is False:
            ui.empty(area, "warning", "Cannot open this image")
        else:
            ui.spinner(area.center)
        # overlay controls
        bar = pygame.Rect(rect.x, rect.y, rect.w, ui.dp(44))
        ui.rect(bar, (0, 0, 0, 120))
        if ui.icon_button("gal:back", (bar.x + ui.dp(22), bar.centery), "back", 38, (255, 255, 255)):
            self.back()
            return
        ui.label("%d / %d  ·  %s" % (self.view + 1, len(vis), os.path.basename(path)), bar.x + ui.dp(46), bar.centery, 12,
                 (230, 230, 240), anchor="ml", maxw=bar.w - ui.dp(220))
        x = bar.right - ui.dp(22)
        for aid, icon in (("menu", "menu"), ("delete", "trash"), ("rotate", "rotate")):
            if ui.icon_button("gal:" + aid, (x, bar.centery), icon, 38, (255, 255, 255)):
                if aid == "rotate":
                    self.rot = (self.rot + 90) % 360
                elif aid == "delete":
                    self._delete(path)
                else:
                    self._menu(path, (ui.px, ui.py))
            x -= ui.dp(42)

    def _menu(self, path, pos):
        self.shell.menu(pos, [
            ("Set as wallpaper", "image", lambda: (self.settings.set("theme.wallpaper", "file:" + path), self.toast("Wallpaper set"))),
            ("Details", "info", lambda: self._details(path)),
            ("Show in Files", "folder", lambda: self.shell.launch("files", {"path": os.path.dirname(path)})),
            ("Delete", "trash", lambda: self._delete(path)),
        ], os.path.basename(path))

    def _details(self, path):
        try:
            st = os.stat(path)
            dims = ""
            if self.full and self.full_path == path:
                dims = "\nShown at: %d × %d" % self.full.get_size()
            self.shell.dialog(Alert(os.path.basename(path), "%s\nSize: %s\nDate: %s%s" % (
                path, util.human_size(st.st_size), time.strftime("%d %b %Y %H:%M", time.localtime(st.st_mtime)), dims)))
        except OSError as e:
            self.toast(str(e))

    def _delete(self, path):
        def go():
            try:
                os.remove(path)
            except OSError as e:
                self.toast("Delete failed: %s" % e.strerror)
                return
            self.items = [i for i in self.items if i[0] != path]
            self.full_path = None
            if not self.visible():
                self.view = None
        self.shell.dialog(Confirm("Delete this item?", os.path.basename(path), "Delete", go, danger=True))
