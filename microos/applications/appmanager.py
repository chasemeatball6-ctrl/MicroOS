"""MOS App Manager (Part 15).

* Native MicroOS apps: info, size, permissions, launch, force stop, restart,
  hide, favourite, crash log, uninstall (third-party only)
* Third-party native apps: install .mosapp packages (zip with manifest.json)
* Compatible Linux applications: search and install Debian packages through
  the privileged helper (command-line programs, run from Terminal).
  Android APKs are NOT supported - there is no Android runtime.
"""
import json
import os
import re
import shutil
import time
import zipfile

import pygame

from ..core import util, priv, paths
from ..database import db
from ..launcher.appbase import App as BaseApp
from ..launcher.dialogs import Confirm, Alert
from ..applications import registry
from ..settings.form import Form

PERM_TEXT = {"camera": "Camera", "internet": "Internet access", "audio": "Audio output"}


def app_size(a):
    if a.system:
        mod = a.module.replace(".", "/") + ".py"
        base = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        try:
            return os.path.getsize(os.path.join(base, mod))
        except OSError:
            return 0
    return util.dir_size(a.path) if a.path else 0


def install_mosapp(path):
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        if "manifest.json" not in names:
            raise ValueError("manifest.json missing")
        for n in names:
            if n.startswith("/") or ".." in n.split("/"):
                raise ValueError("unsafe path in package")
        m = json.loads(z.read("manifest.json").decode())
        aid = m.get("id", "")
        if not re.match(r"^[a-z][a-z0-9_]{2,31}$", aid):
            raise ValueError("invalid app id")
        if aid in {a.id for a in registry.BUILTIN}:
            raise ValueError("id clashes with a system app")
        mod = m.get("module", "main")
        if mod + ".py" not in names:
            raise ValueError("module %s.py missing" % mod)
        dest = os.path.join(registry.user_apps_dir(), aid)
        tmp = dest + ".new"
        shutil.rmtree(tmp, ignore_errors=True)
        os.makedirs(tmp)
        z.extractall(tmp)
        shutil.rmtree(dest, ignore_errors=True)
        os.rename(tmp, dest)
        return m


class App(BaseApp):
    def __init__(self, shell, info):
        super().__init__(shell, info)
        self.tab = "apps"
        self.sel = None
        self.q = ""
        self.pkg_q = ""
        self.pkg_task = None
        self.pkgs = []
        self.inst_task = None
        self.pending_install = None

    def open(self, intent=None):
        if intent:
            if intent.get("app"):
                self.sel = intent["app"]
            if intent.get("install"):
                self.pending_install = intent["install"]

    def back(self):
        if self.sel:
            self.sel = None
            return True
        return False

    def draw(self, ui, rect):
        t = ui.t
        if self.pending_install:
            p = self.pending_install
            self.pending_install = None
            self.shell.dialog(Confirm("Install %s?" % os.path.basename(p),
                                      "Third-party apps run with your user's permissions and can read your files. Only install "
                                      "apps you trust.", "Install", lambda: self._install(p)))
        if self.sel:
            return self.draw_detail(ui, rect)
        content, _ = self.header(ui, rect, "App Manager")
        tab = ui.segmented("am:tab", (content.x + ui.dp(8), content.y, content.w - ui.dp(16), ui.dp(34)),
                           [("apps", "Apps"), ("running", "Running"), ("linux", "Linux packages")], self.tab)
        self.tab = tab
        body = pygame.Rect(content.x, content.y + ui.dp(40), content.w, content.h - ui.dp(40))
        getattr(self, "d_" + self.tab)(ui, body)

    def d_apps(self, ui, body):
        t = ui.t
        self.q, _ = ui.text_field("am:q", (body.x + ui.dp(8), body.y, body.w - ui.dp(16), ui.dp(38)), self.q, "Search apps")
        f = Form(ui, pygame.Rect(body.x, body.y + ui.dp(44), body.w, body.h - ui.dp(44)), "am:list")
        apps = sorted(self.shell.apps_info.values(), key=lambda a: (not a.system, a.name.lower()))
        hidden = set(self.settings["apps.hidden"] or [])
        last_sys = None
        for a in apps:
            if self.q and self.q.lower() not in a.name.lower():
                continue
            if a.system != last_sys:
                last_sys = a.system
                f.section("MicroOS apps" if a.system else "Installed apps (third-party)")
            sub = a.category + (" · hidden" if a.id in hidden else "") + (" · running" if a.id in self.shell.apps else "")
            if f.row(a.name, sub, None, "chevron", app_icon=ui.icons.app_icon(a.id, a.glyph, ui.dp(34), self.settings["theme.icon_shape"])):
                self.sel = a.id
        f.section("Install")
        if f.row("Install a .mosapp package", "From Downloads or a USB drive", "plus"):
            self._pick_package()
        f.text("MicroOS runs its own native apps and command-line Linux programs. Android apps (APK) are not supported.")
        f.finish()

    def _pick_package(self):
        found = []
        for d in [paths.USER_DIRS["Downloads"]] + ([os.path.join(paths.MEDIA_DIR, x) for x in os.listdir(paths.MEDIA_DIR)]
                                                     if os.path.isdir(paths.MEDIA_DIR) else []):
            try:
                found += [os.path.join(d, n) for n in os.listdir(d) if n.endswith(".mosapp")]
            except OSError:
                pass
        if not found:
            self.shell.dialog(Alert("No packages found", "Copy a .mosapp file to Downloads or a USB drive."))
            return
        from ..launcher.dialogs import Choice
        self.shell.dialog(Choice("Choose package", [(p, os.path.basename(p)) for p in found], None,
                                 lambda p: setattr(self, "pending_install", p)))

    def _install(self, p):
        try:
            m = install_mosapp(p)
        except (ValueError, zipfile.BadZipFile, OSError) as e:
            self.shell.dialog(Alert("Install failed", str(e)))
            return
        self.shell.apps_info = {a.id: a for a in registry.discover()}
        self.toast("Installed %s" % m.get("name", m["id"]))
        self.sel = m["id"]

    def d_running(self, ui, body):
        f = Form(ui, body, "am:run")
        if not self.shell.apps:
            f.text("No apps are running.")
        for aid in list(self.shell.apps):
            a = self.shell.apps_info.get(aid)
            if not a:
                continue
            if f.row(a.name, "foreground" if aid == self.shell.fg else "background", None, "Stop",
                     app_icon=ui.icons.app_icon(a.id, a.glyph, ui.dp(34))):
                self.shell.close_app(aid)
        f.text("Apps are loaded only when opened. MicroOS keeps up to four apps in the background and closes the "
               "least recently used ones when memory runs low.")
        f.finish()

    def d_linux(self, ui, body):
        t = ui.t
        fr = pygame.Rect(body.x + ui.dp(8), body.y, body.w - ui.dp(100), ui.dp(38))
        self.pkg_q, sub = ui.text_field("am:pq", fr, self.pkg_q, "Search Debian packages")
        if ui.button("am:pgo", (fr.right + ui.dp(6), fr.y, ui.dp(78), fr.h), "Search") or sub:
            q = self.pkg_q.strip()
            if re.match(r"^[a-z0-9.+-]{2,40}$", q):
                self.pkg_task = util.Task(self._search, q)
            else:
                self.toast("Use letters, digits, . + -")
        f = Form(ui, pygame.Rect(body.x, fr.bottom + ui.dp(6), body.w, body.bottom - fr.bottom - ui.dp(6)), "am:pkgs")
        if self.pkg_task:
            if self.pkg_task.done:
                self.pkgs = self.pkg_task.result or []
                self.pkg_task = None
            else:
                f.custom(ui.dp(40), lambda r: ui.spinner(r.center, 10))
        if self.inst_task:
            if self.inst_task.done:
                ok, msg = self.inst_task.result or (False, self.inst_task.error)
                self.shell.dialog(Alert("Package installed" if ok else "Install failed", msg[-400:]))
                self.inst_task = None
            else:
                f.custom(ui.dp(40), lambda r: (ui.spinner((r.x + ui.dp(24), r.centery), 9),
                                               ui.label("Installing… (needs internet)", r.x + ui.dp(44), r.centery, 12, t["text2"], anchor="ml")))
        for name, desc in self.pkgs[:40]:
            if f.row(name, desc, "terminal", "Install"):
                self.shell.dialog(Confirm("Install %s?" % name, "%s\n\nDebian packages are installed system-wide with apt. "
                                          "Command-line programs run in MOS Terminal; graphical desktop programs (X11/Wayland) "
                                          "cannot be shown by MicroOS." % desc, "Install",
                                          lambda n=name: setattr(self, "inst_task", util.Task(self._apt, n))))
        installed = self._installed_extra()
        f.section("Installed through MicroOS")
        if not installed:
            f.text("None.")
        for n in installed:
            if f.row(n, "Linux package", "terminal", "Remove"):
                self.shell.dialog(Confirm("Remove %s?" % n, "", "Remove", lambda n=n: setattr(self, "inst_task", util.Task(self._apt, n, True)),
                                          danger=True))
        f.text("Package lists come from the Raspberry Pi OS repositories. Run 'Update system packages' in Update Center "
               "first if searches return nothing.")
        f.finish()

    def _search(self, q):
        rc, out, err = util.run(["apt-cache", "search", "--names-only", q], timeout=30)
        res = []
        for ln in out.splitlines():
            if " - " in ln:
                n, d = ln.split(" - ", 1)
                res.append((n.strip(), d.strip()))
        return sorted(res, key=lambda x: (not x[0].startswith(q), x[0]))

    def _apt(self, name, remove=False):
        rc, out, err = priv.call("apt-remove" if remove else "apt-install", name, timeout=1800)
        return rc == 0, (out + err).strip() or ("done" if rc == 0 else "failed")

    def _installed_extra(self):
        try:
            with open(os.path.join(paths.STATE_DIR, "user-packages.txt")) as f:
                return [l.strip() for l in f if l.strip()]
        except OSError:
            return []

    def draw_detail(self, ui, rect):
        t = ui.t
        a = self.shell.apps_info.get(self.sel)
        if not a:
            self.sel = None
            return
        content, _ = self.header(ui, rect, a.name)
        f = Form(ui, content, "am:det")

        def head(r):
            ui.surf.blit(ui.icons.app_icon(a.id, a.glyph, ui.dp(56), self.settings["theme.icon_shape"]), (r.x + ui.dp(12), r.y + ui.dp(6)))
            ui.label(a.name, r.x + ui.dp(80), r.y + ui.dp(12), 18, t["text"], True)
            ui.label("%s · version %s · %s" % (a.category, a.version, "MicroOS app" if a.system else "third-party"),
                     r.x + ui.dp(80), r.y + ui.dp(38), 12, t["text2"], maxw=r.w - ui.dp(90))
        f.custom(ui.dp(72), head)
        f.text(a.desc)
        running = a.id in self.shell.apps
        i = f.buttons([("Open", "filled"), ("Force stop" if running else "Stopped", "outline"), ("Restart", "tonal")])
        if i == 0:
            self.shell.launch(a.id)
        elif i == 1 and running:
            self.shell.close_app(a.id)
            self.toast("Stopped")
        elif i == 2:
            self.shell.close_app(a.id)
            self.shell.launch(a.id)
        f.section("Permissions")
        if not a.needs:
            f.text("This app needs no special permissions.")
        for n in a.needs:
            if n == "camera":
                f.toggle(self.settings, "camera.allowed", "Camera", "Shared by all camera apps", "camera")
            else:
                f.info(PERM_TEXT.get(n, n), "required")
        f.section("Storage")
        f.info("App size", util.human_size(app_size(a)))
        f.section("Options")
        s = self.settings
        hidden = list(s["apps.hidden"] or [])
        if f.row("Show in app drawer", None, "eye", "toggle", a.id not in hidden):
            if a.id in hidden:
                hidden.remove(a.id)
            else:
                hidden.append(a.id)
            s.set("apps.hidden", hidden)
        fav = list(s["apps.favorites"] or [])
        if f.row("Favourite", None, "star", "toggle", a.id in fav):
            fav.remove(a.id) if a.id in fav else fav.append(a.id)
            s.set("apps.favorites", fav)
        if f.row("Add to home screen", None, "plus"):
            self.shell.home.add_app(a.id)
        muted = set(s.get("notify.muted_apps", []) or [])
        if f.row("Notifications", None, "bell", "toggle", a.id not in muted):
            muted.symmetric_difference_update({a.id})
            s.set("notify.muted_apps", sorted(muted))
        crashes = db.q("SELECT * FROM crashes WHERE app=? ORDER BY ts DESC LIMIT 5", (a.id,))
        f.section("Crash information")
        if not crashes:
            f.text("No crashes recorded.")
        for c in crashes:
            if f.row(time.strftime("%d %b %Y %H:%M", time.localtime(c["ts"])), c["error"].strip().splitlines()[-1][:80], "warning"):
                self.shell.dialog(Alert("Crash report", c["error"][-1500:]))
        if crashes and f.row("Clear crash log", None, "trash"):
            db.x("DELETE FROM crashes WHERE app=?", (a.id,))
        if not a.system:
            f.section("Uninstall")
            if f.button("Uninstall", "danger"):
                self.shell.dialog(Confirm("Uninstall %s?" % a.name, "", "Uninstall", lambda: self._uninstall(a), danger=True))
        f.finish()

    def _uninstall(self, a):
        self.shell.close_app(a.id)
        shutil.rmtree(a.path, ignore_errors=True)
        self.shell.apps_info = {x.id: x for x in registry.discover()}
        self.sel = None
        self.toast("Uninstalled")
