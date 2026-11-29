"""MOS Downloads: download files over HTTP(S) into ~/Downloads with progress,
cancel, history, open.  Needs internet."""
import os
import threading
import time
import urllib.parse
import urllib.request

import pygame

from ..core import paths, util, clipboard
from ..database import db
from ..launcher.appbase import App as BaseApp
from ..settings.form import Form


class Job:
    def __init__(self, url, shell):
        self.url = url
        self.shell = shell
        name = os.path.basename(urllib.parse.urlparse(url).path) or "download"
        self.path = self._unique(os.path.join(paths.USER_DIRS["Downloads"], name))
        self.size = 0
        self.got = 0
        self.status = "starting"
        self.cancel = False
        self.rate = 0.0
        threading.Thread(target=self.run, daemon=True).start()

    @staticmethod
    def _unique(p):
        root, ext = os.path.splitext(p)
        k = 1
        while os.path.exists(p):
            p = "%s (%d)%s" % (root, k, ext)
            k += 1
        return p

    def run(self):
        tmp = self.path + ".part"
        try:
            req = urllib.request.Request(self.url, headers={"User-Agent": "MicroOS-Downloads/1.0"})
            with urllib.request.urlopen(req, timeout=20) as r, open(tmp, "wb") as f:
                self.size = int(r.headers.get("Content-Length") or 0)
                self.status = "downloading"
                t0 = time.time()
                while not self.cancel:
                    b = r.read(65536)
                    if not b:
                        break
                    f.write(b)
                    self.got += len(b)
                    self.rate = self.got / max(0.1, time.time() - t0)
                    util.wake()
            if self.cancel:
                os.remove(tmp)
                self.status = "cancelled"
            else:
                os.replace(tmp, self.path)
                self.status = "done"
                self.shell.notifications.post("downloads", "Download complete", os.path.basename(self.path))
        except Exception as e:
            self.status = "failed: %s" % (getattr(e, "reason", None) or e)
            try:
                os.remove(tmp)
            except OSError:
                pass
        try:
            db.x("INSERT INTO downloads(url, path, size, status, ts) VALUES(?,?,?,?,?)",
                 (self.url, self.path, self.got, self.status, time.time()))
        except Exception:
            pass
        util.wake()


class App(BaseApp):
    def __init__(self, shell, info):
        super().__init__(shell, info)
        self.url = ""
        self.jobs = []

    def open(self, intent=None):
        if intent and intent.get("url"):
            self.start(intent["url"])

    def start(self, url):
        url = url.strip()
        if not url:
            return
        if "://" not in url:
            url = "https://" + url
        self.jobs.insert(0, Job(url, self.shell))
        self.url = ""

    def draw(self, ui, rect):
        t = ui.t
        content, act = self.header(ui, rect, "Downloads", [("folder", "folder")])
        if act == "folder":
            self.shell.launch("files", {"path": paths.USER_DIRS["Downloads"]})
        fr = pygame.Rect(content.x + ui.dp(8), content.y, content.w - ui.dp(100), ui.dp(40))
        self.url, sub = ui.text_field("dl:url", fr, self.url, "https://… file link")
        if ui.button("dl:go", (fr.right + ui.dp(6), fr.y, ui.dp(78), fr.h), "Get") or sub:
            if not self.url.strip():
                ui.focus = "dl:url"
                self.toast("Paste or type the link of the file first")
            else:
                self.start(self.url)
                ui.focus = None
        body = pygame.Rect(content.x, fr.bottom + ui.dp(6), content.w, content.bottom - fr.bottom - ui.dp(6))
        f = Form(ui, body, "dl:list")
        if self.jobs:
            f.section("This session")
        for j in self.jobs:
            name = os.path.basename(j.path)
            if j.status == "downloading":
                sub = "%s of %s · %s/s" % (util.human_size(j.got), util.human_size(j.size) if j.size else "?", util.human_size(j.rate))
                if f.row(name, sub, "download", "Cancel"):
                    j.cancel = True
                f.custom(ui.dp(10), lambda r, j=j: ui.progress(pygame.Rect(r.x + ui.dp(12), r.y, r.w - ui.dp(24), ui.dp(4)),
                                                              (j.got / float(j.size)) if j.size else None))
                ui.request_tick(ui.now + 0.5)
            elif f.row(name, j.status, "download" if j.status == "done" else "warning", "chevron" if j.status == "done" else None):
                if j.status == "done":
                    self.shell.apps_info and self.shell.launch("files", {"path": os.path.dirname(j.path)})
        f.section("History")
        hist = db.q("SELECT * FROM downloads ORDER BY ts DESC LIMIT 30")
        if not hist:
            f.text("Nothing downloaded yet. Paste a link above. Downloads need an internet connection.")
        for h in hist:
            exists = os.path.exists(h["path"])
            if f.row(os.path.basename(h["path"]), "%s · %s%s" % (time.strftime("%d %b %H:%M", time.localtime(h["ts"])),
                                                                 util.human_size(h["size"]), "" if exists else " · deleted"),
                     "file", None):
                self.shell.menu((ui.px, ui.py), [("Show in Files", "folder",
                                                  lambda h=h: self.shell.launch("files", {"path": os.path.dirname(h["path"])})),
                                                 ("Copy link", "link", lambda h=h: clipboard.copy(h["url"])),
                                                 ("Download again", "refresh", lambda h=h: self.start(h["url"])),
                                                 ("Remove from history", "trash", lambda h=h: db.x("DELETE FROM downloads WHERE id=?", (h["id"],)))])
        f.finish()
