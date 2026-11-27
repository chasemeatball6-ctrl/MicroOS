"""MOS Update Center (Part 16): current/available version, check an update
index (if a server is configured), download with checksum, verify the
signature, install, progress, history, restart, rollback.  Packages can
also be installed offline from a USB drive or Downloads (.mosupd)."""
import json
import os
import shutil
import time
import urllib.request

import pygame

from .. import VERSION, VERSION_NAME
from ..core import paths, util, priv
from ..launcher.appbase import App as BaseApp
from ..launcher.dialogs import Confirm, Alert
from ..settings.form import Form
from ..updates import package


def check(url):
    req = urllib.request.Request(url, headers={"User-Agent": "MicroOS-Update/1.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        idx = json.loads(r.read().decode())
    best = None
    for v in idx.get("versions", []):
        if package.vtuple(v["version"]) > package.vtuple(VERSION) and (not best or package.vtuple(v["version"]) > package.vtuple(best["version"])):
            best = v
    return best


def download(entry, progress):
    os.makedirs(paths.USER_DIRS["Downloads"], exist_ok=True)
    dest = os.path.join(paths.USER_DIRS["Downloads"], "MicroOS-%s.mosupd" % entry["version"])
    req = urllib.request.Request(entry["url"], headers={"User-Agent": "MicroOS-Update/1.0"})
    with urllib.request.urlopen(req, timeout=30) as r, open(dest + ".part", "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        got = 0
        while True:
            b = r.read(65536)
            if not b:
                break
            f.write(b)
            got += len(b)
            progress[0] = got / float(total) if total else None
            util.wake()
    if entry.get("sha256") and util.sha256_file(dest + ".part") != entry["sha256"]:
        os.remove(dest + ".part")
        raise package.UpdateError("downloaded file is corrupt (checksum mismatch)")
    os.replace(dest + ".part", dest)
    return dest


class App(BaseApp):
    def __init__(self, shell, info):
        super().__init__(shell, info)
        self.task = None
        self.stage = None
        self.available = None
        self.progress = [0.0]
        self.local = []
        self.scan_local()

    def open(self, intent=None):
        if intent and intent.get("install"):
            self.verify_local(intent["install"])

    def scan_local(self):
        found = []
        roots = [paths.USER_DIRS["Downloads"]] + package_dirs()
        for r in roots:
            try:
                for fn in os.listdir(r):
                    if fn.endswith(".mosupd"):
                        found.append(os.path.join(r, fn))
            except OSError:
                pass
        self.local = found

    def verify_local(self, path):
        def run():
            man, work = package.inspect(path)
            shutil.rmtree(work, ignore_errors=True)
            return man, path
        self.stage = "verifying"
        self.task = util.Task(run)

    def draw(self, ui, rect):
        t = ui.t
        s = self.settings
        content, act = self.header(ui, rect, "Update Center")
        if self.task and self.task.done:
            self._task_done()
        f = Form(ui, content, "upd:form")

        def hero(r):
            ui.icon("update", (r.x + ui.dp(36), r.centery), 40, t["accent"])
            ui.label(VERSION_NAME, r.x + ui.dp(70), r.centery - ui.dp(2), 20, t["text"], True, anchor="bl")
            sub = {"checking": "Checking for updates…", "downloading": "Downloading…", "verifying": "Verifying signature and checksums…",
                   "installing": "Installing - do not remove power"}.get(self.stage, "Version %s installed" % VERSION)
            ui.label(sub, r.x + ui.dp(70), r.centery + ui.dp(2), 12, t["text2"], anchor="tl", maxw=r.w - ui.dp(80))
        f.custom(ui.dp(80), hero)
        if self.stage:
            f.custom(ui.dp(20), lambda r: ui.progress(pygame.Rect(r.x + ui.dp(12), r.y + ui.dp(6), r.w - ui.dp(24), ui.dp(6)),
                                                      self.progress[0] if self.stage == "downloading" else None))
        elif self.available:
            a = self.available
            f.section("Available")
            f.row("MicroOS %s" % a["version"], a.get("notes", ""), "update", None, enabled=False)
            if f.button("Download and install", "filled", icon="download"):
                self.stage = "downloading"
                self.progress = [0.0]
                self.task = util.Task(download, a, self.progress)
        else:
            if f.button("Check for updates", "filled", icon="refresh", enabled=bool(s["update.server"])):
                self.stage = "checking"
                self.task = util.Task(check, s["update.server"])
            if not s["update.server"]:
                f.text("No update server is configured. MicroOS does not contact any server unless you set one in "
                       "Settings > Updates. You can always install a .mosupd package from Downloads or a USB drive.")
        f.section("Install from file")
        if not self.local:
            f.text("No .mosupd packages found in Downloads or on USB drives.")
        for p in self.local:
            if f.row(os.path.basename(p), os.path.dirname(p), "zip", "Verify"):
                self.verify_local(p)
        if f.row("Rescan for packages", None, "refresh"):
            self.scan_local()
        f.section("Installed versions")
        vers = package.installed_versions()
        cur = package.current_version()
        for v in vers or [VERSION]:
            f.row("MicroOS %s" % v, "running" if v == cur else "kept for rollback", "check" if v == cur else "backup", None,
                  enabled=False)
        if len(vers) > 1 and f.button("Roll back to previous version", "outline", icon="restart"):
            self.shell.dialog(Confirm("Roll back?", "MicroOS switches to the previous version and restarts the interface. "
                                      "Your data and settings are kept.", "Roll back", self._rollback))
        f.section("System packages")
        f.text("Security updates for the underlying Raspberry Pi OS come from the Raspberry Pi repositories "
               "(needs internet; can take a long time on the Zero 2 W).")
        if f.button("Update system packages", "tonal", icon="download"):
            self.shell.dialog(Confirm("Update system packages?", "Keep the device powered. This may take 10-30 minutes.",
                                      "Start", self._apt))
        f.section("History")
        hist = package.history()
        if not hist:
            f.text("No updates installed yet.")
        for h in hist[:10]:
            f.row("%s → %s" % (h.get("from"), h.get("to")), "%s · %s · %s" % (h.get("action"), h.get("result"),
                  time.strftime("%d %b %Y %H:%M", time.localtime(h.get("ts", 0)))), "list", None, enabled=False)
        f.finish()

    def _task_done(self):
        tk, stage = self.task, self.stage
        self.task, self.stage = None, None
        if tk.error:
            self.shell.dialog(Alert("Update problem", tk.error))
            return
        if stage == "checking":
            self.available = tk.result
            if not tk.result:
                self.toast("MicroOS is up to date")
        elif stage == "downloading":
            self.verify_local(tk.result)
        elif stage == "verifying":
            man, path = tk.result
            self.shell.dialog(Confirm("Install MicroOS %s?" % man["version"],
                                      (man.get("notes") or "") + "\n\nSignature and %d checksums verified. The interface restarts "
                                      "after installing; if the new version fails to start, the previous one is restored "
                                      "automatically." % len(man["files"]), "Install", lambda: self._install(path)))
        elif stage == "installing":
            self.shell.show_system_screen("restart")
            self.shell.running = False   # systemd restarts the interface on the new version
        elif stage == "apt":
            self.notify("System packages updated", str(tk.result)[-120:])

    def _install(self, path):
        def run():
            rc, out, err = priv.call("apply-update", path, timeout=600)
            if rc != 0:
                raise package.UpdateError((err or out).strip()[-300:] or "install failed")
            return out
        self.shell.show_system_screen("update")
        self.stage = "installing"
        self.task = util.Task(run)

    def _rollback(self):
        rc, out, err = priv.call("rollback")
        if rc == 0:
            self.shell.show_system_screen("restart")
            self.shell.running = False
        else:
            self.shell.dialog(Alert("Rollback failed", (err or out).strip()[-300:]))

    def _apt(self):
        def run():
            rc, out, err = priv.call("apt-upgrade", timeout=3600)
            if rc != 0:
                raise package.UpdateError((err or out).strip()[-300:])
            return out
        self.stage = "apt"
        self.task = util.Task(run)


def package_dirs():
    out = []
    if os.path.isdir(paths.MEDIA_DIR):
        for d in os.listdir(paths.MEDIA_DIR):
            out.append(os.path.join(paths.MEDIA_DIR, d))
    return out
