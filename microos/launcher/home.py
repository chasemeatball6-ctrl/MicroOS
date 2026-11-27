"""MicroOS home screen (Part 9).

Layout is stored as an ordered list of items per page and *flow-packed*
into whatever grid the current screen supports, so the same arrangement
works on 320x240 and 1024x600, portrait or landscape.  Items that do not
fit spill onto continuation pages instead of being shrunk.

Features: multiple pages, dock (bottom in portrait, side rail on short
landscape screens), folders, widgets with size presets, drag-and-drop edit
mode, app drawer with categories and universal search, app hiding,
favourites and pinning.
"""
import copy
import os
import time

import pygame

from ..core import paths
from ..core.config import atomic_write_json, load_json
from ..themes.palette import mix
from . import widgets, wallpaper
from .dialogs import Choice, Prompt, Custom

DEFAULT = {
    "pages": [
        [{"t": "widget", "k": "search", "w": 4, "h": 1}, {"t": "widget", "k": "clock", "w": 4, "h": 2},
         {"t": "app", "id": "camera"}, {"t": "app", "id": "gallery"}, {"t": "app", "id": "files"},
         {"t": "app", "id": "notes"}, {"t": "app", "id": "calculator"}, {"t": "app", "id": "clock"},
         {"t": "app", "id": "weather"}, {"t": "app", "id": "store"}, {"t": "app", "id": "music"}],
        [{"t": "widget", "k": "calendar", "w": 2, "h": 2}, {"t": "widget", "k": "storage", "w": 2, "h": 1},
         {"t": "widget", "k": "wifi", "w": 2, "h": 1}, {"t": "widget", "k": "recents", "w": 4, "h": 1},
         {"t": "folder", "name": "Tools", "apps": ["qrscanner", "qrgen", "screenshot", "clipboard", "downloads"]},
         {"t": "folder", "name": "System", "apps": ["sysmon", "storage", "appmanager", "deviceinfo", "updates",
                                                    "backup", "recovery", "terminal"]},
         {"t": "app", "id": "video"}, {"t": "app", "id": "contacts"}, {"t": "app", "id": "calendar"},
         {"t": "app", "id": "texteditor"}, {"t": "app", "id": "filesharing"}, {"t": "app", "id": "bluetooth"}],
    ],
    "dock": ["browser", "files", "camera", "settings"],
}


class Home:
    def __init__(self, shell):
        self.shell = shell
        self.path = os.path.join(paths.CONFIG_DIR, "home.json")
        self.layout = load_json(self.path, None) or copy.deepcopy(DEFAULT)
        self._validate()
        self.page = 0.0
        self.target_page = 0
        self.drawer = False
        self.drawer_search = ""
        self.drawer_cat = "All"
        self.folder = None          # (page_index, item_index)
        self.edit = False
        self.drag = None            # dict while dragging an item in edit mode
        self.display_pages = []
        self.vdrag = None

    def _validate(self):
        lay = self.layout
        if not isinstance(lay, dict) or "pages" not in lay:
            self.layout = copy.deepcopy(DEFAULT)
            return
        known = set(self.shell.apps_info)
        for page in lay["pages"]:
            for it in list(page):
                if it.get("t") == "app" and it.get("id") not in known:
                    page.remove(it)
                elif it.get("t") == "folder":
                    it["apps"] = [a for a in it.get("apps", []) if a in known]
        lay["dock"] = [a for a in lay.get("dock", []) if a in known][:6]
        if not lay["pages"]:
            lay["pages"] = [[]]

    def save(self):
        atomic_write_json(self.path, self.layout)

    def reset(self):
        self.layout = copy.deepcopy(DEFAULT)
        self._validate()
        self.save()

    # ------------------------------------------------------------------
    def close_overlays(self):
        self.drawer = False
        self.folder = None
        self.edit = False
        self.drag = None
        self.shell.ui.focus = None

    def back(self):
        if self.folder is not None:
            self.folder = None
        elif self.drawer:
            self.drawer = False
            self.shell.ui.focus = None
        elif self.edit:
            self.edit = False
            self.save()
        elif self.target_page != 0:
            self.page_to(0)

    def page_to(self, n):
        self.target_page = max(0, min(n, max(0, len(self.display_pages) - 1)))

    def open_drawer(self, search=False):
        self.drawer = True
        self.drawer_search = ""
        if self.shell.ui.state.get("drawer:amt", 0) < 0.01:
            self.shell.ui.set_anim("drawer:amt", 0.0)
        self.shell.ui.scroll_reset("drawer:list")
        if search:
            self.shell.ui.focus = "drawer:search"

    # ------------------------------------------------------------------
    def metrics(self, rect):
        ui = self.shell.ui
        m = ui.m
        if m.tablet:
            # the taskbar is the dock on tablets; centre a roomier grid
            gw = min(rect.w - ui.dp(48), ui.dp(1100))
            grid = pygame.Rect(rect.centerx - gw // 2, rect.y + ui.dp(16), gw, rect.h - ui.dp(44))
            cols = max(6, min(10, int(grid.w / ui.dp(96))))
            rows = max(3, int(grid.h / ui.dp(100)))
            return grid, None, cols, rows, False
        side_dock = m.landscape and m.hdp < 400
        dock_th = ui.dp(76 if not m.compact else 62)
        dots = ui.dp(14)
        if side_dock:
            grid = pygame.Rect(rect.x + ui.dp(6), rect.y + ui.dp(4), rect.w - dock_th - ui.dp(12), rect.h - dots - ui.dp(4))
            dock = pygame.Rect(rect.right - dock_th, rect.y + ui.dp(6), dock_th - ui.dp(6), rect.h - ui.dp(12))
        else:
            grid = pygame.Rect(rect.x + ui.dp(6), rect.y + ui.dp(4), rect.w - ui.dp(12), rect.h - dock_th - dots - ui.dp(8))
            dock = pygame.Rect(rect.x + ui.dp(8), rect.bottom - dock_th, rect.w - ui.dp(16), dock_th - ui.dp(6))
        cell_w = 74 if m.size_class != "compact" else 66
        cell_h = (84 if m.portrait else 74) if m.size_class != "compact" else 70
        cols = max(4, min(8, int(grid.w / ui.dp(cell_w))))
        rows = max(2, int(grid.h / ui.dp(cell_h)))
        return grid, dock, cols, rows, side_dock

    def pack(self, cols, rows):
        """Flow-pack stored pages into display pages: list of [(item, page_idx, item_idx, c, r, w, h)]."""
        out = []
        for pi, page in enumerate(self.layout["pages"]):
            cur = []
            occ = set()
            for ii, it in enumerate(page):
                w, h = self.item_size(it, cols, rows)
                placed = False
                for _ in range(2):
                    for r in range(rows - h + 1):
                        for c in range(cols - w + 1):
                            cells = {(c + dx, r + dy) for dx in range(w) for dy in range(h)}
                            if not cells & occ:
                                occ |= cells
                                cur.append((it, pi, ii, c, r, w, h))
                                placed = True
                                break
                        if placed:
                            break
                    if placed:
                        break
                    out.append(cur)   # page full: continue on a new display page
                    cur, occ = [], set()
            out.append(cur)
        return out or [[]]

    @staticmethod
    def item_size(it, cols, rows):
        if it["t"] != "widget":
            return 1, 1
        w, h = min(cols, it.get("w", 1)), min(rows, it.get("h", 1))
        if it.get("k") == "search":
            w = cols          # the search bar always spans the whole row
        if rows <= 3 and h > 1:
            # short (landscape / tiny) grids: use the widget's single-row size if it has one
            for sw, sh_ in widgets.KINDS.get(it["k"], ("", []))[1]:
                if sh_ == 1:
                    w, h = min(cols, sw), 1
                    break
        return w, h

    # ------------------------------------------------------------------
    def draw(self, ui, rect):
        sh = self.shell
        t = ui.t
        grid, dock, cols, rows, side_dock = self.metrics(rect)
        self.display_pages = self.pack(cols, rows)
        npages = len(self.display_pages)
        self.target_page = min(self.target_page, npages - 1)
        cw, ch = grid.w / float(cols), grid.h / float(rows)
        icon_sz = int(min(ui.dp(56 if ui.m.tablet else 52 if ui.m.size_class == "large" else 46 if not ui.m.compact else 38),
                          cw * 0.72, ch * 0.62))
        shape = sh.settings["theme.icon_shape"]

        # background gesture surface (pages swipe, drawer swipe-up, shade pull, long press = edit)
        ui.region("home:bg", rect, scroll="xy")
        dragging_pages = ui.active == "home:bg" and ui.moved and ui.drag_axis == "x"
        if dragging_pages and ui.down:
            self.page = self.target_page - (ui.px - ui.press_x) / float(grid.w)
            ui.set_anim("home:page", self.page)
        elif ui.released and ui.active == "home:bg" and ui.moved and ui.drag_axis == "x":
            d = (ui.px - ui.press_x) / float(grid.w)
            if d < -0.2 or ui.vx < -500:
                self.target_page = min(npages - 1, self.target_page + 1)
            elif d > 0.2 or ui.vx > 500:
                self.target_page = max(0, self.target_page - 1)
        if not dragging_pages:
            self.page = ui.anim("home:page", float(self.target_page), 12)
        if ui.active == "home:bg" and ui.moved and ui.drag_axis == "y":
            dy = ui.py - ui.press_y
            if ui.down and dy > ui.dp(16) and not self.edit:
                sh.shade.begin_pull()
            elif ui.released and (dy < -ui.dp(40) or ui.vy < -600) and not self.edit:
                self.open_drawer()
        if ui.long_pressed("home:bg") and not self.edit:
            self.edit = True
        if ui.double_clicked("home:bg") and not self.edit:
            sh.lock_now()
        if ui.wheel_y and ui.hot == "home:bg" or (ui.wheel_y and not self.drawer and rect.collidepoint(ui.px, ui.py) and ui.hot and str(ui.hot).startswith("home:")):
            self.target_page = max(0, min(npages - 1, self.target_page - (1 if ui.wheel_y > 0 else -1)))
        for k in list(ui.keys):
            if k.key == "pagedown" or (k.key == "right" and not ui.nav_mode and "ctrl" in k.mods):
                self.target_page = min(npages - 1, self.target_page + 1)
                ui.keys.remove(k)
            elif k.key == "pageup" or (k.key == "left" and not ui.nav_mode and "ctrl" in k.mods):
                self.target_page = max(0, self.target_page - 1)
                ui.keys.remove(k)

        # pages
        ui.scroll_stack.append("home:bg")
        ui.push_clip(grid.inflate(ui.dp(6), 0))
        first = int(self.page)
        for pi in (first, first + 1):
            if not (0 <= pi < npages):
                continue
            ox = int((pi - self.page) * grid.w)
            if abs(ox) >= grid.w:
                continue
            for (it, spi, sii, c, r, w, h) in self.display_pages[pi]:
                cell = pygame.Rect(int(grid.x + c * cw) + ox, int(grid.y + r * ch), int(w * cw), int(h * ch))
                self._draw_item(ui, it, spi, sii, cell, icon_sz, shape, pi)
        ui.pop_clip()
        ui.scroll_stack.pop()

        # page dots
        if npages > 1:
            dy = grid.bottom + ui.dp(7)
            dxw = ui.dp(12)
            x0 = grid.centerx - (npages - 1) * dxw // 2
            for i in range(npages):
                on = i == self.target_page
                pygame.draw.circle(ui.surf, (255, 255, 255) if on else (150, 150, 165), (x0 + i * dxw, dy),
                                   ui.dp(3.5 if on else 2.5))
        if dock is not None:
            self._draw_dock(ui, dock, side_dock, shape)
        if self.edit:
            self._edit_bar(ui, rect)
        if self.drag:
            self._draw_drag(ui, grid, cols, rows, cw, ch, icon_sz, shape, dock)
        if self.folder is not None:
            self._draw_folder(ui, rect, shape)
        if self.drawer or ui.state.get("drawer:amt", 0) > 0.01:
            self._draw_drawer(ui, rect, shape)

    # ------------------------------------------------------------------
    def _icon_label(self, ui, cell, img, label, rid, focus=True):
        t = ui.t
        sz = img.get_width()
        lab_h = ui.text.height(ui.sp(11))
        top = cell.centery - (sz + ui.dp(4) + lab_h) // 2
        ir = pygame.Rect(cell.centerx - sz // 2, top, sz, sz)
        if ui.is_pressed(rid):
            ir = ir.inflate(-ui.dp(4), -ui.dp(4))
            img = pygame.transform.smoothscale(img, ir.size)
        ui.surf.blit(img, ir)
        tr = ui.label(label, cell.centerx, ir.bottom + ui.dp(4) + (ui.dp(2) if ui.is_pressed(rid) else 0), 11,
                      (255, 255, 255), anchor="mt", maxw=cell.w - ui.dp(4))
        if ui.is_hot(rid) and ui.src == "mouse":
            pygame.draw.rect(ui.surf, (255, 255, 255), cell.inflate(-ui.dp(4), -ui.dp(2)), 1, border_radius=ui.dp(12))
        return ir

    def _draw_item(self, ui, it, pi, ii, cell, icon_sz, shape, dpage):
        sh = self.shell
        t = ui.t
        iid = "home:i:%d:%d" % (pi, ii)
        if self.drag and self.drag["src"] == ("page", pi, ii):
            return
        ui.region(iid, cell, drag=self.edit, focusable=True)
        if it["t"] == "app":
            a = sh.apps_info.get(it["id"])
            if not a:
                return
            self._icon_label(ui, cell, ui.icons.app_icon(a.id, a.glyph, icon_sz, shape), a.name, iid)
            if ui.clicked(iid) and not self.edit:
                sh.launch(a.id)
        elif it["t"] == "folder":
            img = self._folder_icon(ui, it, icon_sz, shape)
            self._icon_label(ui, cell, img, it.get("name", "Folder"), iid)
            if ui.clicked(iid) and not self.edit:
                self.folder = (pi, ii)
        else:
            wr = cell.inflate(-ui.dp(6), -ui.dp(6))
            widgets.draw(sh, ui, it["k"], wr, iid)
            if self.edit:
                pygame.draw.rect(ui.surf, t["accent"], wr, max(1, ui.dp(2)), border_radius=ui.dp(18))
        if self.edit:
            # remove badge
            br = pygame.Rect(0, 0, ui.dp(22), ui.dp(22))
            br.center = (cell.right - ui.dp(14), cell.y + ui.dp(10))
            ui.region(iid + ":x", br)
            pygame.draw.circle(ui.surf, t["danger"], br.center, br.w // 2)
            ui.icon("close", br.center, 12, (255, 255, 255))
            if ui.clicked(iid + ":x"):
                self._remove(pi, ii)
                return
        long = ui.long_pressed(iid) or ui.long_pressed(iid + ":tap")
        if long:
            if self.edit or ui.rclick:
                self._item_menu(ui, it, pi, ii)
            else:
                self.edit = True
                self._item_menu(ui, it, pi, ii)
        if self.edit and ui.active in (iid, iid + ":tap") and ui.moved and ui.down and not self.drag:
            self.drag = {"src": ("page", pi, ii), "item": it, "page": dpage}
            sh.dialogs = [d for d in sh.dialogs if not hasattr(d, "items")]

    def _folder_icon(self, ui, it, sz, shape):
        sh = self.shell
        t = ui.t
        surf = pygame.Surface((sz, sz), pygame.SRCALPHA)
        pygame.draw.rect(surf, (*mix(t["surface2"], (255, 255, 255), 0.1), 210), (0, 0, sz, sz),
                         border_radius=int(sz * (0.5 if shape == "circle" else 0.3)))
        mini = int(sz * 0.36)
        for i, aid in enumerate(it.get("apps", [])[:4]):
            a = sh.apps_info.get(aid)
            if a:
                x = int(sz * 0.12) + (i % 2) * int(sz * 0.4)
                y = int(sz * 0.12) + (i // 2) * int(sz * 0.4)
                surf.blit(ui.icons.app_icon(a.id, a.glyph, mini, shape), (x, y))
        return surf

    def _draw_dock(self, ui, dock, side, shape):
        sh = self.shell
        t = ui.t
        ui.rect(dock, (*t["surface"], 120), ui.dp(24))
        items = list(self.layout["dock"])
        mid = len(items) // 2
        items.insert(mid, "__drawer__")
        n = len(items)
        sz = min(ui.dp(46 if not ui.m.compact else 38), (dock.h if not side else dock.w) - ui.dp(16))
        for i, aid in enumerate(items):
            if side:
                c = (dock.centerx, int(dock.y + dock.h * (i + 0.5) / n))
            else:
                c = (int(dock.x + dock.w * (i + 0.5) / n), dock.centery)
            r = pygame.Rect(0, 0, sz, sz)
            r.center = c
            rid = "dock:%s" % aid
            ui.region(rid, r.inflate(ui.dp(6), ui.dp(6)), focusable=True, drag=self.edit)
            if aid == "__drawer__":
                pygame.draw.rect(ui.surf, mix(t["surface3"], (255, 255, 255), 0.12), r, border_radius=int(sz * 0.3))
                ui.icon("apps", r.center, sz / ui.m.scale * 0.5, (255, 255, 255))
                if ui.clicked(rid):
                    self.open_drawer()
                continue
            a = sh.apps_info.get(aid)
            if not a:
                continue
            img = ui.icons.app_icon(a.id, a.glyph, sz, shape)
            if ui.is_pressed(rid):
                r = r.inflate(-ui.dp(4), -ui.dp(4))
                img = pygame.transform.smoothscale(img, r.size)
            ui.surf.blit(img, r)
            if ui.clicked(rid) and not self.edit:
                sh.launch(aid)
            if ui.long_pressed(rid):
                sh.menu((ui.px, ui.py), [
                    ("Open", "chevron", lambda a=aid: sh.launch(a)),
                    ("Remove from dock", "close", lambda a=aid: self._dock_remove(a)),
                    ("App info", "info", lambda a=aid: sh.launch("appmanager", {"app": a})),
                ], a.name)

    def _dock_remove(self, aid):
        if aid in self.layout["dock"]:
            self.layout["dock"].remove(aid)
            self.save()

    # ------------------------------------------------------------------
    def _remove(self, pi, ii):
        try:
            self.layout["pages"][pi].pop(ii)
        except IndexError:
            return
        self.save()

    def _item_menu(self, ui, it, pi, ii):
        sh = self.shell
        items = []
        if it["t"] == "app":
            aid = it["id"]
            items += [("Open", "chevron", lambda: sh.launch(aid)),
                      ("App info", "info", lambda: sh.launch("appmanager", {"app": aid})),
                      ("Add to dock", "pin", lambda: self._add_dock(aid)),
                      ("Hide app", "eye", lambda: self._hide(aid))]
        elif it["t"] == "folder":
            items += [("Rename folder", "edit", lambda: sh.prompt("Folder name", it.get("name", ""), lambda v: self._rename(it, v))),
                      ("Ungroup", "apps", lambda: self._ungroup(pi, ii))]
        else:
            sizes = widgets.KINDS.get(it["k"], ("", [(it["w"], it["h"])]))[1]
            items.append(("Resize", "grid", lambda: sh.dialog(Choice(
                "Widget size", [(i, "%d × %d" % s) for i, s in enumerate(sizes)],
                next((i for i, s in enumerate(sizes) if s == (it.get("w"), it.get("h"))), 0),
                lambda i: self._resize(it, sizes[i])))))
        items += [("Move to next page", "forward", lambda: self._move_page(pi, ii, 1)),
                  ("Move to previous page", "back", lambda: self._move_page(pi, ii, -1)) if pi > 0 else False,
                  ("Remove from home", "close", lambda: self._remove(pi, ii)), None,
                  ("Edit home screen", "edit", lambda: setattr(self, "edit", True))]
        title = sh.apps_info[it["id"]].name if it["t"] == "app" and it["id"] in sh.apps_info else \
            it.get("name") if it["t"] == "folder" else widgets.KINDS.get(it.get("k"), ("Widget",))[0]
        sh.menu((ui.px, ui.py), items, title)

    def _add_dock(self, aid):
        d = self.layout["dock"]
        if aid in d:
            return
        if len(d) >= 6:
            self.shell.toast("Dock is full")
            return
        d.append(aid)
        self.save()

    def _hide(self, aid):
        s = self.shell.settings
        hidden = list(s["apps.hidden"] or [])
        if aid not in hidden:
            hidden.append(aid)
            s.set("apps.hidden", hidden)
        for page in self.layout["pages"]:
            page[:] = [i for i in page if not (i["t"] == "app" and i["id"] == aid)]
        self.save()
        self.shell.toast("App hidden - unhide it in App Manager")

    def _rename(self, it, v):
        it["name"] = v.strip() or "Folder"
        self.save()

    def _ungroup(self, pi, ii):
        page = self.layout["pages"][pi]
        f = page.pop(ii)
        for k, aid in enumerate(f.get("apps", [])):
            page.insert(ii + k, {"t": "app", "id": aid})
        self.folder = None
        self.save()

    def _resize(self, it, size):
        it["w"], it["h"] = size
        self.save()

    def _move_page(self, pi, ii, d):
        pages = self.layout["pages"]
        it = pages[pi].pop(ii)
        tgt = pi + d
        if tgt >= len(pages):
            pages.append([])
        pages[max(0, tgt)].append(it)
        self._prune_pages()
        self.save()

    def _prune_pages(self):
        pages = self.layout["pages"]
        self.layout["pages"] = [p for p in pages if p] or [[]]

    def add_app(self, aid):
        pages = self.layout["pages"]
        for p in pages:
            for it in p:
                if it["t"] == "app" and it["id"] == aid:
                    self.shell.toast("Already on the home screen")
                    return
        pages[-1].append({"t": "app", "id": aid})
        self.save()
        self.shell.toast("Added to home screen")

    def add_widget(self, kind):
        sizes = widgets.KINDS[kind][1]
        self.layout["pages"][min(self.target_page, len(self.layout["pages"]) - 1)].insert(
            0, {"t": "widget", "k": kind, "w": sizes[0][0], "h": sizes[0][1]})
        self.save()

    # ------------------------------------------------------------------
    def _edit_bar(self, ui, rect):
        sh = self.shell
        t = ui.t
        h = ui.dp(46)
        bar = pygame.Rect(rect.x + ui.dp(8), rect.y + ui.dp(4), rect.w - ui.dp(16), h)
        ui.blocker("edit:bar", bar)
        ui.rect(bar, (*t["surface"], 235), ui.dp(16))
        labels = [("wall", "Wallpaper", "image"), ("widgets", "Widgets", "grid"), ("page", "New page", "plus"), ("done", "Done", "check")]
        bw = bar.w // len(labels)
        for i, (bid, lab, icon) in enumerate(labels):
            r = pygame.Rect(bar.x + i * bw + ui.dp(3), bar.y + ui.dp(5), bw - ui.dp(6), h - ui.dp(10))
            compact = bw < ui.dp(110)
            if ui.button("edit:" + bid, r, "" if compact else lab, "filled" if bid == "done" else "tonal", icon=icon):
                if bid == "done":
                    self.edit = False
                    self._prune_pages()
                    self.save()
                elif bid == "page":
                    self.layout["pages"].append([])
                    self.target_page = len(self.layout["pages"]) - 1
                    self.save()
                elif bid == "wall":
                    sh.launch("settings", {"page": "wallpaper"})
                elif bid == "widgets":
                    sh.dialog(Choice("Add widget", [(k, v[0]) for k, v in widgets.KINDS.items()], None, self.add_widget))

    def _draw_drag(self, ui, grid, cols, rows, cw, ch, icon_sz, shape, dock):
        sh = self.shell
        it = self.drag["item"]
        # floating item follows the pointer
        if it["t"] == "app" and it["id"] in sh.apps_info:
            a = sh.apps_info[it["id"]]
            img = ui.icons.app_icon(a.id, a.glyph, int(icon_sz * 1.15), shape)
        elif it["t"] == "folder":
            img = self._folder_icon(ui, it, int(icon_sz * 1.15), shape)
        else:
            img = pygame.Surface((int(cw * it.get("w", 1)) - 8, int(ch * it.get("h", 1)) - 8), pygame.SRCALPHA)
            img.fill((*ui.t["accent"], 110))
        r = img.get_rect(center=(ui.px, ui.py))
        ui.surf.blit(img, r)
        ui.request_anim()
        # edge hover flips pages
        if ui.down:
            edge = ui.dp(18)
            if ui.px < grid.x + edge or ui.px > grid.right - edge:
                start = self.drag.setdefault("edge_t", ui.now)
                if ui.now - start > 0.6:
                    self.drag["edge_t"] = ui.now
                    self.target_page = max(0, min(len(self.display_pages), self.target_page + (1 if ui.px > grid.centerx else -1)))
            else:
                self.drag.pop("edge_t", None)
            return
        # drop
        src = self.drag["src"]
        self.drag = None
        pages = self.layout["pages"]
        try:
            moved = pages[src[1]].pop(src[2])
        except IndexError:
            return
        if dock is not None and dock.collidepoint(ui.px, ui.py) and moved["t"] == "app":
            if moved["id"] not in self.layout["dock"] and len(self.layout["dock"]) < 6:
                self.layout["dock"].append(moved["id"])
            self.save()
            return
        dpage = self.target_page
        while dpage >= len(self.display_pages):
            self.display_pages.append([])
        target = None
        c = int((ui.px - grid.x) / cw)
        r = int((ui.py - grid.y) / ch)
        for (oit, spi, sii, cc, rr, w, h) in self.display_pages[dpage] if dpage < len(self.display_pages) else []:
            if cc <= c < cc + w and rr <= r < rr + h:
                target = (spi, sii, oit, cc, rr)
                break
        if target:
            spi, sii, oit, cc, rr = target
            if spi == src[1] and sii > src[2]:
                sii -= 1
            cell_cx = grid.x + (cc + 0.5) * cw
            cell_cy = grid.y + (rr + 0.5) * ch
            near_center = abs(ui.px - cell_cx) < cw * 0.28 and abs(ui.py - cell_cy) < ch * 0.28
            if moved["t"] == "app" and near_center and oit["t"] in ("app", "folder") and oit is not moved:
                if oit["t"] == "folder":
                    oit["apps"].append(moved["id"])
                else:
                    pages[spi][sii] = {"t": "folder", "name": "Folder", "apps": [oit["id"], moved["id"]]}
            else:
                pages[spi].insert(sii, moved)
        else:
            # empty area: append to the stored page that produced this display page
            pi = self.display_pages[dpage][-1][1] if dpage < len(self.display_pages) and self.display_pages[dpage] else \
                min(dpage, len(pages) - 1)
            pages[pi].append(moved)
        self._prune_pages()
        self.save()

    # ------------------------------------------------------------------
    def _draw_folder(self, ui, rect, shape):
        sh = self.shell
        t = ui.t
        pi, ii = self.folder
        try:
            f = self.layout["pages"][pi][ii]
        except IndexError:
            self.folder = None
            return
        ui.rect(rect, (0, 0, 0, 140))
        ui.blocker("folder:scrim", rect)
        if ui.clicked("folder:scrim"):
            self.folder = None
            return
        apps = [a for a in f.get("apps", []) if a in sh.apps_info]
        cols = 3 if ui.m.wdp < 400 else 4
        rows = max(1, (len(apps) + cols - 1) // cols)
        cell = ui.dp(80)
        w = min(rect.w - ui.dp(32), cols * cell + ui.dp(24))
        h = min(rect.h - ui.dp(32), rows * cell + ui.dp(64))
        card = pygame.Rect(0, 0, w, h)
        card.center = rect.center
        ui.blocker("folder:card", card)
        ui.card(card, t["surface"], 24)
        ui.region("folder:title", pygame.Rect(card.x, card.y, card.w, ui.dp(44)))
        ui.label(f.get("name", "Folder"), card.centerx, card.y + ui.dp(24), 16, t["text"], True, anchor="c")
        if ui.clicked("folder:title"):
            sh.prompt("Folder name", f.get("name", ""), lambda v: self._rename(f, v))
        area = pygame.Rect(card.x + ui.dp(12), card.y + ui.dp(48), card.w - ui.dp(24), card.h - ui.dp(56))
        cw = area.w / float(cols)
        off = ui.scroll_begin("folder:list", area, rows * cell)
        isz = ui.dp(44)
        for i, aid in enumerate(apps):
            a = sh.apps_info[aid]
            c = pygame.Rect(int(area.x + (i % cols) * cw), area.y + (i // cols) * cell - off, int(cw), cell)
            rid = "folder:a:" + aid
            ui.region(rid, c, focusable=True)
            img = ui.icons.app_icon(a.id, a.glyph, isz, shape)
            ir = img.get_rect(midtop=(c.centerx, c.y + ui.dp(8)))
            ui.surf.blit(img, ir)
            ui.label(a.name, c.centerx, ir.bottom + ui.dp(4), 11, t["text"], anchor="mt", maxw=c.w - 4)
            if ui.clicked(rid):
                self.folder = None
                sh.launch(aid)
            elif ui.long_pressed(rid):
                def take_out(aid=aid):
                    f["apps"].remove(aid)
                    self.layout["pages"][pi].insert(ii + 1, {"t": "app", "id": aid})
                    if len(f["apps"]) == 0:
                        self.layout["pages"][pi].remove(f)
                        self.folder = None
                    self.save()
                sh.menu((ui.px, ui.py), [("Open", "chevron", lambda aid=aid: sh.launch(aid)),
                                         ("Remove from folder", "close", take_out)], a.name)
        ui.scroll_end("folder:list", rows * cell)

    # ------------------------------------------------------------------
    def search_results(self, q):
        sh = self.shell
        q = q.lower().strip()
        res = []
        if not q:
            return res
        from ..settings.app import SEARCH_INDEX
        for page, label, keywords in SEARCH_INDEX:
            if q in label.lower() or q in keywords:
                res.append(("setting", label, page))
        try:
            from ..database import db
            for n in db.q("SELECT id,title FROM notes WHERE title LIKE ? OR body LIKE ? LIMIT 5", ("%" + q + "%", "%" + q + "%")):
                res.append(("note", n["title"] or "Untitled note", n["id"]))
            for c in db.q("SELECT id,name FROM contacts WHERE name LIKE ? LIMIT 5", ("%" + q + "%",)):
                res.append(("contact", c["name"], c["id"]))
        except Exception:
            pass
        res.append(("files", 'Search files for "%s"' % q, q))
        return res[:12]

    def _draw_drawer(self, ui, rect, shape):
        sh = self.shell
        t = ui.t
        amt = ui.anim("drawer:amt", 1.0 if self.drawer else 0.0, 16)
        if amt < 0.01:
            return
        if ui.m.tablet:
            # tablet: floating panel above the taskbar; tap outside to close
            ui.rect(rect, (0, 0, 0, int(110 * amt)))
            ui.blocker("drawer:outside", rect)
            if ui.clicked("drawer:outside"):
                self.drawer = False
                ui.focus = None
            pw, ph = min(rect.w - ui.dp(48), ui.dp(980)), int(rect.h * 0.86)
            r = pygame.Rect(rect.centerx - pw // 2, rect.bottom - ph - ui.dp(12) + int((1 - amt) * ph * 0.3), pw, ph)
            ui.rect(r.move(0, ui.dp(4)), (0, 0, 0, 90), ui.dp(26))
            rect = r
            y0 = r.y
        else:
            y0 = rect.y + int((1 - amt) * rect.h)
            r = pygame.Rect(rect.x, y0, rect.w, rect.h)
        ui.blocker("drawer:bg", r)
        ui.rect(r, (*t["bg"], 245), ui.dp(20))
        if ui.dragging("drawer:bg") and ui.drag_axis == "y" and ui.py - ui.press_y > 0:
            ui.set_anim("drawer:amt", max(0.0, 1 - (ui.py - ui.press_y) / float(rect.h)))
        if ui.released and ui.active == "drawer:bg" and ui.moved and ui.py - ui.press_y > ui.dp(60):
            self.drawer = False
        pad = ui.dp(12)
        y = r.y + ui.dp(10)
        # handle
        pygame.draw.rect(ui.surf, t["text3"], (r.centerx - ui.dp(18), y - ui.dp(4), ui.dp(36), ui.dp(4)), border_radius=2)
        self.drawer_search, sub = ui.text_field("drawer:search", (r.x + pad, y + ui.dp(4), r.w - 2 * pad, ui.dp(40)),
                                                self.drawer_search, "Search apps, settings, notes, files")
        y += ui.dp(52)
        q = self.drawer_search.strip().lower()
        apps = [a for a in sh.visible_apps()]
        if q:
            apps = [a for a in apps if q in a.name.lower() or q in a.desc.lower()]
        else:
            # category chips
            x = r.x + pad
            from ..applications.registry import CATEGORIES
            cats = CATEGORIES + (["Favorites"] if sh.settings["apps.favorites"] else [])
            ch_h = ui.dp(30)
            off = ui.scroll_begin("drawer:cats", pygame.Rect(r.x + pad, y, r.w - 2 * pad, ch_h),
                                  sum(ui.chip_width(c) + ui.dp(6) for c in cats), axis="x")
            for c in cats:
                cw_ = ui.chip_width(c)
                if ui.chip("drawer:cat:" + c, (x - off, y, cw_, ch_h), c, self.drawer_cat == c):
                    self.drawer_cat = c
                    ui.scroll_reset("drawer:list")
                x += cw_ + ui.dp(6)
            ui.scroll_end("drawer:cats", sum(ui.chip_width(c) + ui.dp(6) for c in cats))
            y += ch_h + ui.dp(8)
            if self.drawer_cat == "Favorites":
                fav = set(sh.settings["apps.favorites"] or [])
                apps = [a for a in apps if a.id in fav]
            elif self.drawer_cat != "All":
                apps = [a for a in apps if a.category == self.drawer_cat]
        area = pygame.Rect(r.x + pad, y, r.w - 2 * pad, r.bottom - y - ui.dp(6))
        cols = max(4, min(10 if ui.m.tablet else 8, int(area.w / ui.dp(92 if ui.m.tablet else 78))))
        cell_h = ui.dp(96 if ui.m.tablet else 84 if not ui.m.compact else 74)
        rows = (len(apps) + cols - 1) // cols
        extra = self.search_results(q) if q else []
        res_h = len(extra) * ui.dp(44) + (ui.dp(30) if extra else 0)
        total = rows * cell_h + res_h
        off = ui.scroll_begin("drawer:list", area, total)
        cw = area.w / float(cols)
        isz = min(ui.dp(48), int(cw * 0.66))
        for i, a in enumerate(apps):
            c = pygame.Rect(int(area.x + (i % cols) * cw), area.y + (i // cols) * cell_h - off, int(cw), cell_h)
            if c.bottom < area.y or c.y > area.bottom:
                continue
            rid = "drawer:a:" + a.id
            ui.region(rid, c, focusable=True)
            img = ui.icons.app_icon(a.id, a.glyph, isz, shape)
            ir = img.get_rect(midtop=(c.centerx, c.y + ui.dp(8)))
            if ui.is_pressed(rid):
                ui.rect(c.inflate(-ui.dp(4), -ui.dp(4)), (*t["surface2"], 255), ui.dp(14))
            ui.surf.blit(img, ir)
            ui.label(a.name, c.centerx, ir.bottom + ui.dp(4), 11, t["text"], anchor="mt", maxw=c.w - 4)
            if ui.clicked(rid):
                self.drawer = False
                ui.focus = None
                sh.launch(a.id)
            elif ui.long_pressed(rid):
                fav = list(sh.settings["apps.favorites"] or [])
                sh.menu((ui.px, ui.py), [
                    ("Open", "chevron", lambda a=a: sh.launch(a.id)),
                    ("Add to home screen", "plus", lambda a=a: self.add_app(a.id)),
                    ("Add to dock", "pin", lambda a=a: self._add_dock(a.id)),
                    ("Remove from favorites" if a.id in fav else "Add to favorites", "star",
                     lambda a=a: self._toggle_fav(a.id)),
                    ("App info", "info", lambda a=a: sh.launch("appmanager", {"app": a.id})),
                    ("Hide app", "eye", lambda a=a: self._hide(a.id)),
                ], a.name)
        if extra:
            yy = area.y + rows * cell_h - off + ui.dp(4)
            ui.label("MORE RESULTS", area.x + ui.dp(4), yy + ui.dp(6), 11, t["accent"], True)
            yy += ui.dp(30)
            for j, (kind, label, data) in enumerate(extra):
                rr = pygame.Rect(area.x, yy + j * ui.dp(44), area.w, ui.dp(44))
                icon = {"setting": "gear", "note": "note", "contact": "contacts", "files": "folder"}[kind]
                if ui.row("drawer:res:%d" % j, rr, label, icon=icon):
                    self.drawer = False
                    ui.focus = None
                    if kind == "setting":
                        sh.launch("settings", {"page": data})
                    elif kind == "note":
                        sh.launch("notes", {"note": data})
                    elif kind == "contact":
                        sh.launch("contacts", {"contact": data})
                    else:
                        sh.launch("files", {"search": data})
        if not apps and not extra:
            ui.empty(area, "search", "No apps found")
        ui.scroll_end("drawer:list", total)
        if sub and apps:
            self.drawer = False
            ui.focus = None
            sh.launch(apps[0].id)

    def _toggle_fav(self, aid):
        s = self.shell.settings
        fav = list(s["apps.favorites"] or [])
        if aid in fav:
            fav.remove(aid)
        else:
            fav.append(aid)
        s.set("apps.favorites", fav)
