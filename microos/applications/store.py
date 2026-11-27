"""MOS App Store: discover, install, update and remove apps.

Tabs: Discover (built-in catalog + optional online catalog), Installed,
Add your own (.mosapp files from Downloads / USB, and how to make one).
"""
import os

import pygame

from ..core import util, paths
from ..launcher.appbase import App as BaseApp
from ..launcher.dialogs import Confirm, Alert
from ..settings.form import Form
from ..store import catalog


class App(BaseApp):
    def __init__(self, shell, info):
        super().__init__(shell, info)
        self.tab = "discover"
        self.detail = None
        self.task = None
        self.task_label = ""
        self.online = None
        self.online_task = None
        self.refresh()

    def refresh(self):
        self.cat = catalog.list_catalog()
        self.inst = catalog.installed()
        self.files = catalog.local_packages()

    def open(self, intent=None):
        self.refresh()
        url = self.settings.get("store.catalog_url", "")
        if url and self.online is None and self.online_task is None:
            self.online_task = util.Task(catalog.fetch_online, url)
        if intent and intent.get("install"):
            self.tab = "own"

    def resume(self):
        self.refresh()

    def back(self):
        if self.detail:
            self.detail = None
            return True
        return False

    # ------------------------------------------------------------------
    def status(self, m):
        aid = m.get("id")
        if aid in self.inst:
            if catalog.vtuple(m.get("version", "1")) > catalog.vtuple(self.inst[aid].get("version", "1")):
                return "update"
            return "installed"
        return "available"

    def run(self, label, fn, *a):
        self.task_label = label
        self.task = util.Task(fn, *a)

    def install(self, m):
        src = m.get("_source")
        if src == "catalog":
            self.run("Installing %s" % m["name"], catalog.install_folder, m["_path"])
        elif src == "online":
            self.run("Downloading %s" % m["name"], catalog.install_online, m)
        else:
            def go():
                self.run("Installing %s" % m.get("name", ""), catalog.install_package, m["_path"])
            self.shell.dialog(Confirm("Install %s?" % m.get("name", "this app"),
                                      "Apps from files are not checked by the MicroOS Team. They run with your user's "
                                      "permissions and can read your files. Only install apps you trust.", "Install", go))

    def remove(self, m):
        def go():
            self.shell.close_app(m["id"])
            catalog.uninstall(m["id"])
            self.shell.reload_apps()
            self.refresh()
            self.toast("%s removed" % m["name"])
        self.shell.dialog(Confirm("Remove %s?" % m["name"], "The app and its data are deleted.", "Remove", go, danger=True))

    def _task_done(self):
        tk = self.task
        self.task = None
        if tk.error:
            self.shell.dialog(Alert("Could not install", tk.error))
            return
        m = tk.result
        self.shell.reload_apps()
        self.shell.home.add_app(m["id"]) if m["id"] not in self._on_home() else None
        self.refresh()
        self.toast("%s installed - it's on your home screen" % m["name"])
        self.shell.notifications.post("store", "App installed", m["name"], 0)

    def _on_home(self):
        ids = set()
        for page in self.shell.home.layout["pages"]:
            for it in page:
                if it["t"] == "app":
                    ids.add(it["id"])
                elif it["t"] == "folder":
                    ids |= set(it.get("apps", []))
        return ids

    # ------------------------------------------------------------------
    def draw(self, ui, rect):
        if self.task and self.task.done:
            self._task_done()
        if self.online_task and self.online_task.done:
            self.online = self.online_task.result or []
            if self.online_task.error:
                self.toast("Online catalog unavailable")
            self.online_task = None
        if self.detail:
            return self.draw_detail(ui, rect)
        content, act = self.header(ui, rect, "App Store", [("refresh", "refresh")])
        if act == "refresh":
            self.refresh()
            url = self.settings.get("store.catalog_url", "")
            if url:
                self.online_task = util.Task(catalog.fetch_online, url)
        self.tab = ui.segmented("store:tab", (content.x + ui.dp(8), content.y, content.w - ui.dp(16), ui.dp(34)),
                                [("discover", "Discover"), ("installed", "Installed (%d)" % len(self.inst)),
                                 ("own", "Add your own")], self.tab)
        body = pygame.Rect(content.x, content.y + ui.dp(40), content.w, content.h - ui.dp(40))
        if self.task:
            ui.progress(pygame.Rect(body.x, body.y, body.w, ui.dp(3)), None)
        getattr(self, "d_" + self.tab)(ui, body)

    def _card(self, f, ui, m, show_desc=True):
        st = self.status(m)
        trailing = {"installed": "Open", "update": "Update", "available": "Get"}[st]
        icon = ui.icons.app_icon(m.get("id", "x"), m.get("glyph", "apps"), ui.dp(40), self.settings["theme.icon_shape"])
        sub = "%s · %s" % (m.get("category", "Apps"), m.get("tagline") or m.get("description", ""))
        if f.row(m.get("name", "?"), sub, None, trailing, app_icon=icon, h=ui.dp(60)):
            self.detail = m

    def d_discover(self, ui, body):
        t = ui.t
        f = Form(ui, body, "store:disc")
        feat = next((m for m in self.cat if m.get("featured")), None)
        if feat:
            def banner(r):
                card = r.inflate(-ui.dp(8), -ui.dp(4))
                ui.region("store:feat", card, focusable=True)
                ui.rect(card, (*t["accent_dim"], 255), ui.dp(18))
                ui.surf.blit(ui.icons.app_icon(feat["id"], feat.get("glyph", "apps"), ui.dp(56), self.settings["theme.icon_shape"]),
                             (card.x + ui.dp(14), card.centery - ui.dp(28)))
                x = card.x + ui.dp(84)
                ui.label("FEATURED", x, card.y + ui.dp(12), 10, (220, 225, 255), True)
                ui.label(feat["name"], x, card.y + ui.dp(28), 18, (255, 255, 255), True, maxw=card.right - x - ui.dp(10))
                ui.label(feat.get("tagline", ""), x, card.y + ui.dp(54), 12, (225, 228, 245), maxw=card.right - x - ui.dp(10))
                if ui.clicked("store:feat"):
                    self.detail = feat
            f.custom(ui.dp(96), banner)
        cats = []
        for m in self.cat:
            if m.get("category") not in cats:
                cats.append(m.get("category"))
        for c in cats:
            f.section(c or "Apps")
            for m in self.cat:
                if m.get("category") == c:
                    self._card(f, ui, m)
        if self.online:
            f.section("Online catalog")
            for m in self.online:
                self._card(f, ui, m)
        elif self.online_task:
            f.custom(ui.dp(40), lambda r: ui.spinner(r.center, 10))
        f.section("More apps")
        f.text("Want something else? Command-line Linux programs (htop, nano, python tools…) can be installed "
               "in App Manager → Linux packages. You can also install your own MicroOS apps from files.")
        if f.row("Linux packages", "Debian/Raspberry Pi OS command-line programs", "terminal"):
            self.shell.launch("appmanager")
        f.finish()

    def d_installed(self, ui, body):
        f = Form(ui, body, "store:inst")
        if not self.inst:
            f.text("No apps installed from the Store yet. Have a look at Discover.")
        cat_by_id = {m["id"]: m for m in self.cat + (self.online or [])}
        for aid, m in sorted(self.inst.items(), key=lambda kv: kv[1].get("name", "")):
            src = cat_by_id.get(aid)
            mm = dict(src or m)
            mm.setdefault("_source", "installed")
            self._card(f, ui, mm)
        f.finish()

    def d_own(self, ui, body):
        t = ui.t
        f = Form(ui, body, "store:own")
        f.section("App files found")
        if not self.files:
            f.text("No .mosapp files in Downloads, Documents or on a USB drive.")
        for m in self.files:
            ok = m.get("id") != "?"
            if f.row(m.get("name", "?"), os.path.basename(m["_path"]) + ("" if ok else " · invalid"), "zip",
                     "Install" if ok else None, enabled=ok):
                self.install(m)
        if f.row("Rescan", None, "refresh"):
            self.refresh()
        f.section("Put your own programs on MicroOS")
        f.text("1. Make an app: a folder with manifest.json and main.py (see docs/app_development.md, or copy one of "
               "the Store apps as a template).")
        f.text("2. Zip the folder's contents and rename it to name.mosapp (or run build/make_mosapp.sh).")
        f.text("3. Copy it to a USB drive, or upload it from your PC: open File Sharing on the Pi, then the address it "
               "shows in your PC's browser, and upload into Downloads.")
        f.text("4. Tap Rescan above, then Install. The app appears on your home screen.")
        if f.row("Open File Sharing", "Upload files from your PC's browser", "filesharing"):
            self.shell.launch("filesharing")
        f.section("Online catalog (optional)")
        url = self.settings.get("store.catalog_url", "")
        if f.row("Catalog address", url or "Not set", "link"):
            self.shell.prompt("Online catalog URL", url, self._set_url, placeholder="https://…/catalog.json")
        f.finish()

    def _set_url(self, v):
        v = v.strip()
        if v and not v.startswith("https://"):
            self.toast("The address must start with https://")
            return
        self.settings.set("store.catalog_url", v)
        self.online = None
        if v:
            self.online_task = util.Task(catalog.fetch_online, v)

    def draw_detail(self, ui, rect):
        t = ui.t
        m = self.detail
        content, _ = self.header(ui, rect, m.get("name", ""))
        f = Form(ui, content, "store:det")
        st = self.status(m)

        def head(r):
            ui.surf.blit(ui.icons.app_icon(m["id"], m.get("glyph", "apps"), ui.dp(64), self.settings["theme.icon_shape"]),
                         (r.x + ui.dp(12), r.y + ui.dp(6)))
            x = r.x + ui.dp(90)
            ui.label(m.get("name", ""), x, r.y + ui.dp(10), 20, t["text"], True, maxw=r.right - x)
            ui.label("%s · version %s · %s" % (m.get("category", "Apps"), m.get("version", "1.0"), m.get("author", "unknown")),
                     x, r.y + ui.dp(40), 12, t["text2"], maxw=r.right - x)
        f.custom(ui.dp(80), head)
        if self.task:
            f.custom(ui.dp(40), lambda r: (ui.spinner((r.x + ui.dp(24), r.centery), 9),
                                           ui.label(self.task_label + "…", r.x + ui.dp(44), r.centery, 13, t["text2"], anchor="ml")))
        elif st == "installed":
            i = f.buttons([("Open", "filled"), ("Remove", "outline")])
            if i == 0:
                self.shell.launch(m["id"])
            elif i == 1:
                self.remove(m)
        elif st == "update":
            i = f.buttons([("Update", "filled"), ("Open", "tonal")])
            if i == 0:
                self.install(m)
            elif i == 1:
                self.shell.launch(m["id"])
        else:
            if f.button("Install", "filled", icon="download"):
                self.install(m)
        f.section("About this app")
        f.text(m.get("description", ""), 13, t["text"])
        if m.get("how_to"):
            f.section("How to use")
            for step in m["how_to"]:
                f.text("• " + step)
        f.section("Information")
        needs = m.get("needs", [])
        f.info("Needs", ", ".join({"internet": "Internet", "camera": "Camera", "network": "Local network",
                                    "audio": "Audio"}.get(n, n) for n in needs) or "Nothing special")
        f.info("Source", {"catalog": "MicroOS catalog (included)", "online": "Online catalog", "file": "File",
                          "installed": "Installed app"}.get(m.get("_source"), "-"))
        if m.get("_source") == "catalog" and m.get("_path"):
            f.info("Size", util.human_size(util.dir_size(m["_path"])))
        f.finish()
