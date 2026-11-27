"""MOS Text Editor: open/edit/save plain text files, recent files, monospace
toggle, unsaved-changes protection."""
import os

import pygame

from ..core import paths
from ..interface.textarea import TextArea
from ..launcher.appbase import App as BaseApp
from ..launcher.dialogs import Confirm, Prompt

MAX_SIZE = 2 * 1024 * 1024


class App(BaseApp):
    def __init__(self, shell, info):
        super().__init__(shell, info)
        self.path = None
        self.area = TextArea()
        self.mono = True
        self.size = 13
        self.recent = list(self.settings.get("editor.recent", []) or [])

    def open(self, intent=None):
        if intent and intent.get("open"):
            self.load(intent["open"])

    def load(self, path):
        try:
            if os.path.getsize(path) > MAX_SIZE:
                self.toast("File is larger than 2 MB")
                return
            with open(path, encoding="utf8", errors="replace") as f:
                self.area = TextArea(f.read())
            self.path = path
            self.area.dirty = False
            if path in self.recent:
                self.recent.remove(path)
            self.recent.insert(0, path)
            self.recent = self.recent[:10]
            self.settings.set("editor.recent", self.recent)
        except OSError as e:
            self.toast("Cannot open: %s" % e.strerror)

    def save(self, path=None):
        path = path or self.path
        if not path:
            self.save_as()
            return
        try:
            tmp = path + ".mos-tmp"
            with open(tmp, "w", encoding="utf8") as f:
                f.write(self.area.text)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, path)
            self.path = path
            self.area.dirty = False
            self.toast("Saved")
        except OSError as e:
            self.toast("Save failed: %s" % e.strerror)

    def save_as(self):
        start = self.path or os.path.join(paths.USER_DIRS["Documents"], "untitled.txt")
        self.shell.prompt("Save as", start, lambda p: self.save(os.path.expanduser(p.strip())))

    def back(self):
        if self.area.dirty:
            self.shell.dialog(Confirm("Discard changes?", "Your edits have not been saved.", "Discard",
                                      lambda: (setattr(self.area, "dirty", False), self.shell.back()), danger=True))
            return True
        if self.path:
            self.path = None
            self.area = TextArea()
            return True
        return False

    def close(self):
        if self.area.dirty and self.path:
            # never silently lose work: keep a recovery copy
            try:
                with open(self.path + ".autosave", "w", encoding="utf8") as f:
                    f.write(self.area.text)
            except OSError:
                pass

    def draw(self, ui, rect):
        t = ui.t
        title = os.path.basename(self.path) if self.path else "Text Editor"
        if self.area.dirty:
            title = "• " + title
        content, act = self.header(ui, rect, title, [("new", "plus"), ("font", "text_size"), ("saveas", "download"), ("save", "check")],
                                   subtitle=os.path.dirname(self.path) if self.path and not ui.m.compact else None)
        if act == "save":
            self.save()
        elif act == "saveas":
            self.save_as()
        elif act == "font":
            self.mono = not self.mono
            self.area.version += 1
        elif act == "new":
            self.path = None
            self.area = TextArea()
            ui.focus = "ed:body"
        for k in list(ui.keys):
            if k.key == "s" and "ctrl" in k.mods:
                self.save()
                ui.keys.remove(k)
        if self.path is None and not self.area.text and ui.focus != "ed:body":
            # start page with recent files
            from ..settings.form import Form
            f = Form(ui, content, "ed:start")
            if f.button("New document", "filled", icon="plus"):
                ui.focus = "ed:body"
            if f.button("Open from Files", "tonal", icon="folder"):
                self.shell.launch("files", {"path": paths.USER_DIRS["Documents"]})
            f.section("Recent files")
            if not self.recent:
                f.text("No recent files.")
            for p in self.recent:
                if f.row(os.path.basename(p), os.path.dirname(p), "text_file"):
                    self.load(p)
            f.finish()
            return
        self.area.draw(ui, "ed:body", content.inflate(-ui.dp(4), -ui.dp(4)), self.size, self.mono)
