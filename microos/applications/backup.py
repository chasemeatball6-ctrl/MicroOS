"""MOS Backup: create settings-only or full backups (to Backups or a USB
drive), restore, delete, automatic weekly backup."""
import os
import time

import pygame

from ..core import util, paths
from ..launcher.appbase import App as BaseApp
from ..launcher.dialogs import Confirm, Alert, Choice
from ..recovery import backup
from ..settings.form import Form


class App(BaseApp):
    def __init__(self, shell, info):
        super().__init__(shell, info)
        self.task = None
        self.kind = None
        self.progress = [None]

    def draw(self, ui, rect):
        t = ui.t
        s = self.settings
        content, _ = self.header(ui, rect, "Backup")
        if self.task and self.task.done:
            if self.task.error:
                self.shell.dialog(Alert("Backup problem", self.task.error))
            elif self.kind == "create":
                s.set("backup.last", time.time())
                backup.prune(s["backup.keep"])
                self.toast("Backup saved: %s" % os.path.basename(self.task.result))
            elif self.kind == "restore":
                self.shell.dialog(Alert("Restore complete", "MicroOS will restart its interface to load the restored data."))
                self.shell.settings.load()
                self.shell.running = False
            self.task = None
        f = Form(ui, content, "bak:form")
        if self.task:
            f.custom(ui.dp(60), lambda r: (ui.spinner((r.x + ui.dp(30), r.centery)),
                                           ui.label("Working - keep the device powered…", r.x + ui.dp(56), r.centery, 13, t["text2"],
                                                    anchor="ml")))
            f.finish()
            return
        f.section("Create")
        dests = [(backup.backup_dir(), "SD card (Backups folder)")]
        if os.path.isdir(paths.MEDIA_DIR):
            dests += [(os.path.join(paths.MEDIA_DIR, d), "USB: " + d) for d in os.listdir(paths.MEDIA_DIR)
                      if os.path.ismount(os.path.join(paths.MEDIA_DIR, d))]
        i = f.buttons([("Settings & data", "filled"), ("Full backup", "tonal")])
        if i is not None:
            full = i == 1
            if len(dests) > 1:
                self.shell.dialog(Choice("Save backup to", dests, dests[0][0], lambda d: self._create(full, d)))
            else:
                self._create(full, dests[0][0])
        f.text("Settings & data: settings, home layout, notes, contacts, calendar, alarms. Full: also Documents, "
               "Pictures, Music and Videos.")
        f.toggle(s, "backup.auto", "Automatic weekly backup", "Settings & data, keeps the newest %d" % s["backup.keep"])
        last = s["backup.last"]
        f.info("Last backup", time.strftime("%d %b %Y %H:%M", time.localtime(last)) if last else "Never")
        f.section("Restore")
        items = backup.list_backups()
        if not items:
            f.text("No backups found on the SD card or USB drives.")
        for p, mtime, size in items:
            if f.row(os.path.basename(p), "%s · %s" % (util.human_size(size), os.path.dirname(p)), "backup", "chevron"):
                self.shell.menu((ui.px, ui.py), [
                    ("Restore", "restart", lambda p=p: self.shell.dialog(Confirm(
                        "Restore this backup?", "Current settings and data are replaced. The interface restarts.", "Restore",
                        lambda: self._restore(p), danger=True))),
                    ("Delete", "trash", lambda p=p: self.shell.dialog(Confirm("Delete backup?", os.path.basename(p), "Delete",
                                                                               lambda: os.remove(p), danger=True)))],
                    os.path.basename(p))
        f.finish()

    def _create(self, full, dest):
        self.kind = "create"
        self.task = util.Task(backup.create, full, dest, self.progress)

    def _restore(self, p):
        self.kind = "restore"
        self.task = util.Task(backup.restore, p)
