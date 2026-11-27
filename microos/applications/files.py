"""MOS Files (Part 12): browse, search, preview, create, rename, copy, cut,
paste, move, delete, USB drives with safe removal, storage summary.
Critical system paths are protected from deletion and renaming."""
import os
import shutil
import stat
import time

import pygame

from ..core import paths, util, clipboard
from ..launcher.appbase import App as BaseApp
from ..launcher.dialogs import Confirm, Alert, Prompt, Choice, Custom
from ..settings.form import Form
from ..storage import storage

IMAGE = (".png", ".jpg", ".jpeg", ".bmp", ".gif", ".webp")
AUDIO = (".mp3", ".ogg", ".wav", ".flac", ".m4a", ".opus")
VIDEO = (".mp4", ".mkv", ".avi", ".webm", ".mov", ".m4v")
TEXT = (".txt", ".md", ".py", ".sh", ".json", ".cfg", ".conf", ".ini", ".log", ".csv", ".html", ".xml", ".yaml", ".yml")


def icon_for(name, is_dir):
    if is_dir:
        return "folder"
    n = name.lower()
    if n.endswith(IMAGE):
        return "image"
    if n.endswith(AUDIO):
        return "music"
    if n.endswith(VIDEO):
        return "video"
    if n.endswith(TEXT):
        return "text_file"
    if n.endswith((".zip", ".tar", ".gz", ".xz", ".mosapp", ".mosupd")):
        return "zip"
    return "file"


class App(BaseApp):
    def __init__(self, shell, info):
        super().__init__(shell, info)
        self.cwd = None                 # None = locations screen
        self.entries = []
        self.sel = set()
        self.clip = None                # ("copy"|"cut", [paths])
        self.grid = None
        self.sort = "name"
        self.hidden = False
        self.search = None
        self.results = None
        self.search_task = None
        self.op = None
        self.history = []
        self.usb = []
        self.usb_task = None

    def open(self, intent=None):
        if intent:
            if intent.get("search"):
                self.go(paths.HOME)
                self.search = intent["search"]
                self._run_search()
            elif intent.get("path"):
                self.go(intent["path"])

    # navigation -------------------------------------------------------------
    def go(self, path, push=True):
        if push and self.cwd is not None:
            self.history.append(self.cwd)
        self.cwd = path
        self.sel.clear()
        self.search = None
        self.results = None
        self.refresh()
        self.shell.ui.scroll_reset("files:list")

    def refresh(self):
        if self.cwd is None:
            return
        out = []
        try:
            with os.scandir(self.cwd) as it:
                for e in it:
                    if not self.hidden and e.name.startswith("."):
                        continue
                    try:
                        st = e.stat(follow_symlinks=True)
                        isdir = stat.S_ISDIR(st.st_mode)
                        out.append((e.name, isdir, st.st_size if not isdir else 0, st.st_mtime))
                    except OSError:
                        out.append((e.name, False, 0, 0))
        except OSError as ex:
            self.toast("Cannot open folder: %s" % ex.strerror)
        key = {"name": lambda x: (not x[1], x[0].lower()), "date": lambda x: (not x[1], -x[3]),
               "size": lambda x: (not x[1], -x[2])}[self.sort]
        self.entries = sorted(out, key=key)

    def back(self):
        if self.sel:
            self.sel.clear()
            return True
        if self.search is not None:
            self.search = None
            self.results = None
            return True
        if self.cwd is not None:
            self.cwd = self.history.pop() if self.history else None
            self.refresh()
            return True
        return False

    # drawing -------------------------------------------------------------------
    def draw(self, ui, rect):
        if self.grid is None:
            self.grid = ui.m.two_pane
        if self.op and self.op.done:
            if self.op.error:
                self.shell.dialog(Alert("Operation failed", self.op.error))
            elif self.op.result:
                self.toast(self.op.result)
            self.op = None
            self.refresh()
        if self.cwd is None:
            self.draw_locations(ui, rect)
        else:
            self.draw_dir(ui, rect)

    def draw_locations(self, ui, rect):
        content, act = self.header(ui, rect, "Files", [("search", "search")])
        if act == "search":
            self.go(paths.HOME)
            self.search = ""
        if self.usb_task is None or (self.usb_task.done and ui.now - self.usb_task.started > 4):
            self.usb_task = util.Task(storage.usb_partitions)
        usb = (self.usb_task.result or []) if self.usb_task.done else self.usb
        self.usb = usb
        f = Form(ui, content, "files:loc")
        u = storage.usage("/")

        def bar(r):
            frac = u["used"] / float(u["total"]) if u["total"] else 0
            ui.card(r.inflate(-ui.dp(8), 0), ui.t["surface"])
            ui.icon("sdcard", (r.x + ui.dp(28), r.centery), 22, ui.t["accent"])
            ui.label("SD card", r.x + ui.dp(50), r.y + ui.dp(10), 14, ui.t["text"], True)
            ui.label("%s free of %s" % (util.human_size(u["free"]), util.human_size(u["total"])), r.right - ui.dp(16),
                     r.y + ui.dp(10), 12, ui.t["text2"], anchor="tr")
            ui.progress(pygame.Rect(r.x + ui.dp(50), r.bottom - ui.dp(16), r.w - ui.dp(66), ui.dp(6)), frac,
                        ui.t["danger"] if frac > 0.9 else ui.t["accent"])
        f.custom(ui.dp(58), bar)
        f.section("Locations")
        icons = {"Downloads": "download", "Pictures": "image", "Videos": "video", "Music": "music",
                 "Documents": "text_file", "Backups": "backup"}
        if f.row("Home", paths.HOME, "folder"):
            self.go(paths.HOME)
        for name, d in paths.USER_DIRS.items():
            if f.row(name, None, icons.get(name, "folder")):
                os.makedirs(d, exist_ok=True)
                self.go(d)
        f.section("USB drives")
        if not usb:
            f.text("No USB storage connected. Plug in a USB drive (through an OTG adapter) and it appears here.")
        for p in usb:
            sub = "%s · %s · %s" % (util.human_size(p["size"]), p["fstype"], p["mount"] or "not mounted")
            if f.row(p["label"], sub, "usb", "chevron"):
                if p["mount"]:
                    self.go(p["mount"])
                else:
                    ok, msg = storage.mount(p["name"])
                    self.usb_task = None
                    self.toast("Mounted" if ok else "Mount failed: %s" % msg)
            if p["mount"] and f.row("Safely remove %s" % p["label"], None, "eject"):
                self._eject(p)
        f.section("System")
        if f.row("Root filesystem", "Browse read-only system files", "sdcard"):
            self.go("/")
        f.finish()

    def _eject(self, p):
        def run():
            ok, msg = storage.eject(p["disk"])
            return ("Safe to remove %s" % p["label"]) if ok else ("Could not eject: %s" % msg)
        self.op = util.Task(run)
        self.usb_task = None

    def draw_dir(self, ui, rect):
        t = ui.t
        title = os.path.basename(self.cwd.rstrip("/")) or "/"
        if self.sel:
            actions = [("copy", "copy"), ("cut", "cut"), ("delete", "trash"), ("more", "menu")]
            content, act = self.header(ui, rect, "%d selected" % len(self.sel), actions)
        else:
            actions = [("search", "search"), ("view", "list" if self.grid else "grid"), ("more", "menu")]
            if self.clip:
                actions.insert(0, ("paste", "paste"))
            content, act = self.header(ui, rect, title, actions, subtitle=self.cwd if not ui.m.compact else None)
        if act:
            self._action(act, ui)
        if self.search is not None:
            sr = pygame.Rect(content.x + ui.dp(8), content.y + ui.dp(2), content.w - ui.dp(16), ui.dp(40))
            q, sub = ui.text_field("files:q", sr, self.search, "Search in this folder and below")
            if q != self.search:
                self.search = q
            if sub:
                self._run_search()
            content = pygame.Rect(content.x, content.y + ui.dp(46), content.w, content.h - ui.dp(46))
        if self.search_task is not None:
            if self.search_task.done:
                self.results = self.search_task.result or []
                self.search_task = None
            else:
                ui.spinner((content.centerx, content.y + ui.dp(30)))
                return
        if self.op is not None:
            ui.progress(pygame.Rect(content.x, content.y, content.w, ui.dp(3)), None)
        items = self.results if self.results is not None else [(os.path.join(self.cwd, n), d, s, m) for n, d, s, m in self.entries]
        if not items:
            ui.empty(content, "folder", "No results" if self.results is not None else "This folder is empty")
            self._folder_gestures(ui, content)
            return
        if self.grid and self.results is None:
            self._draw_grid(ui, content, items)
        else:
            self._draw_list(ui, content, items)

    def _folder_gestures(self, ui, content):
        ui.region("files:empty", content)
        if ui.long_pressed("files:empty"):
            self._folder_menu((ui.px, ui.py))

    def _draw_list(self, ui, content, items):
        t = ui.t
        rh = ui.dp(52)
        off = ui.scroll_begin("files:list", content, len(items) * rh + ui.dp(8))
        first = max(0, off // rh)
        for i in range(first, min(len(items), first + content.h // rh + 2)):
            path, isdir, size, mtime = items[i]
            name = os.path.basename(path) if self.results is None else os.path.relpath(path, self.cwd)
            r = pygame.Rect(content.x + ui.dp(4), content.y + i * rh - off, content.w - ui.dp(8), rh)
            sub = time.strftime("%d %b %Y %H:%M", time.localtime(mtime)) + ("" if isdir else " · " + util.human_size(size))
            sel = path in self.sel
            if sel:
                pygame.draw.rect(ui.surf, t["accent_soft"], r, border_radius=ui.dp(10))
            self._item(ui, "files:r:%d" % i, r, path, isdir,
                       lambda rid=None, r=r, name=name, sub=sub, isdir=isdir, sel=sel, path=path:
                       ui.row("files:r:%s" % path, r, name, sub, icon_for(name, isdir), trailing="check" if self.sel else None,
                              value=sel))
        ui.scroll_end("files:list", len(items) * rh + ui.dp(8))

    def _draw_grid(self, ui, content, items):
        t = ui.t
        cols = max(3, int(content.w // ui.dp(96)))
        cw = content.w / float(cols)
        ch = ui.dp(96)
        rows = (len(items) + cols - 1) // cols
        off = ui.scroll_begin("files:list", content, rows * ch + ui.dp(8))
        for i, (path, isdir, size, mtime) in enumerate(items):
            r = pygame.Rect(int(content.x + (i % cols) * cw), content.y + (i // cols) * ch - off, int(cw), ch)
            if r.bottom < content.y or r.y > content.bottom:
                continue
            name = os.path.basename(path)
            rid = "files:r:%s" % path

            def draw_cell(r=r, name=name, isdir=isdir, path=path, rid=rid):
                ui.region(rid, r, focusable=True)
                sel = path in self.sel
                if sel or ui.is_pressed(rid):
                    pygame.draw.rect(ui.surf, t["accent_soft"] if sel else t["surface2"], r.inflate(-4, -4), border_radius=ui.dp(12))
                thumb = self._thumb(ui, path) if name.lower().endswith(IMAGE) else None
                if thumb:
                    ui.surf.blit(thumb, thumb.get_rect(center=(r.centerx, r.y + ui.dp(36))))
                else:
                    ui.icon(icon_for(name, isdir), (r.centerx, r.y + ui.dp(36)), 40,
                            t["accent"] if isdir else t["text2"], 1.6)
                ui.label(name, r.centerx, r.y + ui.dp(66), 11, t["text"], anchor="mt", maxw=r.w - ui.dp(8))
                return ui.clicked(rid)
            self._item(ui, rid, r, path, isdir, draw_cell)
        ui.scroll_end("files:list", rows * ch + ui.dp(8))

    def _thumb(self, ui, path):
        cache = self.__dict__.setdefault("_thumbs", {})
        if path in cache:
            return cache[path]
        if len(cache) > 60:
            cache.clear()
        try:
            if os.path.getsize(path) > 8 * 1024 * 1024:
                cache[path] = None
                return None
            img = pygame.image.load(path)
            iw, ih = img.get_size()
            s = ui.dp(52) / float(max(iw, ih))
            cache[path] = pygame.transform.smoothscale(img, (max(1, int(iw * s)), max(1, int(ih * s))))
        except (pygame.error, OSError):
            cache[path] = None
        return cache[path]

    def _item(self, ui, rid, r, path, isdir, draw_fn):
        clicked = draw_fn()
        real_id = "files:r:%s" % path
        if ui.long_pressed(real_id):
            if self.sel:
                self._item_menu(path, isdir, (ui.px, ui.py))
            else:
                self.sel.add(path)
        elif clicked:
            if self.sel:
                self.sel.symmetric_difference_update({path})
            elif isdir:
                self.go(path)
            else:
                self.open_file(path)

    # actions -------------------------------------------------------------------
    def open_file(self, path):
        n = path.lower()
        sh = self.shell
        if n.endswith(IMAGE):
            sh.launch("gallery", {"open": path})
        elif n.endswith(AUDIO):
            sh.launch("music", {"open": path})
        elif n.endswith(VIDEO):
            sh.launch("video", {"open": path})
        elif n.endswith(".mosapp"):
            sh.launch("appmanager", {"install": path})
        elif n.endswith(".mosupd"):
            sh.launch("updates", {"install": path})
        elif n.endswith(TEXT) or self._looks_text(path):
            sh.launch("texteditor", {"open": path})
        else:
            self._info(path)

    @staticmethod
    def _looks_text(path):
        try:
            with open(path, "rb") as f:
                b = f.read(1024)
            return b"\0" not in b and len(b) > 0
        except OSError:
            return False

    def _info(self, path):
        try:
            st = os.stat(path)
        except OSError as e:
            self.toast(str(e))
            return
        isdir = os.path.isdir(path)
        size = util.dir_size(path) if isdir else st.st_size
        msg = "%s\n\nSize: %s\nModified: %s\nPermissions: %s%s" % (
            path, util.human_size(size), time.strftime("%d %b %Y %H:%M", time.localtime(st.st_mtime)),
            stat.filemode(st.st_mode), "\nProtected system location" if storage.is_protected(path) else "")
        self.shell.dialog(Alert(os.path.basename(path) or path, msg))

    def _item_menu(self, path, isdir, pos):
        items = [("Open", "chevron", lambda: self.go(path) if isdir else self.open_file(path)),
                 ("Rename", "edit", lambda: self._rename(path)),
                 ("Copy", "copy", lambda: self._set_clip("copy", [path])),
                 ("Cut", "cut", lambda: self._set_clip("cut", [path])),
                 ("Delete", "trash", lambda: self._delete([path])),
                 ("Copy path", "link", lambda: (clipboard.copy(path), self.toast("Path copied"))),
                 ("Properties", "info", lambda: self._info(path))]
        if path.lower().endswith(IMAGE):
            items.insert(1, ("Set as wallpaper", "image", lambda: (self.settings.set("theme.wallpaper", "file:" + path),
                                                                   self.toast("Wallpaper set"))))
        self.shell.menu(pos, items, os.path.basename(path))

    def _folder_menu(self, pos):
        self.shell.menu(pos, [("New folder", "folder_add", self._mkdir), ("New text file", "text_file", self._mkfile),
                              ("Paste", "paste", self._paste) if self.clip else False,
                              ("Sort: " + self.sort, "sort", self._cycle_sort),
                              ("Hide hidden files" if self.hidden else "Show hidden files", "eye", self._toggle_hidden),
                              ("Folder info", "info", lambda: self._info(self.cwd))], os.path.basename(self.cwd) or "/")

    def _action(self, act, ui):
        if act == "search":
            self.search = ""
            ui.focus = "files:q"
        elif act == "view":
            self.grid = not self.grid
        elif act == "more":
            if self.sel:
                paths_ = list(self.sel)
                self.shell.menu((ui.px, ui.py), [
                    ("Select all", "check", lambda: self.sel.update(os.path.join(self.cwd, e[0]) for e in self.entries)),
                    ("Rename", "edit", lambda: self._rename(paths_[0])) if len(paths_) == 1 else False,
                    ("Properties", "info", lambda: self._info(paths_[0])) if len(paths_) == 1 else False,
                    ("Clear selection", "close", self.sel.clear)])
            else:
                self._folder_menu((ui.px, ui.py))
        elif act == "paste":
            self._paste()
        elif act in ("copy", "cut"):
            self._set_clip(act, list(self.sel))
            self.sel.clear()
        elif act == "delete":
            self._delete(list(self.sel))

    def _cycle_sort(self):
        self.sort = {"name": "date", "date": "size", "size": "name"}[self.sort]
        self.refresh()

    def _toggle_hidden(self):
        self.hidden = not self.hidden
        self.refresh()

    def _set_clip(self, mode, items):
        self.clip = (mode, items)
        self.toast("%d item(s) %s - open a folder and tap Paste" % (len(items), "copied" if mode == "copy" else "cut"))

    def _mkdir(self):
        def mk(name):
            name = name.strip().replace("/", "_")
            if not name:
                return
            try:
                os.makedirs(os.path.join(self.cwd, name))
            except OSError as e:
                self.toast("Cannot create folder: %s" % e.strerror)
            self.refresh()
        self.shell.prompt("New folder", "", mk, placeholder="Folder name")

    def _mkfile(self):
        def mk(name):
            name = name.strip().replace("/", "_") or "untitled.txt"
            p = os.path.join(self.cwd, name)
            try:
                if not os.path.exists(p):
                    open(p, "w").close()
            except OSError as e:
                self.toast(e.strerror)
                return
            self.refresh()
            self.shell.launch("texteditor", {"open": p})
        self.shell.prompt("New text file", "untitled.txt", mk)

    def _rename(self, path):
        if storage.is_protected(path):
            self.shell.dialog(Alert("Protected", "This is a system location and cannot be renamed."))
            return

        def rn(name):
            name = name.strip().replace("/", "_")
            if not name:
                return
            dst = os.path.join(os.path.dirname(path), name)
            if os.path.exists(dst):
                self.toast("A file with that name already exists")
                return
            try:
                os.rename(path, dst)
            except OSError as e:
                self.toast("Rename failed: %s" % e.strerror)
            self.sel.discard(path)
            self.refresh()
        self.shell.prompt("Rename", os.path.basename(path), rn)

    def _delete(self, items):
        prot = [p for p in items if storage.is_protected(p)]
        if prot:
            self.shell.dialog(Alert("Protected", "System locations cannot be deleted:\n" + "\n".join(prot[:5])))
            return

        def run():
            n = 0
            for p in items:
                if os.path.isdir(p) and not os.path.islink(p):
                    shutil.rmtree(p)
                else:
                    os.remove(p)
                n += 1
            return "Deleted %d item(s)" % n
        self.shell.dialog(Confirm("Delete %d item(s)?" % len(items), "\n".join(os.path.basename(p) for p in items[:6]) +
                                  ("\n…" if len(items) > 6 else ""), "Delete",
                                  lambda: (setattr(self, "op", util.Task(run)), self.sel.clear()), danger=True))

    def _paste(self):
        if not self.clip:
            return
        mode, items = self.clip
        dest = self.cwd
        if mode == "cut" and any(storage.is_protected(p) for p in items):
            self.shell.dialog(Alert("Protected", "System locations cannot be moved."))
            return
        if storage.is_protected(dest) and not dest.startswith(paths.HOME):
            self.shell.dialog(Alert("Read-only location", "Files can't be pasted into system folders."))
            return

        def run():
            n = 0
            for src in items:
                base = os.path.basename(src.rstrip("/"))
                dst = os.path.join(dest, base)
                k = 1
                while os.path.exists(dst):
                    root, ext = os.path.splitext(base)
                    dst = os.path.join(dest, "%s (%d)%s" % (root, k, ext))
                    k += 1
                if os.path.realpath(dest).startswith(os.path.realpath(src) + os.sep):
                    raise OSError("Cannot copy a folder into itself")
                if mode == "cut":
                    shutil.move(src, dst)
                elif os.path.isdir(src):
                    shutil.copytree(src, dst, symlinks=True)
                else:
                    shutil.copy2(src, dst)
                n += 1
            return "%s %d item(s)" % ("Moved" if mode == "cut" else "Copied", n)
        self.op = util.Task(run)
        if mode == "cut":
            self.clip = None

    def _run_search(self):
        q = (self.search or "").lower().strip()
        root = self.cwd or paths.HOME
        if not q:
            self.results = None
            return

        def run():
            res = []
            for dirpath, dirs, files in os.walk(root, onerror=lambda e: None):
                dirs[:] = [d for d in dirs if not d.startswith(".")]
                for n in dirs + files:
                    if q in n.lower():
                        p = os.path.join(dirpath, n)
                        try:
                            st = os.stat(p)
                        except OSError:
                            continue
                        res.append((p, os.path.isdir(p), st.st_size, st.st_mtime))
                        if len(res) >= 300:
                            return res
            return res
        self.search_task = util.Task(run)
