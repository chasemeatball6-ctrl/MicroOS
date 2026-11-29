"""MOS Clipboard: clipboard history (last 50 items), pin, copy again, edit,
make a QR code, clear."""
import time

import pygame

from ..core import clipboard
from ..database import db
from ..launcher.appbase import App as BaseApp
from ..launcher.dialogs import Confirm
from ..settings.form import Form


class App(BaseApp):
    def __init__(self, shell, info):
        super().__init__(shell, info)
        self.new = ""

    def draw(self, ui, rect):
        t = ui.t
        content, act = self.header(ui, rect, "Clipboard", [("clear", "trash")])
        if act == "clear":
            self.shell.dialog(Confirm("Clear clipboard history?", "Pinned items are kept.", "Clear",
                                      lambda: db.x("DELETE FROM clipboard WHERE pinned=0"), danger=True))
        fr = pygame.Rect(content.x + ui.dp(8), content.y, content.w - ui.dp(100), ui.dp(40))
        self.new, sub = ui.text_field("clip:new", fr, self.new, "Type or paste text to save")
        if ui.button("clip:add", (fr.right + ui.dp(6), fr.y, ui.dp(78), fr.h), "Copy") or sub:
            if not self.new.strip():
                ui.focus = "clip:new"            # empty: open the keyboard instead of doing nothing
                self.toast("Type the text to save first")
            else:
                clipboard.copy(self.new)
                self.new = ""
                ui.focus = None
        body = pygame.Rect(content.x, fr.bottom + ui.dp(6), content.w, content.bottom - fr.bottom - ui.dp(6))
        items = clipboard.history()
        if not items:
            ui.empty(body, "clipboard", "Clipboard is empty", "Text you copy in any app (Ctrl+C or Copy buttons) appears here.")
            return
        f = Form(ui, body, "clip:list")
        for it in items:
            txt = it["text"].replace("\n", " ")
            sub = time.strftime("%d %b %H:%M", time.localtime(it["ts"])) + (" · pinned" if it["pinned"] else "")
            if f.row(txt[:200], sub, "pin" if it["pinned"] else "clipboard", None):
                iid = it["id"]
                full = it["text"]
                self.shell.menu((ui.px, ui.py), [
                    ("Copy", "copy", lambda: (clipboard.copy(full), self.toast("Copied"))),
                    ("Unpin" if it["pinned"] else "Pin", "pin", lambda: db.x("UPDATE clipboard SET pinned=1-pinned WHERE id=?", (iid,))),
                    ("Make QR code", "qr", lambda: self.shell.launch("qrgen", {"text": full})),
                    ("Open in Notes", "note", lambda: self._to_note(full)),
                    ("Delete", "trash", lambda: db.x("DELETE FROM clipboard WHERE id=?", (iid,)))], txt[:40])
        f.finish()

    def _to_note(self, text):
        nid = db.x("INSERT INTO notes(title, body, updated) VALUES(?, ?, ?)", ("Clipboard", text, time.time()))
        self.shell.launch("notes", {"note": nid})
