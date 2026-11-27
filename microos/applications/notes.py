"""MOS Notes: offline notes in SQLite with search, pinning, colours,
autosave.  List + editor side by side on wide screens."""
import time

import pygame

from ..database import db
from ..interface.textarea import TextArea
from ..launcher.appbase import App as BaseApp
from ..launcher.dialogs import Confirm

COLORS = ["", "#2F7BFF", "#8B5CF6", "#22C55E", "#F59E0B", "#EC4899"]


def hexcol(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


class App(BaseApp):
    def __init__(self, shell, info):
        super().__init__(shell, info)
        self.cur = None
        self.area = TextArea()
        self.title = ""
        self.q = ""
        self.saved_at = 0

    def open(self, intent=None):
        if intent and intent.get("note"):
            self._load(intent["note"])

    def pause(self):
        self._save()

    def close(self):
        self._save()

    def back(self):
        if self.cur is not None:
            self._save()
            self.cur = None
            return True
        return False

    def notes(self):
        if self.q:
            return db.q("SELECT * FROM notes WHERE title LIKE ? OR body LIKE ? ORDER BY pinned DESC, updated DESC",
                        ("%" + self.q + "%", "%" + self.q + "%"))
        return db.q("SELECT * FROM notes ORDER BY pinned DESC, updated DESC")

    def _load(self, nid):
        rows = db.q("SELECT * FROM notes WHERE id=?", (nid,))
        if rows:
            self.cur = nid
            self.title = rows[0]["title"] or ""
            self.area = TextArea(rows[0]["body"] or "")
            self._orig = (self.title, self.area.text)

    def _new(self):
        nid = db.x("INSERT INTO notes(title, body, updated) VALUES('', '', ?)", (time.time(),))
        self._load(nid)
        self.shell.ui.focus = "notes:body"

    def _save(self):
        if self.cur is None:
            return
        if (self.title, self.area.text) != getattr(self, "_orig", None):
            if not self.title.strip() and not self.area.text.strip():
                db.x("DELETE FROM notes WHERE id=?", (self.cur,))
            else:
                db.x("UPDATE notes SET title=?, body=?, updated=? WHERE id=?", (self.title, self.area.text, time.time(), self.cur))
            self._orig = (self.title, self.area.text)
        self.saved_at = time.time()

    def draw(self, ui, rect):
        two = ui.m.two_pane
        if two:
            lw = int(rect.w * 0.38)
            self.draw_list(ui, pygame.Rect(rect.x, rect.y, lw, rect.h))
            pygame.draw.line(ui.surf, ui.t["divider"], (rect.x + lw, rect.y), (rect.x + lw, rect.bottom))
            er = pygame.Rect(rect.x + lw + 1, rect.y, rect.w - lw - 1, rect.h)
            if self.cur is not None:
                self.draw_editor(ui, er, back=False)
            else:
                ui.empty(er, "note", "Select or create a note")
        elif self.cur is not None:
            self.draw_editor(ui, rect)
        else:
            self.draw_list(ui, rect)

    def draw_list(self, ui, rect):
        t = ui.t
        content, act = self.header(ui, rect, "Notes", [("new", "plus")])
        if act == "new":
            self._save()
            self._new()
        self.q, _ = ui.text_field("notes:q", (content.x + ui.dp(8), content.y, content.w - ui.dp(16), ui.dp(38)), self.q, "Search notes")
        area = pygame.Rect(content.x, content.y + ui.dp(44), content.w, content.h - ui.dp(44))
        notes = self.notes()
        if not notes:
            ui.empty(area, "note", "No notes", "Tap + to write one. Notes are stored only on this device.")
            return
        rh = ui.dp(64)
        off = ui.scroll_begin("notes:list", area, len(notes) * rh)
        for i, n in enumerate(notes):
            r = pygame.Rect(area.x + ui.dp(8), area.y + i * rh - off + ui.dp(3), area.w - ui.dp(16), rh - ui.dp(6))
            if r.bottom < area.y or r.y > area.bottom:
                continue
            rid = "notes:n:%d" % n["id"]
            ui.region(rid, r, focusable=True)
            bg = t["surface2"] if (ui.is_pressed(rid) or self.cur == n["id"]) else t["surface"]
            pygame.draw.rect(ui.surf, bg, r, border_radius=ui.dp(12))
            if n["color"]:
                pygame.draw.rect(ui.surf, hexcol(n["color"]), (r.x, r.y + ui.dp(8), ui.dp(4), r.h - ui.dp(16)), border_radius=2)
            title = n["title"] or (n["body"] or "").split("\n")[0] or "Untitled"
            ui.label(title, r.x + ui.dp(14), r.y + ui.dp(10), 14, t["text"], True, maxw=r.w - ui.dp(50))
            body = (n["body"] or "").replace("\n", " ")
            ui.label(body or " ", r.x + ui.dp(14), r.y + ui.dp(32), 12, t["text2"], maxw=r.w - ui.dp(28))
            if n["pinned"]:
                ui.icon("pin", (r.right - ui.dp(16), r.y + ui.dp(16)), 14, t["accent"])
            if ui.clicked(rid):
                self._save()
                self._load(n["id"])
            elif ui.long_pressed(rid):
                nid = n["id"]
                self.shell.menu((ui.px, ui.py), [
                    ("Unpin" if n["pinned"] else "Pin", "pin", lambda: db.x("UPDATE notes SET pinned=1-pinned WHERE id=?", (nid,))),
                    ("Colour", "palette", lambda: db.x("UPDATE notes SET color=? WHERE id=?",
                                                       (COLORS[(COLORS.index(n["color"]) + 1) % len(COLORS)] if n["color"] in COLORS else "", nid))),
                    ("Delete", "trash", lambda: self._delete(nid))], title)
        ui.scroll_end("notes:list", len(notes) * rh)

    def _delete(self, nid):
        def go():
            db.x("DELETE FROM notes WHERE id=?", (nid,))
            if self.cur == nid:
                self.cur = None
        self.shell.dialog(Confirm("Delete note?", "", "Delete", go, danger=True))

    def draw_editor(self, ui, rect, back=True):
        t = ui.t
        content, act = self.header(ui, rect, "", [("copy", "copy"), ("delete", "trash"), ("done", "check")], back=back)
        if act == "done":
            self._save()
            ui.focus = None
            if not ui.m.two_pane:
                self.cur = None
            return
        if act == "delete":
            self._delete(self.cur)
            return
        if act == "copy":
            from ..core import clipboard
            clipboard.copy(self.area.text)
            self.toast("Copied to clipboard")
        self.title, _ = ui.text_field("notes:title", (content.x + ui.dp(8), content.y, content.w - ui.dp(16), ui.dp(40)),
                                      self.title, "Title", size=16)
        br = pygame.Rect(content.x + ui.dp(4), content.y + ui.dp(46), content.w - ui.dp(8), content.h - ui.dp(50))
        if self.area.draw(ui, "notes:body", br, 14, placeholder="Start typing…"):
            pass
        if time.time() - self.saved_at > 5:
            self._save()
